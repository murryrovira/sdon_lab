# Limitations — consolidated register (delivered state, 2026-12-28)

Every limitation below is **declared, not hidden**. Sources: plan §12,
`engineering/ARCHITECTURE.md` §7, `LE-007-findings.md`,
`LE-007-remediation-evidence.md`, `architecture-decisions.md` (A0 rulings),
`simulator-integration-report.md`. This file is the input A0 needs for the
final acceptance record (plan §14 handoff item "A0 has recorded final
acceptance and remaining limitations").

## 1. Course conventions are course conventions (not universal physics)

- The **440 coefficient** in the dispersion-reach equation embeds the course's
  stated unit convention from the 155 Mbps-era slides (plan §5.4, §12.3). It is
  documented in `course-dispersion-reach-v1` `CONVENTIONS`, tested, and must
  never be presented as a universal constant.
- The **2.35 Gaussian FWHM→σ factor** in pulse broadening is the course's
  convention (plan §5.4, §12.3); same caution.
- **Splice-count policies** (`explicit_count` / `course_reel_rate` /
  `discrete_reel_count`) reproduce course arithmetic methods; the engine honours
  the per-scenario pinned policy and never switches silently (ruling R-LE004-3).
- **Course/exam numbers are course-provided inputs** (`basis: course_input`,
  `source_type: course_material`). An ITU-T identifier on a profile never
  upgrades an exam value to a normative limit (plan §12.2, A0-4). Compliance-grade
  profiles would need new standard/datasheet provenance (MAINTENANCE.md §1).

## 2. Repeater planning: gain-budget estimate, not QoT

- EDFA plans are labelled `evidence_class: "gain_budget_estimate"` — **never a
  validated QoT result** (plan §5.8, §12.5).
- v1 required gain = segment **fiber loss only**; per-segment connector
  attribution is unsupported (connectors are route-wide in the scenario model);
  `band_ok` and `output_power_ok` are always `None` (no band-boundary or
  per-segment input-power model) — finding **F-LE007-04** (LOW, accepted
  limitation; LE-003 §6 item 4).
- The T2.3 P4 / Exam V P2 slide claim "350 km gain = 135.9 dB" is
  **UNRECONCILABLE** from the stated inputs under the declared policy
  (finding **F-A5-1**, HIGH source-material; ruling **R-LE004-1** ratifies it as
  a flagged course claim, never an engine-derived result). The proposed
  2×30 + 3×25 = 135 dB set is flagged **0.9 dB short** against that claim; the
  flag is claim-scoped (R-LE004-2: under a discrete-splice reconciliation the
  proposed set could exceed the requirement — it does not assert physical
  insufficiency under all conventions).

## 3. 3R regeneration is idealized

- `regenerator-3r` profiles are planning abstractions (`idealized: true`
  required in v1, plan §6.4) — explicitly NOT vendor-calibrated or bit-accurate.
- v1 records the profile's `resets_impairments` in `assumptions` only; **no
  per-segment dispersion/PMD reset arithmetic is applied** (finding
  **F-LE007-03**, LOW, accepted limitation). Consumers must not read dispersion/
  PMD results on 3R-anchored routes as per-segment 3R simulation. An EDFA does
  NOT reset dispersion (plan §5.8).

## 4. PMD: no acceptance thresholds in the delivered data

- The exams give PMD coefficients but **no acceptance threshold** (plan §12.4),
  so every delivered PMD feasibility result is `not_evaluated` by design —
  never `pass`. PMD reach computes only when a scenario declares
  `pmd.allowable_delay_ps`.
- v1 models first-order PMD only (√L law; uniform or declared-RSS combination);
  no polarization-mode dispersion dynamics. Arithmetic coefficient sums are
  forbidden.

## 5. Route enumeration and scenario model (v1)

- v1 covers **simple enumerated paths + splitter branches**; no routing
  optimization (plan §4.5 defers it). Parallel/alternative paths between the
  same endpoints are rejected by validation (single simple path per enumerated
  route).
- A scenario operates at **one declared wavelength**; attenuation and dispersion
  resolve independently per property (A0-2); a property with no data resolves
  `absent` (e.g. `course-smf-1550` / `course-dcf-1550` attenuation) and power
  budgets requiring it report `indeterminate` with the missing input named.
- `edges[].length_km` may be null (A0-5): length-dependent quantities become
  `not_evaluated`; nothing is invented.
- `required_ber` is informational in v1; never synthesized. No BER/QoT
  computation exists in the analytical engine.
- `basis: range` values may be carried but v1 formulas consume single values
  only (documented, not silently reduced — CONTRACTS §4.1).
- Nonlinear effects are **not modelled**: `effective_area_m2` /
  `nonlinear_parameters` are schema placeholders awaiting a future registered
  model (plan §3.4 row 3).

## 6. Compensation and reach specifics

- Compensation v1 role convention: **first route edge = SMF span, second = DCF
  span**; exactly two edges required (no per-edge role field exists).
- Zero-residual modes require `D_smf > 0` and `D_dcf < 0`
  (`invalid_solver_input` otherwise) — same-sign spans cannot cancel.
- The algebraic solve (e.g. 17.3 km) and the course slide's rounded design
  suggestion (20 km) are kept distinct and labelled; the rounded value is never
  presented as computed.
- Attenuation reach is `not_evaluated` under `discrete_reel_count` (piecewise
  reach; a continuous reach requires `course_reel_rate`) — A0-6.
- Dispersion reach requires uniform D across edges (else null + reason).
- Reach overall status is NEVER collapsed to `feasible` while any constraint is
  `not_evaluated` (CONTRACTS §5.1).

## 7. FEC and ambiguity handling

- Exam B PON's 2 dB FEC has undefined direction in the source: `treatment:
  ambiguous` → the engine computes BOTH interpretations and stays
  `indeterminate` (residual 0.2 dB penalty / 4.2 dB gain); it never picks one
  (plan §5.2, §12.4).
- A non-ambiguous FEC value without a source definition warns
  `fec_source_unspecified`.

## 8. Simulator integration: nothing supported, nothing executed

- **All 26 capability-matrix reports are `unsupported` / `neither`** (12
  scenarios × referenced profiles × 2 adapters); `require_mapping()` raises
  `CapabilityDenied` for every combination. **No simulation was executed**
  (zero Docker images; `gnpy`/`mininet_optical` not importable).
- **O-band ruling:** G.652B@1310 (and any 1300/1310 nm scenario) stays
  analytical-only — "no proven O-band model path in the pinned GNPy 3.0.1 set".
  A future supported verdict requires a reviewed model-set extension (plan §6.2),
  not adapter code.
- No APD/direct-detection receiver model exists in either pinned target;
  splitters and 3R have no simulator representation; PMD `ps/√km` has no
  validated mapping (dropped, never coerced).
- Analytical results are a separate evidence class and never carry simulator
  labels; capability reports never carry analytical result fields (plan §12.5).

## 9. Environment drift and blocked tests (recorded, not hidden)

- Host `python3` binary was absent at session start; A0 installed CPython
  3.12.16 via `uv` into `/tmp/opencode/le-venv` (pytest 9.2.0, PyYAML 6.0.5),
  outside the repository. Baseline was Python 3.12.3 / pytest 7.4.4 / PyYAML
  6.0.1. All suites re-verified green under the new interpreter (LE-007); the
  drift is recorded in `architecture-decisions.md` §4 and
  `regression-test-report.txt`.
- Docker daemon runs with **zero images** (baseline listed two `sdon-lab`
  images). Consequences (all BLOCKED, exact reasons in
  `LE-007-system-test-campaign.md` §4 / `docs/TESTING.md` §4):
  1. 2 adapter Docker-probe tests skip (never counted as passing);
  2. `qot/tests` cannot collect (`ModuleNotFoundError: No module named 'gnpy'`);
  3. `orchestrator/tests` integration: 44 PASS + 8 errors (no live adapter at
     `127.0.0.1:8090`);
  4. stack-dependent suites (`adapters/onos/phase5_suite.sh`,
     `orchestrator/tests/phase7_suite.sh`) cannot start.
- `scripts/labctl` differs from its baseline hash by the **authorized additive**
  LE-005 `linkcalc` case (+47 lines, 0 deletions, sha256 `0af55345…`); every
  other protected hash is unchanged (19/20 OK).

## 10. Open low-severity items (carried, not blocking)

- **F-A5-7** (LOW, open): `exam-b-10g-g655-1550.yaml` description prose calls
  17.0 dB `available_power_budget_db`; per A0-10 that frozen field name is
  PT − sensitivity = 22.0 dB (17.0 dB = `attenuation_detail.available_db`).
  Engine computes and reports both separately; zero numerical impact. Fix
  belongs to A1 (scenario data), reported here not patched.
- **F-A5-1** stays open as a flagged source-material claim pending final A0
  disposition (ruling R-LE004-1 already ratified the handling).
- Golden tolerance policy is frozen (rel 1e-9 pure arithmetic; ≈-marked course
  roundings per case; never widened to make a run green) — any future expected
  value change requires source citation + rationale + A0 approval.

## 11. What is NOT claimed anywhere in this package

- No normative ITU-T limit is claimed for any course value.
- No simulation (GNPy QoT or Mininet-Optical emulation) was executed or is
  claimed to work; no analytical result is simulator-validated.
- No test was skipped, weakened or counted-as-passed to produce the recorded
  results; blocked tests are reported with exact environment reasons.
- `TASK-LE-009` (final independent review by A0/A5) and A0's final acceptance
  record are **pending** — this register feeds them, it does not replace them.
