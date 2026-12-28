# LE-007 Remediation Evidence — F-LE007-01 / F-LE007-02 (gate G7 follow-up)

- **Date (UTC):** 2026-12-28T16:21:00Z
- **Branch:** `task-le-optical-link-engineering` (uncommitted; HEAD `09e0edd`)
- **Environment:** CPython 3.12.16 via `uv` (`/tmp/opencode/le-venv`), pytest 9.2.0, PyYAML 6.0.5. Zero Docker images; `gnpy`/`mininet_optical` not importable. (See architecture-decisions.md §4 for the interpreter drift from the 2026-12-21 baseline.)
- **Delegation note:** the A5 subagent assigned to this step terminated with a provider
  limit before making any edits (verified: no xfail marker changes, no evidence files).
  The two strict-XFAIL marker removals below were performed inline by **A0 (lead
  integrator)** as a mechanical integration step — no expected value, assertion or
  golden was written or modified by A0; A5's original strict-XFAIL assertions are
  preserved verbatim. A5's independent adversarial review (LE-009) re-verifies these.

## 1. Defects remediated (open → closed)

| ID | Severity | Status | Fix |
|---|---|---|---|
| F-LE007-01 | MEDIUM | **CLOSED** | `budget.py`: separate `fiber_resolved` flag from `lengths_known`; unresolved edge attenuation now yields semantic `None` for `fiber_loss_db`, `fiber_aging_db`, `physical_loss_db`, `total_allocated_db`, `received_power_dbm`, `raw_margin_db`, `residual_margin_db` with status `indeterminate` and the original `missing_input:` reasons (CONTRACTS §5.1 null semantics). |
| F-LE007-02 | MEDIUM | **CLOSED** | `models/chromatic_dispersion.py` + `reach.py`: `spectral_width_nm == 0.0` / `bit_rate_gbps == 0.0` on a validated scenario now produce `non_physical_value:` reasons and `not_evaluated` dispersion constraints → `ReachResult.status == "indeterminate"`; the misleading length-specific `negative_length:` UnitError at the scenario boundary is gone. NaN/inf/bool/negative rejections unchanged. |

A2's changed files (sha256, from the A2 handoff):
- `engineering/optical_engineering/budget.py` — `f7a92062c7911b02e6cad9bb57f8b399e5e50b39de26fbcc147b6c20e3805f15`
- `engineering/optical_engineering/models/chromatic_dispersion.py` — `837edb64f8c407765ba988e4c50e67db9f44bc749b678f7b9fd38d00f0ea3cf6`
- `engineering/optical_engineering/reach.py` — `ea59a069ccd13c606695a19f86730633621ffc75cbe1768d8bb60802812690a2`

## 2. A0-inline test-marker changes (mechanical; assertions untouched)

- `engineering/tests/scenarios/test_graph_topologies.py` — removed the strict `@pytest.mark.xfail` decorator on `test_unresolved_attenuation_must_not_report_zero_fiber_loss` (F-LE007-01).
- `engineering/tests/scenarios/test_graph_negatives.py` — removed the strict `@pytest.mark.xfail` decorator on `test_zero_dispersion_input_must_not_raise_length_prefixed_error[spectral_width_nm|bit_rate_gbps]` (F-LE007-02).
- No assertion, tolerance, fixture or golden value changed. Historical failing output remains intact in `LE-007-findings.md` and `LE-007-system-test-campaign.md` (not edited).

## 3. Verification commands (exact, 2026-12-28T16:21Z)

```text
$ ./engineering/tests/run_all.sh
  TOTAL 448 passed, 0 failed, 2 skipped, 0 xfailed, 0 errors; OVERALL EXIT CODE: 0
  (catalog 41, unit 130, golden 67, properties 88, scenarios 37, cli 42, adapters 43+2 skip)

$ python3 -m pytest engineering/tests -q
  448 passed, 2 skipped                                        exit 0

$ python3 -m pytest engineering/tests/golden -q
  67 passed                                                    exit 0

$ ./scripts/labctl topology validate topology/reference-diamond.yaml
  VALIDATE RESULT: PASS (0 errors)                             exit 0

$ python3 -m pytest topology-tests -q
  43 passed                                                    exit 0

$ sha256sum -c engineering/evidence/implementation/baseline-hashes.txt
  19/20 OK; scripts/labctl differs only by the authorized additive
  LE-005 linkcalc case (sha256 0af55345e4a3d72a47ec89e27db865fb909b0a87d7c2ca3764f216005f5e6364)
```

Before this remediation: `run_all.sh` exit 1 (445 passed + 3 strict-XFAIL XPASS). After: exit 0, zero xfails.

## 4. Contract tension recorded (no contract change made)

A2 kept the pure-core `negative_length:` error prefixes in `dispersion_reach_km` /
`max_bit_rate_gbps` / `gaussian_broadening_ps` because the frozen golden test
`engineering/tests/golden/test_golden_semantics.py::test_dispersion_dimensional_boundaries_raise_typed_errors`
asserts them and the golden suite must stay 100% green without test edits. The
`non_physical_value:` handling was placed at the scenario/wrapper boundary where
F-LE007-02 actually occurred. A0 accepts this placement; no ADR amendment needed
(F-LE007-02's contract violation was at the validated-scenario boundary, now fixed).

## 5. Verdict

**No critical, high or medium defect remains open.** F-LE007-01 and F-LE007-02 closed;
F-A5-1 (HIGH, course-material arithmetic, flagged by design per A0 ruling R-LE004-1) is
not an engine defect and stays flagged in scenario notes/reports. Remaining known items:
F-A5-7 (LOW, scenario description prose), F-LE007-03/04 (LOW, documented v1 repeater
limitations), obs-1/obs-2 (INFO, harness/environment).

**No simulator was executed.** 2 Docker probes remain environment-blocked; `qot/tests`
(BLOCKED: no `gnpy` module) and `orchestrator` integration tests (BLOCKED: no live
adapter) remain as recorded in `LE-007-system-test-campaign.md`. All 26 capability-matrix
entries remain `unsupported`/`neither`; `require_mapping` raises `CapabilityDenied`.
