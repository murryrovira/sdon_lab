# RUNBOOK — Phase 10 experimental campaign execution (Campaign 1-R and future campaigns)

**Audience:** the operator (A0/agent) who runs the campaign on a qualified
Ubuntu host. **Authority for WHAT runs:** `PROTOCOL.md` + `CATALOG.yaml`
(this file never overrides them). **Authority for HOW to run it:** this file
+ `scripts/run-phase10.sh --help`.

Companion artifacts:

| Artifact | Role |
|---|---|
| `scripts/run-phase10.sh` | helper: per-experiment entry points, boot-recovery preamble, resume, stack lock |
| `experiments/campaign/run_campaign.py` | the protocol's single-command-per-run engine (unchanged by the helper) |
| `experiments/campaign/CATALOG.yaml` | experiment IDs, levels, seeds, run counts (authoritative) |
| `evidence/phase10/console/sealed_cells.py` | manifest-authoritative sealed-cell inventory (resume source of truth) |
| `evidence/phase10-r/LEDGER.md` | Campaign 1-R working ledger (rulings, per-cell log lines, findings) |
| `evidence/phase10/` | December Campaign 1 evidence (the cross-check baseline; DO NOT modify) |

---

## 1. Prerequisites (before any subcommand)

1. **Host qualified.** After any machine/devcontainer restart, OVS kernel
   modules are gone: run `scripts/host/load-ovs-kernel-modules.sh` (the
   helper preamble does this for you) or the full `scripts/setup-ubuntu-host.sh`.
2. **Stack healthy.** 5 compose services Up+healthy (ONOS REST answering) and
   the adapter up. The helper preamble handles all three recovery paths:
   warm skip → cold `doctor`+`up` → `labctl reset`+`up` (ONOS volume
   corruption after a kill — documented in `docs/lab-features-runbook.md`).
3. **Ledger clear.** The preamble reconciles (§7.6) and calls
   `reset_live_state()`, HALTING unless zero live reservations remain.
4. **No second driver.** `run-phase10.sh` holds an flock on
   `runtime/phase10-driver.lock`; a second invocation exits immediately.
   The host stack is shared (C10: two mn nets cannot coexist) — experiments
   are strictly serial, never parallel.

## 2. Quick start

```bash
./scripts/run-phase10.sh preflight     # recovery preamble only; verifies the host
./scripts/run-phase10.sh all           # E0 x3, E1, E2, E3-pilot — then STOPS
# ... perform the §6.1 pilot variance review (section 5) and record the decision ...
./scripts/run-phase10.sh e3            # full grid (refuses to start without sealed pilot)
./scripts/run-phase10.sh e4            # 5 restoration seeds
./scripts/run-phase10.sh e6            # model consistency & sensitivity
./scripts/run-phase10.sh status        # sealed-cell inventory (read-only, anytime)
```

`all` deliberately stops after the E3 pilot: PROTOCOL.md §6.1 requires a
human/agent variance review before the full grid, and that review is an act,
not a flag. This is the only place where the script does not "do everything".

## 3. Per-experiment reference

Durations: §8 estimates (conservative) vs Campaign 1-R observed.

| Subcmd | Catalog ID | Question | Runs | Est. (§8) | Observed 1-R | Stack notes |
|---|---|---|---|---|---|---|
| `e0 [seeds...]` | EXP-P10-000 | baseline & repeatability | 3 (default seeds 1-3) | ~10 min | 7 s total | canonical |
| `e1` | EXP-P10-001 | impairment-aware routing | 1 (sweep + 5 live submissions) | ~40 min | 12 s | canonical; in-container sweep executor |
| `e2` | EXP-P10-002 | modulation adaptation | 1 | ~40 min | 8 s | reuses E1 variant artifacts |
| `e3-pilot` | EXP-P10-003 | pilot: seeds 1001-1003 × 5 arms | 15 | ~45 min | ~2 min/cell | canonical |
| `e3` | EXP-P10-003 | full grid: seeds 1001-1030 × 5 arms | 150 (resume-aware) | ~6.5-7.5 h | — | canonical; ~3 power windows |
| `e4 [seeds...]` | EXP-P10-004 | fiber cut & restoration | 5 (default 1-5) | ~25 min | — | swaps to phase8b stack, restores canonical after |
| `e6` | EXP-P10-006 | model consistency & sensitivity | 1 | ~1.5 h | — | harness mn session swaps stack both ways |

E3 arms (CATALOG v2): A=6 declared reference cell (`qot_aware_k` ×
`first_fit`) + A=9 full grid: {qot_aware_k, shortest_path} × {first_fit,
least_loaded} at level 9. BD-1/BD-2 surfaces must exist — the runner
preflights them and hard-fails otherwise.

EXP-P10-005 (E5) and EXP-P10-007 (E7) are declared OUT in CATALOG.yaml —
no subcommand exists for them by design.

## 4. Resume semantics (safe to kill at any moment)

- Every cell seals independently through the run store
  (`evidence/runs/p10-*/manifest.yaml` with `run.status: PASSED` + `.sealed`).
- Resume is **manifest-authoritative**: `sealed_cells.py` counts a cell only
  if its run dir has a PASSED manifest. Unsealed dirs (kill mid-cell) are
  PRESERVED and never counted; the cell re-runs with a NEW run id.
- Duplicate sealed runs of one cell are fine (a cell is done once ANY run
  sealed PASSED). FAILED runs are preserved, never deleted, root-caused per
  brief §4 (HALT-ON-FAILURE).
- Power windows ≤2 h are a supported operating mode (December precedent:
  `evidence/phase10/RESUME.md`; 7 window kills, zero data loss).

## 5. E3 pilot variance review (PROTOCOL.md §6.1 — REQUIRED before `e3`)

After `e3-pilot` completes, BEFORE the full grid:

1. Inventory: `./scripts/run-phase10.sh status` — all 15 pilot cells sealed?
2. Per-arm blocking rates + setup-latency spread from the pilot raw results
   (`evidence/runs/p10-e003-s100{1,2,3}-*/raw/`); compute mean/spread per arm.
3. Red-flag check (December lesson F-A7-4 — the A7 recheck must be able to
   detect the original E3 error): verify the run-store identity chain
   (seed/level/arm recorded per cell matches the request it produced);
   any mismatch HALTS the grid.
4. Record the decision (full-cell count, any protocol amendment) in
   `evidence/phase10-r/LEDGER.md` with timestamp. A0/user approves the full
   count; the runner's pilot gate makes the sequence mechanical, the review
   makes it scientific.
5. Only then: `./scripts/run-phase10.sh e3`.

## 6. Failure handling

| Symptom | Action |
|---|---|
| `HALT: ... rc=N` from any subcommand | Root-cause before re-running (PROTOCOL §4/§9). Read the cell's `logs/` + the helper log `evidence/phase10-r/logs/<cmd>-<stamp>.log`. Never re-run blind. |
| Stack unhealthy after a kill | `labctl reset` + `up` (plain restart does NOT fix ONOS volume corruption — verified 2×; the preamble does this automatically). |
| OVS module load fails after restart | `scripts/setup-ubuntu-host.sh --skip-docker` (BTF-stripped insmod path). |
| Adapter collision (`RTNETLINK File exists`) | `labctl adapter down` (graceful) then the preamble retries; never raw `docker rm` the adapter (leaks veths). |
| Stranded reservations HALT the preamble | `reconcile` + `reset_live_state` ran; if rows remain, root-cause per December F-10.3 (release CLI cannot release reservation-only rows). |
| A sealed cell's result looks wrong | DO NOT relabel or edit the sealed dir. Add a finding to the ledger + a new run with a new id if a corrected re-run is warranted. |

## 7. Reproducibility (PROTOCOL.md §7 — binding)

- **One command per run:** every cell is `python3 experiments/campaign/run_campaign.py
  --catalog <ID> --seed <n> [--level <E> --routing <R> --spectrum <S>]` — the
  helper adds no runtime behavior beyond preamble/resume/lock, so the protocol
  contract is unchanged.
- **Identity capture:** every helper log header records git SHA + CATALOG.yaml
  sha256 + host + UTC start; every sealed run dir carries
  `environment/` (preconditions, BD support, adapter sha) + provenance
  sidecars pinning script and input identities.
- **Integrity:** `sha256sum -c SHA256SUMS` inside any run dir, or
  `python3 -c "from observability.run_store import RunStore; print(RunStore.verify_dir('.'))"`.
- **Reanalysis:** `python3 observability/analysis/reanalyze.py <run-dir>`
  re-derives + verifies from the sealed dir alone (no shell history needed).
- **To re-run one cell:** invoke the single command above with a fresh seed or
  a new run id (corrected re-runs get NEW ids; old dirs stay).
- **To reproduce Campaign 1-R wholesale:** `git checkout` the Campaign 1-R
  commit, re-run `./scripts/run-phase10.sh all` (+ review + `e3`/`e4`/`e6`),
  then diff the sealed dirs' physics fields against the December headlines in
  `evidence/phase10/CAMPAIGN-REPORT.md` (system is deterministic — exact
  equality expected except wall-time fields; December F-10.1 documented the
  setup-latency wall-jitter).

## 8. Evidence layout

```
evidence/runs/p10-<exp>-s<seed>-<stamp>/     # sealed run dirs (run store)
  manifest.yaml  README.md  SHA256SUMS  .sealed
  raw/  derived/ (+ .provenance.json)  environment/  inputs/  logs/  plots/  snapshots/
evidence/phase10-r/
  LEDGER.md          # rulings + per-cell log lines + findings (this campaign)
  logs/<cmd>-<stamp>.log   # helper output per invocation
  RESULTS.md         # campaign results narrative + December cross-check
  FINDINGS.md        # Campaign 1-R findings register (F-1R.n)
```

## 9. Cross-check against December Campaign 1

`evidence/phase10/CAMPAIGN-REPORT.md` + `FINDINGS.md` are the baseline.
Expected agreements: E0 physics identical across seeds; E1 sweep
no-crossing + 8 dB divergence prediction; E2 mode checks; E3 arm patterns
(A9 shortest_path×least_loaded 100% QoT-blocked was the December headline —
verify, do not assume); E4 restoration timelines; E6 model deltas.
Any DISagreement is a finding (stack/code drift since December) and gets
root-caused before the campaign report is finalized.