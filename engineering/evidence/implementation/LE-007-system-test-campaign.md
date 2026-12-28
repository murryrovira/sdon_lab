# LE-007 — System-level test campaign (gate G7) — Independent verification

- **Task:** TASK-LE-007 (A5 / independent verification, not implementation author)
- **UTC captured:** 2026-12-28T15:52:59Z .. 16:06:40Z
- **Repository / HEAD:** `/workspaces/sdon_lab` · `09e0eddc292f0887de9292da94e14a83a1279f89` (baseline HEAD `416e0a4...`)
- **Runtime:** Python 3.12.16 installed via `uv` into `/tmp/opencode/le-venv` (host `python3` absent at session start; A0 environment drift), pytest 9.2.0, PyYAML 6.0.5. All python3 commands use `export PATH="/tmp/opencode/le-venv/bin:$PATH"`.
- **Environment limits:** Docker daemon runs with **ZERO images** (baseline had 2 `sdon-lab` images); `gnpy`, `mininet_optical`, `docker`, `jsonschema` not importable. All analytical suites ran offline with those imports forcibly blocked via a `sitecustomize` meta_path guard inherited by subprocesses.
- **G7 verdict:** **PASS with documented BLOCKED simulator-execution tests and 3 strict-XFAIL MEDIUM boundary defects** (no critical/high defect in formulas, units, provenance or simulator mapping).

## 1. File-level change summary (strictly inside writable paths)

| Path | Type | Purpose |
|---|---|---|
| `engineering/tests/properties/property_helpers.py` | NEW | Shared builders: real landed scenario dict mutation → `validate_scenario`, temporary catalogue copies, `dataclasses.replace` variants |
| `engineering/tests/properties/test_monotonic_invariants.py` | NEW | 78 deterministic sweep tests covering all 11 plan §9.4 invariants + separate attenuation/chromatic/PMD constraints + wavelength resolution/dimensional guards |
| `engineering/tests/properties/test_reproducibility.py` | NEW | 10 reproducibility tests (plan §9.8): byte-identical canonical JSON, full hash manifest, profile-edit hash drift, stale/missing version failures, report regeneration from stored JSON, no unrecorded defaults |
| `engineering/tests/scenarios/graph_helpers.py` | NEW | Shared chain/topology builders using real landed YAML documents |
| `engineering/tests/scenarios/test_graph_topologies.py` | NEW | 34 passed + 3 strict XFAILs: linear P2P, 2 splitters in series, splitter branches with different losses, 2 alternative paths, mixed fiber types, multiple wavelength windows, explicit inventories, reel-rate vs discrete reel-count, EDFA gain limits & 3R boundary, unreachable designs |
| `engineering/tests/scenarios/test_graph_negatives.py` | NEW | Exact frozen error classes + rule-class prefixes for dangling node, duplicate edge, cycle, endpoint mismatch, disconnected/parallel paths, unknown references, bad lengths/wavelengths/versions; `CapabilityDenied` on all 26 unsupported mappings |
| `engineering/tests/run_all.sh` | NEW (executable, `chmod +x`) | One-command offline runner for all 7 engineering suites; prints per-suite and total exit codes plus pass/fail/skip/xfail/error counts; skip reasons printed verbatim; skipped/xfailed never counted as passed; XPASS treated as FAIL |
| `engineering/evidence/implementation/schema-validation.txt` | NEW | Schema/catalog + negative validation evidence |
| `engineering/evidence/implementation/golden-test-report.txt` | NEW | Golden course/exam verification report + independent derivations |
| `engineering/evidence/implementation/property-test-report.txt` | NEW | Property/sensitivity/reproducibility report |
| `engineering/evidence/implementation/regression-test-report.txt` | NEW | Full §9.6 regression campaign with exact commands/exit codes/stdout |
| `engineering/evidence/implementation/simulator-integration-report.md` | NEW | Honest simulator capability / BLOCKED integration report |
| `engineering/evidence/implementation/LE-007-findings.md` | NEW | Severity-ordered findings with file:line + exact reproductions |
| `engineering/evidence/implementation/LE-007-system-test-campaign.md` | NEW | This report |

**Untouched (verified):** `engineering/optical_engineering/**`, `engineering/schemas/**`, `engineering/profiles/**`, `engineering/scenarios/**`, `scripts/labctl`, `CONTRACTS.md`, `ADR-*`, `.tasks/**`, `topology/**`, `models/gnpy/**`, `qot/**`, and all pre-existing files under `engineering/evidence/implementation/` (including `baseline.md`, `baseline-hashes.txt`, LE-002..LE-006 reports, `simulator-capability-matrix.json`).

## 2. Exact test commands + results (counts / exit codes)

| # | Command (repo root, LE-venv PATH) | Exit | Counts / status |
|---|---|---|---|
| 1 | `python3 -m pytest engineering/tests/catalog -q` | 0 | 41 passed |
| 2 | `python3 -m pytest engineering/tests/unit -q` | 0 | 130 passed |
| 3 | `python3 -m pytest engineering/tests/golden -q` | 0 | 67 passed |
| 4 | `python3 -m pytest engineering/tests/properties -q` | 0 | 88 passed |
| 5 | `python3 -m pytest engineering/tests/scenarios -q` | 0 | 34 passed, 3 xfailed (strict, documented F-LE007-01/02) |
| 6 | `python3 -m pytest engineering/tests/cli -q` | 0 | 42 passed |
| 7 | `python3 -m pytest engineering/tests/integration/adapters -q -rs` | 0 | 43 passed, 2 skipped (BLOCKED Docker probes) |
| 8 | `python3 -m pytest engineering/tests -q -rsxX` | 0 | **445 passed, 2 skipped, 3 xfailed** in 15.41s |
| 9 | `./engineering/tests/run_all.sh` | 0 | 7 suites; **445 passed, 0 failed, 2 skipped, 3 xfailed, 0 errors**; offline |
| 10 | `python3 engineering/tests/fixtures/golden/derive_golden.py` | 0 | `RESULT: PASS — fixture agrees with independent re-derivation` |
| 11 | `./scripts/labctl topology validate topology/reference-diamond.yaml` | 0 | PASS (0 errors), sha256 `f639873f...` |
| 12 | `python3 -m pytest topology-tests -q` | 0 | 43 passed in 0.29s |
| 13 | `./scripts/labctl topology generate --target gnpy\|mininet-optical\|onos --out-dir /tmp/opencode/le007-regen/<target>` | 0 each | 5/5 regenerated artifacts byte-identical to protected baseline hashes |
| 14 | `sha256sum -c engineering/evidence/implementation/baseline-hashes.txt` | 1 | **19/20 OK**; only `scripts/labctl` FAILED (intentional additive LE-005 +47 lines, hash `0af55345...`) |
| 15 | `./observability/tests.sh` | 0 | PHASE9 TESTS: PASS (incl. 48 stdlib unit tests) |
| 16 | `./experiments/tests.sh` | 0 | TESTS: PASS (incl. 48 stdlib unit tests) |
| 17 | `python3 -m pytest orchestrator/tests -q` | 1 | **44 passed, 8 errors** (BLOCKED: live adapter at `127.0.0.1:8090` unreachable) |
| 18 | `python3 -m pytest qot/tests -q` | 4 | **BLOCKED** at conftest: `ModuleNotFoundError: No module named 'gnpy'` |
| 19 | `python3 -m pytest engineering/tests -q -rsxX` with forbidden imports blocked | 0 | **445 passed, 2 skipped, 3 xfailed**; blocker self-test `import gnpy` → `ImportError: BLOCKED_IMPORT` |

## 3. Verification coverage against the required checklist

- **All five T2.3 worked examples + both exam variants:** `golden` suite 67 passed + `derive_golden.py` PASS; our independent property/scenario suites re-derive P1/P2/P4/P5 and exam 10 Gbps/PON arithmetic from first principles (rel 1e-9). Documented ambiguities preserved (60 vs 50 km; 135.9 dB 0.9 dB shortfall flagged; FEC ambiguous dual 0.2/4.2; assumed 2 connectors + 0/2/4 sensitivity; A0-11 two G.655@1550 profiles; PMD no threshold → `not_evaluated`).
- **Separate attenuation, chromatic-dispersion and PMD constraints:** verified with threshold sweep (PMD `not_evaluated` without threshold; `L_pmd = (allowable/0.1)^2` with one) and limiting-impairment transitions.
- **Unit correctness, round trips, dimensional/error boundaries, float tolerance:** catalog/unit/golden + LE-007 guards (NaN/inf/bool/negative length/unknown unit, `rel=1e-9`).
- **Wavelength resolution / rejected out-of-range & interpolated cases:** exact 1300/1550, linear interpolation 1400 nm (D=9.8), absent attenuation (A0-2), out-of-coverage `WavelengthRangeError: wavelength_out_of_coverage:`, undeclared interpolation `interpolation_undeclared:`.
- **Property/sensitivity invariants:** all 11 plan §9.4 invariants verified over deterministic sweeps; no silent policy switches.
- **Continuous course reel-rate vs discrete reel-count:** P4 0.05 dB/km continuous → 63.5556 km; P2 24 discrete splices → 2.4 dB vs 2.5 dB continuous swap; attenuation reach `not_evaluated` under discrete policy.
- **Splitter cascades, multiple fibers, connector/splice inventories, branching graph edge cases:** 2 splitters in series (36 dB), different-output-loss branches (21 dB), SMF+DCF signed cancellation, mixed-glass uniformity rules, parallel-path v1 single-path rejection.
- **EDFA vs 3R semantics, gain saturation/limits, unreachable designs:** 122.5 dB required > 30 dB gain range → violations/infeasible; 3R declares `['chromatic_dispersion']` only and is never a gain node; zero repeaters → indeterminate; unamplified 700 km infeasible.
- **Unsupported GNPy/Mininet-Optical mappings:** 26/26 `unsupported`/`neither` (`CapabilityDenied` on every `require_mapping`), 43 adapter tests + 3 independent negative/matrix tests PASS; actual simulator execution **BLOCKED** (zero Docker images).
- **Existing SDON regression + protected hashes:** topology-tests 43 PASS, validate PASS, 5/5 regeneration hashes identical, 19/19 non-labctl protected hashes OK.

## 4. Blocked tests and exact reasons (NOT represented as passing)

1. `engineering/tests/integration/adapters/test_adapter_docker_probe.py:79` — SKIPPED: `image sdon-lab/gnpy:local not present on this host — gnpy runtime probe blocked (environment reason; the capability evidence is MANIFEST-driven and does not require the image)`.
2. `engineering/tests/integration/adapters/test_adapter_docker_probe.py:106` — SKIPPED: `image sdon-lab/optical-emulator:local not present on this host — emulator probe blocked (environment reason)`.
3. `qot/tests` — BLOCKED (pytest exit 4): `qot/worker.py:54: from gnpy.core import elements` → `ModuleNotFoundError: No module named 'gnpy'`.
4. `orchestrator/tests/test_integration.py` (8 tests) — BLOCKED: `integration precondition FAILED: adapter not reachable at http://127.0.0.1:8090/api/v1 ([Errno 111] Connection refused)`. 44 unit tests in that suite PASS.
5. `adapters/onos/phase5_suite.sh`, `orchestrator/tests/phase7_suite.sh` — BLOCKED (pre-existing, baseline Addendum A0-1 item 2): require live compose stack/adapter/QoT worker; zero Docker images available.

## 5. Findings by severity (full details in `LE-007-findings.md`)

| Severity | ID | Summary |
|---|---|---|
| **HIGH (source-material, flagged by design, not an engine defect)** | F-A5-1 | 135.9 dB course claim UNRECONCILABLE; proposed 135.0 dB short by 0.9 dB, flagged and never marked sufficient (carried forward; A0 ruling pending) |
| **MEDIUM** | F-LE007-01 | `budget.py:258-283` reports 0.0 dB instead of semantic null for `fiber_loss_db` / `physical_loss_db` / `total_allocated_db` when attenuation is unresolved; strict XFAIL retained |
| **MEDIUM** | F-LE007-02 | `scenario.py:246-269` accepts zero spectral width / bit rate; `models/chromatic_dispersion.py:143-153` then raises `UnitError("negative_length: ...")` for non-length inputs; 2 strict XFAILs retained |
| **LOW** | F-A5-7 | Prose-only `available_power_budget_db` label misnomer in `exam-b-10g-g655-1550.yaml` description (engine fields correct) |
| **LOW (documented v1 limit)** | F-LE007-03 | 3R reset semantics are assumption-level only; no per-segment reset arithmetic |
| **LOW (documented v1 limit)** | F-LE007-04 | Repeater required gain = segment fiber loss only; `band_ok` / `output_power_ok` null; `gain_budget_estimate` evidence class |
| **INFO** | obs-1 | Pre-existing multi-tree pytest helper/conftest collision avoided by unique LE-007 helper names |

## 6. Assumptions / unresolved issues

1. Reproducibility timestamp fields are exactly `provenance.timestamp_utc` in every result and `generated_utc` in the `all` CLI envelope (CONTRACTS §5.9); all other fields must be byte-identical.
2. "Stale/missing catalog version" is enforced via per-document `fiber_profile_schema_version`, `component_profile_schema_version`, `scenario_schema_version` and `engine_version` in the result manifest; there is no separate catalog-level version field in the frozen contract. Missing/stale versions and missing catalogue root all fail with typed errors + rule-class prefixes.
3. v1 graph semantics allow chains and splitter branches with exactly ONE simple source→destination path and no cycles (CONTRACTS §4.3); two parallel alternative paths are therefore rejected with `RouteError: route_disconnected:`, and alternative-path comparison is performed as two single-path scenarios.
4. Strict XFAILs preserve the correct expected assertions for F-LE007-01/02 without weakening them; they are reported as XFAIL, never as PASS, and become XPASS→FAIL if the implementation is later fixed (signalling removal of the marker).
5. Course conventions 440 and 2.35 remain course-specific conventions, not universal physical constants (plan §12.3); all results are analytical textbook estimates unless a separately reviewed simulator mapping exists (none does).

## 7. Evidence paths

```
engineering/evidence/implementation/schema-validation.txt
engineering/evidence/implementation/golden-test-report.txt
engineering/evidence/implementation/property-test-report.txt
engineering/evidence/implementation/regression-test-report.txt
engineering/evidence/implementation/simulator-integration-report.md
engineering/evidence/implementation/LE-007-findings.md
engineering/evidence/implementation/LE-007-system-test-campaign.md
engineering/tests/run_all.sh
engineering/tests/properties/{property_helpers.py,test_monotonic_invariants.py,test_reproducibility.py}
engineering/tests/scenarios/{graph_helpers.py,test_graph_topologies.py,test_graph_negatives.py}
```
