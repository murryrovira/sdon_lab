# Independent Verification Report — ADR-004 option (a): per-link/per-route QoT active_spectrum scoping

**Subject:** commit `4d29629` ("ADR-004 option (a): scope QoT active_spectrum per-link/per-route (fixes F-1R.8)"),
verified at tree `76711b0` (docs/task-record commit on top; `git show --stat 76711b0` touches only
`.tasks/` + `evidence/phase10-r2/STATUS.md` — zero implementation delta vs `4d29629`).
**Verifier:** A5 (independent verification agent — not the implementation author).
**Date:** 2026-12-29 (UTC). **Branch:** phase10-campaign-execution.
**Gate:** ADR-004 §5 independent re-derivation before E3-R2 re-attempt.

---

## 0. Method and independence

- Every expectation in this report was derived from physics / contract first principles
  (crosstalk is per-link; the QoT contract's duplicate-frequency rule; the grid definition in
  `topology/reference-diamond.yaml`; ADR-002 §14.2 hash canonicalization) **before** comparison
  with the implementation. Derivations are inline in `verify_adr004.py` (each check carries its
  derivation) and summarized per section below.
- The implementation's regression tests (`orchestrator/tests/test_active_spectrum_scoping.py`)
  were read **only** for the injection-seam pattern (`AdmissionPipeline(store, qot=..., adapter=...)`,
  `OfflineQoT` wrapping the real `QoTClient.build_request`). No expectation was copied from them;
  two of my own derived expectations were initially wrong and were corrected against the
  *implementation's documented loop structure* (A4/A7 chord-span sharing; B1.5 mode-outer loop
  order) — the authoritative full-set equality check (A2) passed from the first run.
- Main DB opened **read-only** (`file:...?mode=ro` URI, python sqlite3 only). Scenario DBs are
  temp files under `/tmp/opencode`. Nothing outside this directory was written. No assertion was
  weakened; no tolerance widened; no failing output deleted (one intermediate script failure is
  preserved in the development history above and its resolution is documented in §2/§4).
- The `qot/` suite is **BLOCKED** (gnpy not installed in this environment — `python3 -c "import
  gnpy"` → ImportError; per task constraints, nothing was installed). This is an environment
  limitation, recorded as BLOCKED, not FAIL. The orchestrator reaches the worker over HTTP, and
  `git show 4d29629 -- qot/` is empty (0 lines) — the contract/worker are unchanged, so option (a)
  is worker-independent by construction; the real contract check used in sections B/C is
  `qot/contract.py`'s `build_request` validation, which runs without gnpy.
- No live-HTTP end-to-end check was performed (operator lock `runtime/phase10-driver.lock`
  held; optional per task). The in-process pipeline scenarios (B) exercise the same code path
  with the real contract check.

### Conventions (apply to every expected value below)

| Quantity | Convention | Source / derivation |
|---|---|---|
| Frequencies | Hz (float); slot *n* center = 191.35 THz + (n−1)·50 GHz, 1-based | `topology/reference-diamond.yaml` grid (start 191.35 THz, 8×50 GHz); `config.GRID_SLOT_WIDTH_HZ` = 50e9 |
| Slot 1 / slot 2 centers | 191 350 000 000 000.0 Hz / 191 400 000 000 000.0 Hz | derived above |
| Snapshot hash | sha256 of canonical JSON bytes (entries sorted by `frequency_hz`) — ADR-002 §14.2; order-independent | `qot/contract.py:268-296`; verified order-independence in check A10 |
| Empty spectrum | `[]` → `sha256(b"[]")` = `4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945` | recomputed; matches ADR-002 §14.2 documented prefix `4f53cda1…b945` (check A0) |
| One-service slot-1 hash | `8d012d73590339c13645da241e62c0022b585393e6026685a9b5bbcbbfad9841` | recomputed from ACTIVE_SERVICE_SCHEMA shape (check D1.0); equals the hash recorded for all 31 616 vacuous-1R evaluations |
| Spectrum entry shape | `{frequency_hz, slot_width_hz, transceiver:{trx_type,trx_mode}, tx_power_dbm:0.0}` | `qot/contract.py:75-93` (ACTIVE_SERVICE_SCHEMA); `tx_power_dbm=0.0` = declared fixture launch power (`store.py:591-592`) |
| Membership rule (derived) | service S visible to candidate links L ⟺ S.state ∈ {active, degraded} **AND** ∃ reservation r: r.request_id=S.request_id ∧ r.link_id ∈ L ∧ r.state ∈ {reserved, active, quarantined}; one entry per service (DISTINCT) | physics: only live channels emit light; only live occupancy interacts; crosstalk is per-link (ADR-004 §3). Implemented check A2 compares this derivation against the SQL for 6 link sets |
| Frequency comparisons | exact equality where both sides derive from the same grid constants; `1e-6` Hz tolerance only where a float passes through a DB round-trip (check B1.10) | — |
| Routes | R2 = {L-R1-R2, L-R2-R4} (nodes R1-R2-R4); R3 = {L-R1-R3, L-R3-R4} (R1-R3-R4, link-disjoint from R2); CHORD = {L-R1-R2, L-R2-R3, L-R3-R4} (R1-R2-R3-R4 — shares L-R1-R2 with R2 and L-R3-R4 with R3; the only default-K candidate touching both) | `topology/reference-diamond.yaml` (5 links incl. 40 km chord L-R2-R3) |
| Candidate set | DEFAULT_K=3 → [(R1,R2,R4), (R1,R3,R4), (R1,R2,R3,R4)] for T-R1→T-R4; the chord is evaluated but never selected (not in ADAPTER_ROUTES) | `config.py:82` (DEFAULT_K), `routing.py:82-122` (candidates = all_paths[:k]), `config.py:261-269`; confirmed empirically (checks B1.2, B1.9) |

---

## 1. Verdicts (handoff A–E)

| Section | Scope | Verdict |
|---|---|---|
| **A** | Membership-rule derivation vs `Store.active_spectrum_for_links` SQL (`store.py:615-662`) | **PASS** (11/11 checks) |
| **B** | End-to-end pipeline: F-1R.8 pilot-state regression + slot-independent co-link visibility (real contract check) | **PASS** (15/15 checks) |
| **C** | Edge cases: state boundaries, DISTINCT dedup, stranded-service semantics, empty spectrum, contract negative, schema parity | **PASS** (5/5 checks) |
| **D** | Sealed-evidence impact: 1-R E3 vacuous grid + pilot forensics; golden QoT values | **PASS** (13/13 checks; one MEDIUM provenance caveat — §2 MEDIUM-1) |
| **E** | Regression suites (4 required commands) | **PASS** (all exit 0; counts reconciled — §2 OBS-1) |
| — | `qot/` suite (gnpy) | **BLOCKED** (environment: gnpy not installed; not a code failure) |

Total: **44/44 checks PASS** (`outputs/verify_adr004_output.txt`, exit 0).

---

## 2. Findings (severity-ordered)

### MEDIUM-1 — Sealed 1-R E3 (vacuous) grid: every recorded snapshot hash represents the phantom E1-b1 service; physics unaffected, but provenance caveat required for any citation

**Forensic chain (all read-only, checks D1–D4):**
1. All **31 616** vacuous-1R E3 evaluations recorded `snapshot_sha256 = 8d012d73…` (= exactly one
   service, slot 1, QPSK-32GBd — recomputed, check D1.0/D1.1), `feasible=1`, `slot=1`.
2. The only service in a live state throughout the window [2026-12-28T19:22:38Z ..
   2026-12-29T12:28:02Z] was **E1-b1** (`p10-e001-s1-20261228T192201Z-b1`): event ledger spans
   19:22:04Z → 2026-12-29T12:52:29Z (12 events; checks D2.1).
3. b1's **reservations were NOT live during the grid**: (i) cell-1's own `reset-state.json`
   (`evidence/runs/p10-e003-s1001-a6-qot-aware-k-first-fit-20261228T192233Z/raw/reset-state.json`)
   records `released: []`, `live_remaining: 0` at 19:22:33; (ii) the partial UNIQUE index
   `ux_reservation_live` (since `617c9c7`, Phase 7) exists in the DB; (iii) **21 076** E3
   reservations took the very (link, slot) pairs b1 held (L-R1-R2/1, L-R2-R4/1) — impossible
   while b1's reservations were live (checks D2.2–D2.4).
4. The old code's global snapshot (`active_services_snapshot`, service-state filter only) listed
   b1 for **every** candidate — including candidates on link-disjoint routes (R1-R3-R4), where
   b1 physically cannot interact. This is exactly the contamination class F-1R.8/ADR-004 targets.
5. **Physics impact: none.** Every vacuous evaluation was slot 1 = 191.35 THz = b1's frequency;
   the worker builds `spectrum: dict[float, Carrier]` keyed by frequency and appends the
   candidate carrier **last** at the request's frequency (`qot/worker.py:393-394`) — the
   candidate **overwrites** the phantom's dict entry (same key), so the dict handed to GNPy
   (`rq.initial_spectrum`, `worker.py:419`) is identical to the empty-spectrum case. Metric
   extraction uses `freqs.index(freq)` (`worker.py:438`), not `candidate_idx`; `candidate_idx`
   feeds only the `active_report` raw diagnostic ("does not gate `feasible`", `worker.py:549-556`).
   ⇒ sealed osnr/gsnr/margin values are numerically identical under option (a) (check D4.1/D4.2).
6. Under option (a), b1 would be **invisible** during the grid (no live reservation — membership
   rule §0): recorded hash would have been `4f53cda1…` (empty) instead of `8d012d73…`. The
   recorded hash is provenance, not a physics input (the worker recomputes over what it receives —
   ADR-002 §14.2 — and both variants are internally consistent).

**Disposition:** the sealed cells were **already declared physically vacuous** by F-1R.7
(hold-truncation: holds never enforced, true concurrency 1, "0 blocked" headline meaningless —
`evidence/phase10-r/FINDINGS.md:267-284`), so no acceptance decision changes. **Caveat:** any
future citation of the sealed vacuous-grid snapshot hashes must carry (i) the F-1R.7 vacuity
caveat and (ii) this phantom-provenance caveat. Sealed evidence was **not** modified (write-scope
respected; this report is the caveat record). The b1 class is structurally excluded from re-runs:
`reset_live_state` now releases stranded service rows (`experiments/campaign/run_campaign.py:446-453`,
check D5.2) and the main DB is clean (0 live reservations, 0 active/degraded services — D5.1).

### LOW-1 — Empty-link fallback reintroduces the global (duplicate-prone) snapshot — dead code in practice

`store.py:636-637`: `if not links: return self.active_services_snapshot()` — a degenerate
empty-link candidate would receive the **global** snapshot, re-admitting the F-1R.8 duplicate
condition. Unreachable in practice: every enumerated candidate has ≥2 links (check B1.11 asserts
all captured candidate_paths have ≥3 nodes = ≥2 spans on the diamond). Latent-regression risk if
routing ever emits an empty-link candidate. Suggested (not required): raise instead of falling
back, or assert non-empty links at the call site.

### LOW-2 — Imprecise code comment at `admission.py:548-551`

"computed once per candidate (not per mode x slot)" — the actual loop is **mode-outer,
candidate-inner** (`admission.py:539-542`), so `cand_spectrum` is recomputed once per
(mode × candidate) pair. No behavioral impact (deterministic read; redundant SQL only), but the
comment misstates the loop structure. Documentation-only finding.

### OBS-1 — "40 passed" expectation reconciles as 37 + 3 (bookkeeping, not a code issue)

The task's expected "40 passed" for
`pytest test_unit.py test_admission_hard_guard.py test_build_deltas.py` is the **four-file
combined** figure: the three named files collect **37** tests; adding the 3 scoping regression
tests gives **40 passed** (checks: `--collect-only` 37 + 3; combined run 40 passed, exit 0 —
`outputs/E4_unit_hardguard_builddeltas.txt`, `outputs/E4b_combined_40.txt`). The commit message
of `4d29629` lists "scoping 3/3; orchestrator unit/hard-guard/build-deltas 40/40" — the 40 there
is likewise the combined run. No test was deleted, skipped, or weakened.

### INFO-1 — Chord-candidate duplicate: behaves exactly as documented (residual, non-blocking)

The 3-span chord candidate (R1-R2-R3-R4) traverses both disjoint same-frequency routes and sees
both services at 191.35 THz → contract violation → recorded as `qot_error` (NULL hash, feasible
NULL) → candidate fails → request **not** blocked (2-span candidates succeed; selection returns
ranked[0] at the first feasible mode — `admission.py:638-644`). Checks B1.3–B1.7. This is the
worker's frequency-keyed spectrum-model limitation, documented in ADR-004 §6 residual #1 and in
the repo's own regression test; option (a) does not claim to fix it and the fix does not worsen
it. Under the default policy the chord is never *selected* (not in ADAPTER_ROUTES — B1.9).

### INFO-2 — Stranded-service invisibility is a deliberate semantic change (reservation-based occupancy)

An active/degraded service with **no live reservations** (F-1R.6 class) is now invisible to every
candidate spectrum (check C3), whereas the old global snapshot listed it. Consistent with the
orchestrator's reservation-based occupancy model (the unique live index is reservation-keyed);
the F-1R.6 class is handled structurally by `reset_live_state` (D5.2). Residual, documented in
ADR §6 residual #2: `restoration.py:240` still uses the global `consistent_snapshot` — E3 does
not exercise restoration; out of scope for this gate.

### INFO-3 — Pilot (old-code) evaluation census confirms the F-1R.8 mechanism end-to-end

a000: 3 rows, empty-spectrum hash `4f53cda1…` (pilot started clean — b1 released 12:52:29Z <
pilot 19:27:39Z, check D3.3); a001/a003: 3 rows each, single-service hash `8d012d73…`;
a002/a004/a005: **15 rows each** (3 candidates × 5 modes — mode-outer loop runs all modes when
nothing is feasible), all `qot_error` duplicate-frequency text, NULL hash, feasible NULL; terminal
states a000/a001/a003 RELEASED, a002/a004/a005 BLOCKED_QOT, a006 BLOCKED_INVALID (HALT after 3
consecutive systematic signatures — hard guard `admission.py:646-655`). Check D3.1/D3.2. The
systematic-signature path (all attempts raised, identical signature) is untouched by the diff
(`git show 4d29629 -- orchestrator/admission.py`: exception handling unchanged) — the HALT
mechanism that fired in the pilot remains intact for genuine systematic failures.

---

## 3. Section detail

### A — Membership rule (PASS, 11/11)

Derived rule (§0 table) implemented independently in `expected_rows()` (pure-Python predicate over
the temp DB) and compared against `Store.active_spectrum_for_links` for 6 link sets over 6 seeded
(service-state × reservation-state × placement) cases: exact multiset equality on every set (A2),
plus explicit per-case expectations: active+live-res visible on own route (A3/A4); released-
reservation service invisible everywhere (A5); released-service with live reservations excluded
(service-state filter, A6/A7); quarantined reservation = live occupancy → included (A4/A8);
multi-reservation service appears ONCE (DISTINCT dedup, A9); hash order-independence (A10, SQL
`ORDER BY provisioned_utc` cannot leak into the canonical hash); empty-link fallback documented
(LOW-1, A11). Note: the chord shares L-R1-R2 with R2 and L-R3-R4 with R3 — the chord service is
visible to **both** 2-span routes via those shared spans (A4/A6/A7); my first-pass hand-written
expectations missed this and were corrected; the authoritative full-set derivation (A2) was
correct from the start.

### B — End-to-end scenarios (PASS, 15/15)

Real `QoTClient.build_request` (the real contract check) + offline feasible evaluate + stub
adapter, through `AdmissionPipeline.run` (temp DBs):
- **B1 (the F-1R.8 pilot state):** two ACTIVE services on disjoint routes, both slot 1. Request
  T-R1→T-R4 → **ACTIVE** (B1.1). Candidate set = 3 routes incl. chord (B1.2). Each 2-span
  candidate's scoped spectrum = exactly its own route's service (B1.3); chord sees both at
  191.35 THz → contract violation recorded, non-blocking (B1.4–B1.7). Evaluation census = 3 rows
  (mode-1: 2 feasible + 1 chord error; first-feasible termination — B1.5, derivation from
  `admission.py:539-644` loop structure). Recorded hash == hash of the spectrum actually sent for
  every feasible row (B1.8 — worker-recompute consistency, ADR-002 §14.2). Selection = 2-span
  provisionable route at slot 2 (first_fit; slot 1 occupied on candidate links), center =
  191.40 THz exactly (B1.9/B1.10). Chord never selected (B1.9).
- **B2 (slot-independence):** co-link service at slot 2 is visible to a slot-1 request on the
  same links (B2.1/B2.2) — crosstalk visibility is per-link, not per-slot; the contract rejects
  only same-frequency duplicates (B2.3: request at 191.35 THz vs co-link carrier at 191.40 THz →
  admitted).

### C — Edge cases (PASS, 5/5)

State boundaries (degraded included / released excluded — C1); disjoint → `[]` with empty hash ==
ADR-002 §14.2 value (C2); stranded-service invisibility + global-snapshot divergence documented
(C3, INFO-2); duplicate inside a scoped spectrum still rejected by the real contract — the rule
is **not weakened** (C4: `QoT request contract violation: ['active_spectrum[1]: frequency_hz
191350000000000.0 duplicated']`); scoped entry byte-identical to the global-snapshot entry for the
same service — no schema drift between the two paths (C5).

### D — Sealed-evidence impact (PASS, 13/13; MEDIUM-1 caveat)

See MEDIUM-1 (forensic chain + disposition) and INFO-3 (pilot census). Golden QoT values:
**UNAFFECTED** — the vacuous grid's physics is invariant under option (a) (phantom overwritten at
identical frequency; identical GNPy input), and the pilot produced no golden values (BLOCKED runs,
no sealed cells). The STATUS.md "Draft pending §5 independent re-derivation of affected golden QoT
values" is resolved: **no golden value is affected**.

### E — Regression suites (PASS)

| # | Command | Result | Exit | Output |
|---|---|---|---|---|
| E1 | `python3 -m pytest orchestrator/tests/test_active_spectrum_scoping.py -q` | 3 passed | 0 | `outputs/E1_test_active_spectrum_scoping.txt` |
| E2 | `python3 -m pytest orchestrator/tests/test_integration.py -q` | 8 passed | 0 | `outputs/E2_test_integration.txt` (side effects on `evidence/phase7/` restored via `git checkout -- evidence/phase7/` — permitted) |
| E3 | `python3 -m unittest discover -s experiments/campaign/tests` | Ran 53 tests … OK | 0 | `outputs/E3_campaign_unittest.txt` |
| E4 | `python3 -m pytest orchestrator/tests/test_unit.py orchestrator/tests/test_admission_hard_guard.py orchestrator/tests/test_build_deltas.py -q` | 37 passed | 0 | `outputs/E4_unit_hardguard_builddeltas.txt` |
| E4b | same 3 files + `test_active_spectrum_scoping.py` (combined) | **40 passed** | 0 | `outputs/E4b_combined_40.txt` (the "40" figure — OBS-1) |

The 2 pre-existing environmental integration failures cited in the `4d29629` commit message
(leftover pilot state in the shared real DB) are **gone** — consistent with STATUS.md Resolution
(orphaned pilot services a000/a003 released via the documented `reset_live_state` path; post-
condition `live_remaining=0`, `services_remaining=0`, re-verified read-only at D5.1). No test was
weakened to achieve green.

---

## 4. Assumptions and unverifiable items

1. **gnpy-dependent physics not recomputed** (BLOCKED): the D4 "physics invariant" conclusion is
   a code-level derivation (worker dict-overwrite semantics + extraction path), not a numerical
   GNPy re-run. The derivation is exact (same dict key, same carrier object contents → identical
   `initial_spectrum`), but a numerical confirmation would require the gnpy environment.
2. **Live-HTTP end-to-end not performed** (operator lock held; optional per task). In-process
   scenarios use the real contract check; the only stubbed surfaces are `evaluate` (offline
   feasible result) and the adapter (stub), both outside the scope of option (a).
3. **Scenario DB fabrication:** released/quarantined reservation states and the stranded-service
   row were fabricated by direct state writes on temp DBs (the documented release CLI path was
   not used) — this is intentional (the states under test are exactly the out-of-band ones the
   membership rule must handle) and confined to `/tmp/opencode`.
4. **`candidate_path` node naming** ("roadm R1" …) taken from the observed pilot rows and the
   routing layer's `qot_candidate_path()`; not independently re-derived from the topology YAML
   naming (cosmetic; the link-level behavior is what option (a) scopes).
5. The vacuous-grid window end (2026-12-29T12:28:02Z) is the max `created_utc` of the recorded
   evaluations; reservations created after the last evaluation (none observed) would extend it —
   immaterial: b1's release (12:52:29Z) post-dates the window either way (D2.1/D2.3).

## 5. Scope note

Write scope respected: only `evidence/phase10-r2/independent-verification/**` created/modified.
The single permitted side-effect restore (`git checkout -- evidence/phase7/` after E2) was
performed. No commits, no pushes, no destructive git/docker operations. The pre-existing modified
`STATUS.md` / untracked task record noted in earlier context are now committed at `76711b0`
(not mine; untouched). `git status --porcelain` at report time: only this directory (untracked).
Protected reference artifacts: not touched (no hash recomputation required — the commit does not
touch `topology/`, `qot/`, or sealed evidence; `git show --stat 4d29629` confirms 4 files: ADR
doc, `admission.py`, `store.py`, scoping test).

---

## 6. §5 conclusion — may E3-R2 be re-attempted?

**YES — unconditionally on the code; preconditions verified.**

1. The fix is correct and complete for its stated scope: membership rule derived independently
   matches the implementation (A); the F-1R.8 pilot state no longer blocks a request (B1);
   co-link services remain visible at any slot (B2); the contract's duplicate rule is not weakened
   (C4); schema parity with the global path (C5).
2. No golden QoT value is affected (D): the sealed vacuous grid's physics is invariant; its
   recorded hashes carry the MEDIUM-1 provenance caveat (already-invalidated evidence per F-1R.7).
3. Re-run preconditions verified: main DB clean (0 live reservations / 0 active-degraded services,
   D5.1); `reset_live_state` now releases stranded service rows so the b1 class cannot survive
   into a re-run (D5.2); the live unique index is present; regression suites green (E).
4. Known residuals (documented, non-blocking for E3): chord-candidate duplicate (INFO-1, ADR §6
   residual #1 — candidate fails, request does not block; chord never selected under default
   policy); `restoration.py` global snapshot (INFO-2, ADR §6 residual #2 — E3 does not exercise
   restoration).
5. **Conditions of re-attempt** (operational, not code): run under the operator lock as planned
   (`scripts/run-e3-r2.sh` — A0's job, not run here); keep the pilot's HALT evidence
   (`evidence/phase10-r2/runs/p10-e003-s1001-a6-qot-aware-k-first-fit-20261229T192739Z`,
   unsealed/preserved) as the F-1R.8 baseline; cite sealed vacuous cells only with the MEDIUM-1
   caveat.

## 7. Limitations

- gnpy absent → no numerical worker re-run (see §4.1); qot suite BLOCKED.
- Offline stubs for `evaluate`/adapter in B (real contract check retained) — sufficient for the
  scoping semantics under test; the live-HTTP path is untested here (§4.2).
- This report verifies commit `4d29629` at tree `76711b0`; any subsequent implementation change
  requires re-verification of sections A–C (the script is re-runnable: `python3
  evidence/phase10-r2/independent-verification/verify_adr004.py`, exit 0 = all pass).

## Appendix — raw outputs (this directory)

- `verify_adr004.py` — the verification script (sections A–D; 44 checks; exit code).
- `outputs/verify_adr004_output.txt` — full run output (44 PASS / 0 FAIL, exit 0).
- `outputs/E1..E4b_*.txt` — test-suite runs with commands and exit codes.
- `LEDGER.md` — commands, timestamps, exit codes, environment.
