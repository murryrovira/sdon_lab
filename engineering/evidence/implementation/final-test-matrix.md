# Final test matrix — plan §14 acceptance checklist vs actual verification state

- **Task:** TASK-LE-008 (gate G8 documentation/evidence package), author A6
- **Date (UTC):** 2026-12-28
- **Repository:** `/workspaces/sdon_lab` · HEAD `09e0eddc292f…` (task deliverables
  uncommitted/untracked, as recorded in `LE-007-system-test-campaign.md` §2)
- **Runtime:** CPython 3.12.16 (`/tmp/opencode/le-venv`), pytest 9.2.0,
  PyYAML 6.0.5. Zero Docker images; `gnpy`/`mininet_optical` not importable.
- **Rule applied:** every row cites the evidence that backs it; BLOCKED means
  environment-blocked with an exact recorded reason — never counted as passing.
  Where a checklist item is an A0/A5 activity rather than a delivered artefact,
  the row says PENDING and names the owner.

Statuses: **PASS** (verified, cited) · **PASS (with caveat)** · **BLOCKED**
(environment, exact reason) · **N/A** (no such combination can exist) ·
**PENDING** (downstream owner activity).

## 1. Architecture and extensibility

| # | Checklist item (plan §14) | Status | Evidence |
|---|---|---|---|
| A1 | New `engineering/` subsystem exists and is independent of the current SDON topology schema | PASS | `docs/decisions/ADR-003…`; `engineering/ARCHITECTURE.md`; import-independence tests: `tests/unit/test_engine_import_independence.py`, `tests/catalog/test_import_independence.py`, `tests/integration/adapters/test_adapter_import_independence.py` (448-test run, `LE-007-remediation-evidence.md` §3) |
| A2 | Existing topology schema v1 and reference diamond retain their original behavior | PASS | `regression-test-report.txt`: `labctl topology validate` PASS; `topology-tests` 43 passed; 5/5 regenerated artifacts byte-identical; `sha256sum -c baseline-hashes.txt` 19/20 OK (only authorized additive `scripts/labctl` differs, `architecture-decisions.md` §4) |
| A3 | Fiber properties are data-driven and wavelength-aware | PASS | `profile.py` resolver + `ResolutionTrace`; `tests/catalog/` 41 passed incl. wavelength-resolution negatives (`schema-validation.txt`) |
| A4 | Adding a new fiber using existing model properties requires no calculator code change | PASS | G2 keystone `tests/catalog/test_extensibility.py`; **A6 re-verified 2026-12-28**: worked example `engineering/examples/worked-profile/` loads, resolves (linear interpolation 0.33 dB/km @1550) and runs end-to-end via `labctl linkcalc --catalog` with zero code change (§4 below) |
| A5 | New physics can be added through a documented model interface | PASS | `models/interfaces.py` `ModelProtocol` + registry `models/__init__.py`; guide: `engineering/PROFILES.md` §5; v1 models already follow the pattern (`FORMULA_ID`/`MODEL_VERSION`/`CONVENTIONS`) |
| A6 | Profile and component provenance is validated and hashed | PASS | `provenance.py` (frozen rules incl. `synthetic_without_note:`, revision+url for standard/datasheet/paper); per-file SHA-256 in `Catalog`; provenance tests (`tests/catalog/test_provenance.py`) |
| A7 | Unsupported wavelengths/profiles are rejected rather than silently approximated | PASS | `WavelengthRangeError: wavelength_out_of_coverage:` / `interpolation_undeclared:` (verified live on the worked example, §4); `unknown_fiber_profile:` (verified, exit 2); 26/26 `CapabilityDenied` (`simulator-integration-report.md` §3) |

## 2. Analytical functionality

| # | Checklist item | Status | Evidence |
|---|---|---|---|
| B1 | Power budgets include fiber, connector, splice, splitter and reserve breakdowns | PASS | `budget.py` (`course-power-budget-v1`); golden Exam B PON + T2.3 P2 (`golden-test-report.txt`); CLI verified 2026-12-28 (§4) |
| B2 | FEC treatment is explicit and ambiguous exam input is surfaced | PASS | dual-interpretation `fec_interpretations`, warning `fec_treatment_ambiguous`, status `indeterminate` (`budget.py` CONVENTIONS; Exam B PON golden 0.2/4.2 dB; CLI output verified §4) |
| B3 | Course dispersion equation is implemented with documented units | PASS | `course-dispersion-reach-v1` + `CONVENTIONS` (440 course-specific, plan §12.3); `docs/FORMULAS.md` §4; golden P1a/P1b |
| B4 | Signed dispersion accumulation and DCF compensation work | PASS | `course-signed-dispersion-accumulation-v1` (per-segment abs forbidden); T2.3 P5 golden 17.3 km/3.7 km zero residual; CLI `compensate` verified §4 |
| B5 | PMD estimates are calculated and are not marked pass without a threshold | PASS | `course-pmd-sqrt-law-v1`; `not_evaluated` without `allowable_delay_ps` (all delivered scenarios — exams give no threshold, plan §12.4); `tests/unit/test_pmd.py` + threshold sweeps (`property-test-report.txt`) |
| B6 | Attenuation/dispersion/PMD reach constraints are independent and comparable | PASS | `reach.py` three-state constraints; T2.3 P4 golden 63.5556 km attenuation vs 352 km dispersion, PMD `not_evaluated`, overall `indeterminate` (CLI verified §4) |
| B7 | EDFA and 3R placement are separate planning decisions | PASS (with caveat) | `repeaters.py` (`course-gain-budget-v1`): EDFA ≠ 3R, 3R resets only declared impairments. Caveats: F-LE007-03 (v1 records 3R resets in `assumptions` only, no per-segment reset arithmetic) and F-LE007-04 (required gain = segment fiber loss only; band/output checks always `None`) — documented limitations, `LE-007-findings.md` |

## 3. Validation

| # | Checklist item | Status | Evidence |
|---|---|---|---|
| C1 | All T2.3 Problems 1–5 have golden scenarios | PASS | 7 course scenario files (P1a ×2 windows, P1b, P2, P3, P4, P5); `tests/golden/` 67 passed; `derive_golden.py` PASS (`golden-test-report.txt`) |
| C2 | Both uploaded exam PDFs have machine-readable scenarios | PASS (with caveat) | 5 exam scenario files (exam-b-pon-6km, exam-b-10g ×2 arms, exam-v-pon-6km, exam-v-g655-700km). Caveat: the PDFs themselves are not in the workspace; scenarios were transcribed from the plan §8 Phase 4 golden-check list (each record's `extraction_note` says so) — no direct-PDF transcription is claimed |
| C3 | Known source discrepancies are preserved and flagged | PASS | 60 vs 50 km (P1b assumptions + discrepancy variant 0.815 Gbps); 135.9 dB vs 135 dB flagged shortfall 0.9 dB, never marked sufficient (F-A5-1, ruling R-LE004-1/2); FEC ambiguous dual; A0-11 two G.655@1550 profiles; PMD no threshold (`LE-007-findings.md`, `architecture-decisions.md` §2–3) |
| C4 | Negative, property, sensitivity, boundary and graph tests pass | PASS | catalog 41, unit 130, properties 88, scenarios 37 — all in the 448-pass run (§4) |
| C5 | Current SDON regression tests pass | PASS (with BLOCKED parts) | topology-tests 43 PASS; observability/experiments PASS; orchestrator 44 PASS + 8 **BLOCKED** (no live adapter at 127.0.0.1:8090); `qot/tests` **BLOCKED** (`ModuleNotFoundError: No module named 'gnpy'`) — `regression-test-report.txt`, `LE-007-system-test-campaign.md` §4 |
| C6 | Simulator tests run only for declared-supported model combinations | N/A | **Zero declared-supported combinations exist** (26/26 `unsupported`/`neither`); therefore no simulator test can run. The 2 Docker-probe tests are environment-BLOCKED (zero images) with exact reasons — never counted as passing (`simulator-capability-matrix.json`, `simulator-integration-report.md`) |
| C7 | Same inputs/models produce reproducible results and provenance | PASS | `tests/properties/test_reproducibility.py` (10 tests): byte-identical canonical JSON excl. `timestamp_utc`, hash manifests, drift detection (`property-test-report.txt`) |

## 4. Handoff

| # | Checklist item | Status | Evidence |
|---|---|---|---|
| D1 | `labctl linkcalc` is documented and works without Docker | PASS | `engineering/README.md` §1; every published command re-run and exit-checked by A6 on 2026-12-28 (§5 below); no Docker/stack/network used |
| D2 | Fiber-profile authoring guide exists | PASS | `engineering/PROFILES.md` (+ worked example `engineering/examples/worked-profile/`, validated live §5) |
| D3 | Formula/model limitations and simulator capability matrix are published | PASS | `engineering/docs/FORMULAS.md`, `engineering/docs/SIMULATOR-CAPABILITY.md`, `engineering/evidence/implementation/limitations.md` |
| D4 | Evidence files and checksums are present | PASS | this directory: `evidence-index.md`, `final-test-matrix.md`, `limitations.md`, `SHA256SUMS` (2026-12-28) |
| D5 | A5 has completed an independent review | PASS (LE-007) / PENDING (LE-009) | `LE-007-system-test-campaign.md`, `LE-007-findings.md`, `LE-007-remediation-evidence.md` (A5 independent verification, not implementation author). The final review task `TASK-LE-009` is queued, not yet performed |
| D6 | A0 has recorded final acceptance and remaining limitations | PENDING | A0 activity; inputs prepared: `limitations.md` + this matrix. Not claimed by A6 |

## 5. A6 verification log (commands actually run for this package, 2026-12-28)

All from `/workspaces/sdon_lab` with `export PATH="/tmp/opencode/le-venv/bin:$PATH"`:

| Command | Exit | Observed |
|---|---|---|
| `./scripts/labctl linkcalc validate engineering/scenarios/course/t23-p2-g653-50km.yaml` | 0 | `VALIDATE RESULT: PASS (0 errors…)` |
| `./scripts/labctl linkcalc budget engineering/scenarios/exams/exam-b-pon-6km.yaml` | 0 | status `indeterminate` (FEC ambiguous — both interpretations reported) |
| `./scripts/labctl linkcalc dispersion engineering/scenarios/course/t23-p1a-1550nm.yaml` | 0 | dispersion outputs + reach forms rendered |
| `./scripts/labctl linkcalc pmd engineering/scenarios/exams/exam-b-10g-g655-1550.yaml` | 0 | PMD delay computed; feasibility `not_evaluated` (no threshold); `assumed_connector_count` warning |
| `./scripts/labctl linkcalc reach engineering/scenarios/course/t23-p4-g655-700km.yaml` | 0 | `max_unregenerated_reach_km: 63.6`, limiting `attenuation`; PMD `not_evaluated` keeps overall `indeterminate` |
| `./scripts/labctl linkcalc compensate engineering/scenarios/course/t23-p5-smf-dcf.yaml` | 0 | status `feasible`; L_smf 17.3 km algebraic vs 20 km slide design kept distinct |
| `./scripts/labctl linkcalc repeaters engineering/scenarios/course/t23-p4-g655-700km.yaml` | 0 | status `infeasible`; shortfall 0.9 dB vs declared 135.9 dB claim; never marked sufficient |
| `./scripts/labctl linkcalc all engineering/scenarios/exams/exam-b-pon-6km.yaml` | 0 | all six sections in one envelope |
| `./scripts/labctl linkcalc budget … --format json` | 0 | canonical JSON; full provenance envelope keys present |
| `./scripts/labctl linkcalc validate engineering/scenarios/nope.yaml` | **2** | `ERROR: missing_file: …` |
| `./scripts/labctl linkcalc validate … --catalog /tmp` | **2** | `ERROR: unknown_fiber_profile: ['course-g652'] …` |
| Worked-example loader check (`validate_profile_file` + `load_catalog` + `resolve_fiber_properties`, `PROFILES.md` §4) | 0 | `file errors: []`; attenuation 0.33 `linear_interpolation`; dispersion 4.5 `exact`; 1600 nm → `wavelength_out_of_coverage:` |
| `./scripts/labctl linkcalc validate engineering/examples/worked-profile/scenarios/demo-vendor-x-20km.yaml --catalog engineering/examples/worked-profile/catalog` | 0 | `VALIDATE RESULT: PASS` |
| `./scripts/labctl linkcalc budget …(worked example) --catalog …` | 0 | `Status: feasible`; physical_loss_db 7.60; residual_margin_db 21.40 |
| `./engineering/tests/run_all.sh` | 0 | **448 passed, 0 failed, 2 skipped, 0 xfailed, 0 errors** (UTC 16:23:16–16:23:34); skips = the 2 environment-blocked Docker probes with exact reasons |

## 6. Honest statement on simulator execution

**Simulator execution is BLOCKED and no analytical-only result is
simulator-validated.** Zero Docker images exist on this host; `gnpy` and
`mininet_optical` are not importable; all 26 capability-matrix reports are
`unsupported`/`neither` and `require_mapping()` raises `CapabilityDenied` for
every delivered combination. Every number produced by `labctl linkcalc` in this
repository is an **analytical textbook calculation** with course-provided
inputs — it carries `evidence_class`-style labelling (e.g.
`gain_budget_estimate` for repeater plans) and must never be cited as a GNPy
QoT result or a Mininet-Optical emulation observation (plan §12.5). The
environment-blocked tests (2 Docker probes, `qot/tests`, orchestrator
integration, stack suites) are listed with exact reasons in
`LE-007-system-test-campaign.md` §4 and `docs/TESTING.md` §4 and are NOT
represented as passing anywhere in this package.

## 7. Gate G8 acceptance

**A new developer can add a supported fiber profile from the guide, validate
it, and run a scenario without touching calculation code: VERIFIED.** Path:
`engineering/PROFILES.md` §2 procedure → worked example
`engineering/examples/worked-profile/` (§4/§5 above) → `labctl linkcalc
validate|budget … --catalog …` exit 0. The guide also states the two boundaries
a new developer must respect: genuinely new physics requires a model behind
`models/interfaces.py` with independent golden tests (PROFILES.md §5), and
simulator representability is a separate, fail-closed question (PROFILES.md §6).
