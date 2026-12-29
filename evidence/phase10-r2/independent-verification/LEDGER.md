# LEDGER — A5 independent verification of ADR-004 option (a) (`4d29629`)

All commands run from `/workspaces/sdon_lab` (repo root), branch `phase10-campaign-execution`,
HEAD `76711b034978e3d42c12cf990832bc95cd91684e` (docs-only on top of subject commit `4d29629`;
verified `git show --stat 76711b0` touches only `.tasks/` + `evidence/phase10-r2/STATUS.md`).
Python 3.12.3. gnpy NOT installed (`python3 -c "import gnpy"` → ImportError) → qot suite BLOCKED.
Main DB accessed read-only only (`file:runtime/orchestrator/orchestrator.db?mode=ro`).
Timestamps UTC.

| # | Time (UTC) | Command | Exit | Outcome |
|---|---|---|---|---|
| 1 | 2026-12-29T21:14Z (approx, pre-report) | `python3 evidence/phase10-r2/independent-verification/verify_adr004.py` (tee → `outputs/verify_adr004_output.txt`) | 0 | 44 PASS / 0 FAIL (A:11, B:15, C:5, D:13). Intermediate development failures (script bugs in MY expectations, not implementation) resolved before the recorded run — see REPORT §0/§2 OBS-1/§4.3 |
| 2 | 2026-12-29T21:15Z | `python3 -m pytest orchestrator/tests/test_active_spectrum_scoping.py -q` (→ `outputs/E1_test_active_spectrum_scoping.txt`) | 0 | 3 passed in 0.22s |
| 3 | 2026-12-29T21:15Z | `python3 -m pytest orchestrator/tests/test_integration.py -q` (→ `outputs/E2_test_integration.txt`; run twice for capture integrity) | 0 | 8 passed (8.50s / 8.53s); side effects restored: `git checkout -- evidence/phase7/` after each run |
| 4 | 2026-12-29T21:16Z | `python3 -m unittest discover -s experiments/campaign/tests` (→ `outputs/E3_campaign_unittest.txt`) | 0 | Ran 53 tests in 0.104s — OK |
| 5 | 2026-12-29T21:16Z | `python3 -m pytest orchestrator/tests/test_unit.py orchestrator/tests/test_admission_hard_guard.py orchestrator/tests/test_build_deltas.py -q` (→ `outputs/E4_unit_hardguard_builddeltas.txt`) | 0 | 37 passed in 1.00s |
| 6 | 2026-12-29T21:16Z | `python3 -m pytest …three files… orchestrator/tests/test_active_spectrum_scoping.py -q` (combined; → `outputs/E4b_combined_40.txt`) | 0 | **40 passed** in 1.23s — the task's "40" figure = 37 + 3 scoping tests (REPORT §2 OBS-1); `--collect-only`: 37 + 3 |
| 7 | 2026-12-29T21:16Z | `git status --porcelain` | 0 | only `?? evidence/phase10-r2/independent-verification/` (this directory); no implementation diffs vs HEAD |

## Read-only DB forensics (inline python3 sqlite3, `mode=ro` URI; no sqlite3 CLI)

Key queries (all reproduced inside `verify_adr004.py` sections D; full SQL in script):
- vacuous-1R E3 evaluation census: 31 616 rows, 1 distinct snapshot hash
  (`8d012d73590339c13645da241e62c0022b585393e6026685a9b5bbcbbfad9841`), all feasible=1, slot=1,
  window [2026-12-28T19:22:38Z .. 2026-12-29T12:28:02Z].
- pilot (`p10-e003-s1001-a6-qk-ff-20261229T192739Z`): 69 evaluation rows — NULL-hash×60
  (a002/a004/a005 × 15 duplicate-frequency `qot_error`), `8d012d73…`×6 (a001/a003),
  `4f53cda1…`×3 (a000, empty spectrum); terminal states RELEASED×3 / BLOCKED_QOT×3 /
  BLOCKED_INVALID×1.
- E1-b1 (`p10-e001-s1-20261228T192201Z-b1`): 12 events spanning 2026-12-28T19:22:04Z →
  2026-12-29T12:52:29Z; reservations L-R1-R2/1 + L-R2-R4/1, state `released`, updated
  2026-12-29T12:52:29Z; 21 076 E3 reservations on the same (link, slot) pairs (unique-index
  proof of pre-grid non-liveness); cell-1 `reset-state.json`: `released: []`, `live_remaining: 0`.
- hash recomputation via `qot.contract.snapshot_sha256`: empty `[]` → `4f53cda1…b945`
  (ADR-002 §14.2 prefix match); one slot-1 QPSK service → `8d012d73…` (matches all vacuous rows).
- current live state: 0 live reservations, 0 active/degraded services (D5.1).

## Environment limitations

- gnpy not installed → `qot/` suite BLOCKED (not run, nothing installed). Option (a) is
  worker-independent: `git show 4d29629 -- qot/` = 0 lines; the real contract check
  (`qot/contract.py` build_request validation) runs without gnpy and was exercised in sections
  B/C.
- No live-HTTP end-to-end (operator lock `runtime/phase10-driver.lock` held; optional per task).
- `scripts/run-e3-r2.sh` NOT run (A0's job; would violate the lock).

## Deliverables (this directory)

- `REPORT.md` — method/independence, conventions, verdicts A–E, severity-ordered findings
  (MEDIUM-1 phantom-hash provenance; LOW-1 empty-link fallback; LOW-2 comment inaccuracy;
  OBS-1 count reconciliation; INFO-1..3), §5 conclusion (E3-R2 re-attempt: YES), assumptions,
  limitations.
- `verify_adr004.py` — re-runnable verification script (exit 0 = all pass).
- `outputs/` — raw run + test outputs (6 files).
- `LEDGER.md` — this file.
