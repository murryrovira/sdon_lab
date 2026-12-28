# LE-007 — Severity-ordered independent verification findings

- **UTC:** 2026-12-28T16:06:40Z · **Verifier:** A5 (independent verification, not implementation author)
- **Repository / HEAD:** `/workspaces/sdon_lab` · `09e0eddc292f0887de9292da94e14a83a1279f89`
- **Runtime:** Python 3.12.16 (`/tmp/opencode/le-venv`), pytest 9.2.0, PyYAML 6.0.5
- **Acceptance rule applied:** critical/high open defect in **formulas, units, data provenance or simulator mapping** blocks G7. Neither new finding below is such a defect; the two MEDIUM findings are null-semantics / error-prefix boundary defects tracked with strict xfails and exact reproduction commands.

| ID | Severity | Classification | Status | Finding / file:line |
|---|---|---|---|---|
| F-A5-1 | **HIGH (source material; flagged, not an engine defect)** | course arithmetic / provenance | Open (A0 ruling pending, carried forward from LE-004 `DERIVATION.md` §9) | T2.3 P4 / Exam V P2 slide states 135.9 dB half-route gain requirement; proposed 2×30 + 3×25 = 135.0 dB is **0.9 dB short**. `derive_golden.py` verdict: `UNRECONCILABLE under plausible conventions`. Engine preserves the declared claim and flags shortfall 0.9 dB (`engineering/scenarios/course/t23-p4-g655-700km.yaml`, `engineering/optical_engineering/repeaters.py:303-351`); proposed set is NEVER marked sufficient. Required by plan §8 Phase 4 / §12.4 — not an acceptance blocker because the engine handles it fail-closed. |
| F-LE007-01 | **MEDIUM** | null semantics / result units | Open, strict XFAIL | `engineering/optical_engineering/budget.py:258-283`: when an edge has a known `length_km` but **unresolved attenuation** (A0-2 absent property, e.g. `course-smf-1550` / `course-dcf-1550`), `lengths_known` stays `True` and `fiber_total` remains `0.0`, so `fiber_loss_db`, `physical_loss_db` and `total_allocated_db` are reported as **0.0 dB** even though `status_reasons` says `fiber loss not_evaluated`. Violates CONTRACTS §5.1 null semantics ("null = not produced, never zero") and `budget.py` docstring lines 36-38. |
| F-LE007-02 | **MEDIUM** | unit / error-taxonomy boundary | Open, strict XFAIL (2 cases) | `engineering/optical_engineering/scenario.py:246-269` accepts `spectral_width_nm: 0.0` and `bit_rate_gbps: 0.0` (`minimum=0.0`), but `engineering/optical_engineering/models/chromatic_dispersion.py:143-153` (and `:134-153`) then raises `UnitError("negative_length: spectral_width_nm must be > 0.0")` / `"negative_length: bit_rate_gbps must be > 0.0"`. A validated scenario crashes calculations with a **length-specific rule prefix for a non-length quantity** instead of load-time `non_physical_value:` rejection or graceful `not_evaluated`. |
| F-A5-7 | **LOW** | prose / field-name inconsistency | Open (carried forward) | `engineering/scenarios/exams/exam-b-10g-g655-1550.yaml` `description` prose calls 17.0 dB `available_power_budget_db`; per A0-10 that frozen field name is `PT - sensitivity` = 22.0 dB (17.0 dB = `attenuation_detail.available_db`). Engine computes and reports both separately; zero numerical impact. |
| F-LE007-03 | **LOW (documented v1 limitation)** | 3R reset semantics | Accepted limitation | `engineering/optical_engineering/repeaters.py:198-207`: a `regenerator-3r` records `resets_impairments` in `assumptions` only; v1 applies no per-segment dispersion/PMD reset arithmetic (so unregenerated `calculate_dispersion` / `calculate_pmd` outputs are unchanged by adding a 3R). Plan §6.4 permits an idealized planning abstraction, but consumers must not read this as a calibrated per-segment 3R simulation. Verified by `test_3r_resets_only_profile_declared_impairments`. |
| F-LE007-04 | **LOW (documented v1 limitation)** | amplifier gain model | Accepted limitation | `engineering/optical_engineering/repeaters.py:222-278`: `required_gain_db` = segment **fiber loss only** (no per-segment connector attribution; connectors are route-wide); `band_ok` and `output_power_ok` are always `None` (no band-boundary or per-segment input-power model); `evidence_class` is always `gain_budget_estimate`, never QoT. Documented in LE-003 §6 item 4. |
| obs-1 | **INFO** | harness collision | Mitigated in LE-007 | Pre-existing multi-tree pytest `conftest` module-name collision (LE-004 evidence §5 obs-1); LE-007 avoids a second occurrence by unique helper filenames `engineering/tests/properties/property_helpers.py` and `engineering/tests/scenarios/graph_helpers.py`. Combined `python3 -m pytest engineering/tests -q` collects cleanly (445 passed, 2 skipped, 3 xfailed). |

## Exact reproductions (all from repo root, `export PATH="/tmp/opencode/le-venv/bin:$PATH"`)

### F-LE007-01 — unresolved attenuation reported as 0.0 dB
```
$ python3 -m pytest engineering/tests/scenarios/test_graph_topologies.py -q -k unresolved_attenuation -rxX
13 deselected, 1 xfailed in 0.13s
EXIT=0
XFAIL ...::test_unresolved_attenuation_must_not_report_zero_fiber_loss - F-LE007-01 (MEDIUM)
```
Direct observation from `course/t23-p5-smf-dcf.yaml` with lengths [20.0, 4.25] km:
```
status_reasons = (
  "missing_input: edge 'span-smf' fiber attenuation not resolved at 1550.0 nm — fiber loss not_evaluated",
  "missing_input: edge 'span-dcf' fiber attenuation not resolved at 1550.0 nm — fiber loss not_evaluated",
  ...)
fiber_loss_db = 0.0   physical_loss_db = 0.0   total_allocated_db = 0.0   (expected: None)
```
Recommended owner fix (A2, outside A5 writable scope): set `attenuations_resolved = False` (or `lengths_known = False` / separate flag) when `attenuation_per_km is None`, and return `None` for `fiber_loss_db_`; `physical_loss_db` and `total_allocated_db` then follow `None` automatically.

### F-LE007-02 — zero spectral width / bit rate yields misleading `negative_length:`
```
$ python3 -m pytest engineering/tests/scenarios/test_graph_negatives.py -q -k zero_dispersion -rxX
21 deselected, 2 xfailed in 0.20s
EXIT=0
XFAIL ...::test_zero_dispersion_input_must_not_raise_length_prefixed_error[spectral_width_nm]
XFAIL ...::test_zero_dispersion_input_must_not_raise_length_prefixed_error[bit_rate_gbps]
```
Direct observation: `validate_scenario` succeeds with `spectral_width_nm=0.0`, then
`calculate_dispersion` / `calculate_reach` raise
`UnitError: negative_length: spectral_width_nm must be > 0.0, got 0.0`.
Recommended owner fix (A1/A2): enforce `exclusive_min=True` with `below_prefix="non_physical_value"` for `spectral_width_nm` and `bit_rate_gbps` in `scenario.py:_parse_operating_point`, or pass `below_prefix="non_physical_value"` at the dispersion model call sites.

## Environment / baseline deviations (recorded, not hidden)
- Host `python3` was absent at session start; A0 installed CPython 3.12.16 via `uv` into `/tmp/opencode/le-venv` (pytest 9.2.0, PyYAML 6.0.5). Baseline: Python 3.12.3 / pytest 7.4.4 / PyYAML 6.0.1.
- Docker daemon runs with **ZERO images** (baseline listed 2 `sdon-lab` images); `gnpy` and `mininet_optical` are not importable on host.
- Protected hash check `sha256sum -c engineering/evidence/implementation/baseline-hashes.txt` → 19/20 OK; ONLY `scripts/labctl` differs (intentional additive +47-line LE-005 `linkcalc` group, hash `0af55345...` documented in LE-005 evidence §2). All `models/gnpy/**`, `topology/**` and `qot/**` baseline hashes unchanged.
- 2 adapter Docker probes SKIPPED with exact environment reasons (BLOCKED, not passed); `qot/tests` BLOCKED (`ModuleNotFoundError: No module named 'gnpy'`); `orchestrator/tests` 44 PASS + 8 BLOCKED setup errors (no live adapter at `127.0.0.1:8090`).

## G7 acceptance statement
No **critical** or **high** open defect in formulas, units, data provenance or simulator mapping was found. All mandatory offline suites pass (445 passed, 2 environment-blocked skips, 3 strict xfails documenting two MEDIUM boundary defects); simulator execution remains honestly BLOCKED with zero Docker images and zero supported mappings. `engineering/tests/run_all.sh` works offline with simulator imports forcibly blocked.
