# Campaign 1-R2 / E3-R2 — status: BLOCKED (F-1R.8 / ADR-004)

**Date:** 2026-12-29. **Driver:** fixed (`run_campaign.py` `hold_expiry_abs` /
`release_expired`, commit `1f33ab2`). **Launcher:** `scripts/run-e3-r2.sh`
(commit `60a802b`), separate run-store root `evidence/phase10-r2/runs/`.

## What this is

A fixed-driver re-run of the E3 blocking grid (30 seeds × 5 arms) to recover a
valid measurement after F-1R.7 showed the 1-R / December E3 "0/1500 blocked"
headline was physically vacuous (hold times never enforced; true concurrency 1).
With holds enforced, real spectrum concurrency occurs and the 8-slot ceiling is
exercised. This is a NEW measurement, not a reproduction of December or 1-R.

## Outcome: BLOCKED at the §6.1 pilot gate (first cell)

The pilot (`scripts/run-e3-r2.sh pilot`) HALTed on its FIRST cell:

- Run dir: `runs/p10-e003-s1001-a6-qot-aware-k-first-fit-20261229T192739Z`
  (UNSEALED, preserved per protocol — a failed/killed dir never counts).
- Error: `SystematicQoTError: active_spectrum[1]: frequency_hz
  191350000000000.0 duplicated` (3 consecutive requests, every candidate,
  identical signature → TASK-A5-004 hard-guard HALT).

## Root cause (F-1R.8)

With holds enforced, ≥2 services are simultaneously ACTIVE. The reference-
diamond's disjoint routes reuse the same slot: e.g. a000 on `L-R1-R2`/`L-R2-R4`
slot 1 and a001 on `L-R1-R3`/`L-R3-R4` slot 1 are both active at once, both
`center_frequency_hz = 191.35 THz`. The link-level allocator correctly allows
this (disjoint links, no conflict), but the QoT request's `active_spectrum` is a
flat frequency-keyed list, so two same-frequency active services trip the
contract's duplicate-frequency check (`qot/contract.py:224`); the worker's
`spectrum: dict[float, Carrier]` (`qot/worker.py:364`) cannot represent two
carriers at one frequency either.

**Evidence** (the run's own rows in `runtime/orchestrator/orchestrator.db`):
- `services`: a000 active slot 1, a001 released slot 1, a003 active slot 1 —
  all `center_frequency_hz = 191350000000000.0`.
- `reservations`: a000 on `L-R1-R2`+`L-R2-R4`; a001/a003 on `L-R1-R3`+`L-R3-R4`
  (disjoint link sets, same slot).
- `qot_evaluations`: a002/a004/a005 every candidate → `qot_error: ... frequency_hz
  191350000000000.0 duplicated`.
- `release-log.csv`: positive `expiry_s`, `release_latency_s ≈ +0.3 s` — the
  F-1R.7 fix is working (releases happen AFTER expiry, not before).

**Why never seen before:** every prior experiment ran ≤1 concurrent active
service (E1/E2/E4 ended with 0 active; E3 was the vacuous concurrency=1
campaign). No test exercises 2 concurrent services in `active_spectrum`. The
F-1R.7 fix is the first to make real concurrency occur.

## Disposition

- The F-1R.7 driver fix + regression test **stand** (correct, tested; 53/53).
- The vacuous 1-R E3 cells stay **sealed and untouched** (150 sealed, verified).
- The unsealed E3-R2 pilot dir is **preserved** as evidence.
- **ADR-004** (`docs/decisions/ADR-004-qot-active-spectrum-concurrency.md`) is
  raised for the QoT-subsystem decision (per-link/per-route active_spectrum vs
  multi-carrier worker model vs E3 scope concession). No contract change is made
  silently.
- **No E3-R2 cells are produced until ADR-004 resolves.** E3-R2 is BLOCKED —
  not silently skipped, not force-run against a contract it violates.

## Reproduce

```
bash scripts/run-e3-r2.sh preflight   # cold-boot/warm-start the stack
bash scripts/run-e3-r2.sh pilot       # HALTs on first cell (F-1R.8) — expected until ADR-004
bash scripts/run-e3-r2.sh status      # 0 / 150 sealed (blocked)
```

## Resolution (2026-12-29)

- **ADR-004 resolved: option (a)** (user decision) — per-link/per-route
  `active_spectrum` scoping. Implemented in commit `4d29629`
  (`store.active_spectrum_for_links` + `_select` per-candidate scoping +
  3 regression tests). QoT contract/worker unchanged. Status stays Draft
  pending the §5 independent re-derivation of affected golden QoT values.
- **Orphaned pilot state cleaned** via the documented driver mechanism
  (`experiments/campaign/run_campaign.py::reset_live_state`, which uses the
  documented `orchestrator/cli.py release` CLI — a state update, NOT a
  deletion; the append-only ledger is preserved). Released:
  `p10-e003-s1001-a6-qk-ff-20261229T192739Z-a000` and `-a003` (both rc=0).
  Post-condition verified: `live_remaining=0`, `services_remaining=0`.
- **Verification post-cleanup**: `orchestrator/tests/test_integration.py`
  8/8 PASS (the 2 pre-existing environmental Reconciler failures — leftover
  pilot state — are gone; no test was weakened). Campaign suite 53/53.
  `evidence/phase7/` side-effects of the integration run reverted.
- **Next**: independent verification of option (a) (ADR-004 §5), then
  E3-R2 pilot re-run, then the full grid.

### §5 independent verification result (TASK-LE-IV-ADR004, 2026-12-29)

- Verifier: independent-verification agent (not the implementation author).
  Evidence: `evidence/phase10-r2/independent-verification/` (REPORT.md,
  LEDGER.md, verify_adr004.py, outputs/). All sections A–E **PASS**; qot
  suite BLOCKED (gnpy not installed locally; option (a) is worker-independent
  — `git show 4d29629 -- qot/` = 0 lines).
- **No golden QoT value is affected**: the sealed vacuous-1R grid's snapshot
  hashes all represent the phantom E1-b1 (non-live reservations during the
  grid); worker overwrites it at the identical frequency key ⇒ sealed physics
  values stand. MEDIUM-1 citation caveat recorded in ADR-004 §6.4.
- Findings resolved: MEDIUM-1 (caveat documented), LOW-1 (empty-link fallback
  now fails fast + test), LOW-2 (comment corrected). OBS/INFO items accepted.
- **E3-R2 re-attempt APPROVED** (operational conditions only: operator lock;
  preserve pilot HALT evidence; cite sealed cells with the MEDIUM-1 caveat).