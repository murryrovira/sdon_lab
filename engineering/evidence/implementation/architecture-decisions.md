# Architecture decisions and A0 rulings ledger

- **Owner:** A0 (lead architect/integrator)
- **Created:** 2026-12-21; **re-verified / updated:** 2026-12-28T15:55:00Z
- **Spec authority:** `AI_AGENT_PLAN_OPTICAL_LINK_ENGINEERING.md`
- **Binding contract:** `engineering/CONTRACTS.md` (frozen at G1)
- **Baseline:** `engineering/evidence/implementation/baseline.md`, `baseline-hashes.txt`

## 1. Binding ADRs and frozen artifacts

| Artifact | Status | Decision |
|---|---|---|
| `docs/decisions/ADR-003-optical-engineering-domain.md` | Accepted (G1, 2026-12-21) | Independent top-level `engineering/` analytical domain; additive `labctl linkcalc`; three concepts separated (fiber profile / engineering scenario / simulator mapping); stdlib + PyYAML only, hand-rolled validators (no `jsonschema` on host); fail-closed adapters; course values stay course values. Ownership table §4 binding. |
| `engineering/CONTRACTS.md` | FROZEN (G1) | Versioning (ENGINE_VERSION 1.0.0, schema version 1); canonical units; data model; result statuses and formulas; wavelength resolution; public API; error taxonomy; capability-report shape; invariants; test conventions. |
| `engineering/ARCHITECTURE.md` | Frozen (G1) | Subsystem boundaries, data flow, extensibility decision tree, protected lab boundaries, declared limitations. |
| `engineering/optical_engineering/__init__.py`, `errors.py` | Frozen (A0-owned) | `ENGINE_VERSION`; exception taxonomy with rule-class prefixes. |
| `topology/SCHEMA.md` v1, `topology/reference-diamond.yaml`, `models/gnpy/**`, `qot/**` | PROTECTED (unchanged) | Existing SDON topology-v1 and pinned GNPy 3.0.1 baseline are never loosened to admit course/exam fibers, O-band, APD or PON values. |

## 2. A0 contract amendments (2026-12-21, incorporated in CONTRACTS.md)

| ID | Scope | Ruling |
|---|---|---|
| A0-1 | Scenario granularity | One scenario per exercise part × wavelength variant; no hidden parameter overrides inside a combined file. |
| A0-2 | Wavelength resolution | Per-property resolution (attenuation and dispersion independently); absent property ⇒ `ResolutionTrace(method="absent", value=None)`, in-coverage unresolvable is not an error, out-of-coverage ⇒ `wavelength_out_of_coverage`, bracket with undeclared interpolation ⇒ `interpolation_undeclared`. |
| A0-3 | Inverse dispersion relation | `DispersionResult.max_bit_rate_gbps = 440 / (L_km × Δλ_nm × |D|)` for T2.3 P1b. |
| A0-4 | Provenance citation | Profile `standard.recommendation`/`variant` fields point to their provenance record; recommendation id alone never upgrades a course value to a normative limit. |
| A0-5 | Nullable semantics | `edges[].length_km` may be `null` when only a fixed loss is known; missing values propagate as semantic `null`, never zero; `feasible` never returned while a required impairment is unevaluated. |
| A0-6 | Attenuation reach | Explicit per-km formula using `available_db − fixed_db` and three-state constraint status `evaluated | not_evaluated | infeasible` with reason for `per_km ≤ 0` or `available − fixed ≤ 0`. |
| A0-7 | Repeater dual reporting | Engine requirement and course-declared claim reported separately; check proposed amplifier sum against the declared claim; never silently adopt slide arithmetic or mark a shortfall sufficient. |
| A0-8 | Compensation mode | `solve_smf_then_dcf_zero_residual` for T2.3 P5 signed cancellation; algebraic value and slide-rounded design suggestion kept distinct. |
| A0-9 | Fiber aging placement | Course bundled fiber loss (e.g. 20.0 dB) asserted as split `fiber_loss_db` + `fiber_aging_db`; reserves/aging never inside `physical_loss_db`. |
| A0-10 | Available budget fields | `available_power_budget_db = PT − sensitivity`; `raw_receiver_margin_db = received − sensitivity`; both distinct and both reported. |
| A0-11 | Conflicting course sources | Conflicting G.655@1550 inputs kept as separate profiles (`course-g655-1550` 0.35 dB/km no PMD; `course-g655-1550-exam-b` 0.3 dB/km + D=5 + PMD=0.1); never merged or substituted. |

## 3. A0 rulings on independent-verification findings (TASK-LE-004 wave 1)

| Ruling | Finding | Decision |
|---|---|---|
| R-LE004-1 | F-A5-1 (HIGH): T2.3 P4 "350 km gain = 135.9 dB" is UNRECONCILABLE from the stated inputs under the declared policy. | **RATIFIED.** 135.9 dB is recorded as a flagged course claim with A5's candidate convention explanations; never emitted as a derived engine result. The 0.9 dB shortfall of the proposed 135 dB amplifier combination is asserted ONLY against that stated claim (plan §12.4 requires this flag). Engine computes required gain from declared policy and reports both. |
| R-LE004-2 | F-A5-2: claim-scoped shortfall convention dependence. | **CONFIRMED.** Reports must state the convention dependency (under a discrete-splice reconciliation the proposed 135 dB could exceed the requirement); the flag does not assert physical insufficiency under all conventions. |
| R-LE004-3 | F-A5-3: continuous course reel-rate vs discrete reel-count splice policy. | **CONFIRMED.** Engine honours the per-scenario pinned policy (P2 = `discrete_reel_count`, P4 = `course_reel_rate`) and never switches silently (CONTRACTS §5.3, plan §5.3). |
| INFO | F-A5-4/5/6 | Recorded; available-budget vs margin distinction already frozen by A0-10. |

## 4. A0 rulings on integration deviations (2026-12-28)

| Topic | Ruling |
|---|---|
| `scripts/labctl` hash drift | Authorized additive `linkcalc` case (LE-005: 47 insertions, 0 deletions; sha256 `0af55345…`). Existing subcommands byte-behaviour unchanged; baseline hash register retained unedited with this explicit exception. |
| `CalculationError` → CLI exit 2 | Ratified as implemented by A3: a structurally invalid calculation request is invalid input for that scenario, not an engineering verdict; unexpected internal errors still exit 1; feasible/infeasible/indeterminate outcomes exit 0 with status in output. |
| LE-003 three-state `ReachConstraint.status` | Ratified per amendment A0-6; `FecInterpretation.residual_margin_db` widened to `float \| None` per A0-5; field names unchanged. |
| Environment drift (2026-12-28) | Host Python 3.12 binary absent at session start; A0 installed CPython 3.12.16 via `uv` into `/tmp/opencode/le-venv` (pytest 9.2.0, PyYAML 6.0.5) outside the repository. Docker images absent (`docker images` empty); `gnpy` / `mininet_optical` not importable. All LE-000..LE-006 suites re-verified green under the new interpreter; simulator/QoT runs remain BLOCKED with exact environment reason. |

## 5. Protected-file boundary (no-touch register)

See `baseline.md` §2 and `baseline-hashes.txt`: 20 protected files (`topology/**`, `models/gnpy/**`, `qot/**`, plus `scripts/labctl` before the authorized additive LE-005 change). 19/19 unchanged by SHA-256; `scripts/labctl` differs only by the additive `linkcalc` dispatch. No agent may remove pinned SSMF/EDFA checks or alter `topology/reference-diamond.yaml` without a separately reviewed ADR.
