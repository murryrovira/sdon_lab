# FORMULAS.md — Formula reference: ids, versions, conventions and validity limits

Every formula the delivered engine computes, with its frozen `formula_id`,
`model_version`, the convention constants it embeds, and the **validity limits**
of those constants. Source of truth for each convention:
`AI_AGENT_PLAN_OPTICAL_LINK_ENGINEERING.md` §5 and `engineering/CONTRACTS.md`
§5 (frozen at G1); the same constants are declared in code in each module's
`CONVENTIONS` dict and embedded in every result's provenance envelope.

**Global caution (plan §12.3):** the course conventions below — especially the
**440 coefficient** and the **2.35 Gaussian factor** — embed the course's stated
unit/system conventions. They are documented, tested and **never presented as
universal physical constants**. Course/exam numeric inputs are course-provided
values, not normative limits (plan §12.2).

All model versions are `1.0.0`; `ENGINE_VERSION = "1.0.0"` (bump only via A0).

---

## 1. Power budget — `course-power-budget-v1` (budget.py)

```
fiber_loss_db      = Σ(edge.length_km × resolved attenuation_db_per_km)
fiber_aging_db     = Σ(edge.length_km × reserves.fiber_aging_db_per_km)
connector_loss_db  = Σ(connectors.count × loss_db_each)
splice_loss_db     = per policy (§3 below)
splitter_loss_db   = Σ(selected output insertion losses)   # explicit loss ONLY
other_passive_db   = Σ(other_passive losses)
physical_loss_db   = fiber + connector + splice + splitter + other_passive
                     (NOT aging, NOT reserves)
available_power_budget_db = transmitter_power_dbm − receiver_sensitivity_dbm   # A0-10
received_power_dbm = transmitter_power_dbm − (physical_loss_db + fiber_aging_db)  # A0-9
raw_margin_db      = received_power_dbm − receiver_sensitivity_dbm
total_allocated_db = physical_loss_db + fiber_aging_db + equipment_aging_db
                     + isi_penalty_db + safety_margin_db
residual_margin_db = raw_margin_db − equipment_aging_db − isi_penalty_db
                     − safety_margin_db ± fec_effective_db
```

- `available_power_budget_db` (the plan's "raw power budget") is DISTINCT from
  `raw_margin_db` (which is AFTER physical loss); both always reported, null
  when a power input is null. Never conflate (A0-10).
- `received_power_dbm` uses the explicit named dBm − dB operation (CONTRACTS §3
  rule 1); no function adds a dBm and a dB.
- Null semantics: an edge with known length but **unresolved attenuation**
  yields semantic `None` for every quantity that depends on it (F-LE007-01
  remediation), never 0.0 dB.
- Golden anchors (A5-derived, `tests/fixtures/golden/`): T2.3 P2 fiber loss
  17.5 + aging 2.5 = 20.0 dB; total allocated 28.8 dB; residual margin 6.2 dB;
  Exam B PON available 30 dB, raw margin 4.2 dB.

### FEC treatment (frozen)

| `fec.treatment` | `fec_effective_db` | result |
|---|---|---|
| `coding_gain` | `+value_db` | improves effective margin |
| `penalty` | `−value_db` | reduces margin |
| `ambiguous` | — | BOTH interpretations computed (`fec_interpretations`), top-level `fec_effective_db`/`residual_margin_db` null, status `indeterminate`, warning `fec_treatment_ambiguous` — the engine never picks one (plan §5.2, §12.4) |
| `null` | no FEC term applied | source provides no FEC value |

A non-ambiguous value without a source definition warns `fec_source_unspecified`.
Exam B PON (2 dB, direction undefined by the source) is the landed ambiguous
case: residual margin 0.2 dB (penalty) vs 4.2 dB (gain), both reported.

## 2. Passive-loss accumulation — `course-passive-loss-accumulation-v1` (models/attenuation.py)

Loss arithmetic only; no fiber-identity branches. Splitter rule: explicit
`insertion_loss_db_per_output` is used **AS-IS**; the ideal `10·log10(N)` split
loss is NEVER added on top (plan §4.4). Ideal fallback per selected output only
when the profile lacks an explicit loss, then with warning
`splitter_ideal_loss_used`.

## 3. Splice policies (CONTRACTS §5.3; plan §5.3)

| policy | formula | validity note |
|---|---|---|
| `explicit_count` | `count × loss_db_each` | scenario supplies the integer count |
| `course_reel_rate` | `alpha_db_per_km = loss_db_each / reel_length_km`, added to the per-km coefficient | course continuous-average method (Exam B P2: 0.1/5 = 0.02 dB/km) |
| `discrete_reel_count` | `reels = ceil(L_km / reel_length_km)`; `splices = max(0, reels − 1)`; loss = `splices × loss_db_each` | T2.3 P2 golden: 50/2 − 1 = 24 splices → 2.4 dB; makes reach piecewise (attenuation reach `not_evaluated` under this policy, A0-6) |

The selected policy is echoed in the result; switching policies changes results
and is never silent (A0 ruling R-LE004-3: P2 = `discrete_reel_count`,
P4 = `course_reel_rate`; the engine honours the per-scenario pinned policy).

## 4. Chromatic dispersion — `course-dispersion-reach-v1`, `course-gaussian-broadening-v1`, `course-signed-dispersion-accumulation-v1` (models/chromatic_dispersion.py)

```
D_total_ps_nm        = Σ(edge.D_ps_nm_km × edge.length_km)      # SIGNED accumulation
sigma_chromatic_ps   = |D_total_ps_nm| × spectral_width_nm / 2.35
Lmax_dispersion_km   = 440 / (bit_rate_gbps × spectral_width_nm × |D_ps_nm_km|)
max_bit_rate_gbps    = 440 / (length_km × spectral_width_nm × |D_ps_nm_km|)   # A0-3 inverse
```

**Convention constants and their validity limits:**

- **440** — embeds the course's stated unit convention from the 155 Mbps-era
  slides (plan §5.4, §12.3). It is **course-specific**, not a universal
  constant; using it outside the course's unit system is invalid. The
  single-edge form uses the span's own D and Δλ; multi-edge results require
  uniform D across all edges, else null + reason.
- **2.35** — the course's Gaussian FWHM→σ factor (plan §5.4, §12.3). Same
  caution: a course convention, not universal physics.
- **Signed accumulation BEFORE abs** — per-segment abs summation is FORBIDDEN;
  SMF(+17) with DCF(−80) must be able to cancel (plan §5.4). This is what makes
  §7 compensation work.
- `spectral_width_nm: null` → broadening `not_evaluated` (no invented width);
  no `dispersion_budget` → impairment value reported, feasibility
  `not_evaluated`.
- Zero-valued `spectral_width_nm` / `bit_rate_gbps` on a validated scenario are
  rejected at the scenario/calculation boundary with `non_physical_value:`
  reasons and `not_evaluated` (F-LE007-02 remediation) — the pure-core helpers
  keep their frozen `negative_length:` prefixes asserted by
  `test_golden_semantics.py` (A0-recorded contract tension,
  `LE-007-remediation-evidence.md` §4).

Golden anchors: T2.3 P1a@1550 ≈ 47 km reach; P1b → 0.977 Gbps at
50 km/3 nm/|D|=3 (0.815 Gbps at the statement's 60 km — recorded as the
discrepancy variant, preserved not corrected).

## 5. PMD — `course-pmd-sqrt-law-v1`, `course-pmd-rss-combination-v1` (models/pmd.py)

```
pmd_delay_ps = pmd_coefficient_ps_sqrt_km × sqrt(length_km)        # single coefficient
uniform route (all edges share one coefficient):  D × sqrt(L_total)
rss_independent (DECLARED in scenario):           sqrt(Σ(D_i² × L_i))
mixed WITHOUT declaration:  status not_evaluated + reason
```

**Rules and limits:**

- First-order estimate only (plan §5.5); no polarization-mode dispersion
  dynamics.
- **Arithmetic sum of coefficients is FORBIDDEN** (plan §5.5).
- `rss_independent` is a DECLARED approximation for independent spans only —
  used only when the scenario declares `pmd.combination_rule: rss_independent`.
- A declared `uniform` rule with mixed coefficients is rejected (never silently
  combined).
- **Feasibility is never pass/fail without an explicit `allowable_delay_ps`
  threshold** (CONTRACTS §5.5, plan §12.4): absent threshold → feasibility
  `not_evaluated`, overall `indeterminate`. The exams give PMD coefficients but
  no acceptance threshold, so every delivered PMD feasibility result is
  `not_evaluated` by design.
- PMD reach with a declared threshold: uniform `L = (threshold/coeff)²`;
  mixed RSS with known lengths likewise (A0-6 three-state constraint status).

## 6. Reach — `course-atten-reach-v1` (reach.py)

Constraints computed **independently**: `attenuation`, `chromatic_dispersion`,
`pmd` (only when threshold + valid model supplied); future models via registry.

```
available_db = (transmitter_power_dbm − receiver_sensitivity_dbm)
               − equipment_aging_db − isi_penalty_db − safety_margin_db
               (fec_effective_db applied exactly as §1)
fixed_db     = connector + splitter + other_passive losses
               (+ explicit_count splice loss — length-independent terms)
per_km_db    = fiber attenuation + fiber_aging_db_per_km
               (+ loss_db_each/reel_length_km when splices.policy = course_reel_rate)
L_atten_km   = (available_db − fixed_db) / per_km_db
```

Rules (A0-6): power inputs null → `not_evaluated` (never invented);
`per_km_db ≤ 0` or `available_db − fixed_db ≤ 0` → `infeasible` with reason;
`discrete_reel_count` → attenuation reach `not_evaluated` (piecewise reach —
reason stated); uniform attenuation across edges required.

`max_unregenerated_reach_km = min(evaluated constraint values)`;
`limiting_impairment` = the argmin; unevaluated constraints listed with the
missing input; zero evaluated constraints → `indeterminate`. The overall status
is NEVER collapsed to `feasible` while any constraint is `not_evaluated`.
3R/amplifier segments truncate unregenerated reach (repeaters.py owns
placement; reach.py computes per-segment reach).

Golden anchor: T2.3 P4 → available 30 dB, fixed 1.4 dB, per_km 0.45 →
63.5556 km (plan's ≈63.5); dispersion constraint 352 km; limiting =
attenuation; PMD `not_evaluated` (no threshold) keeps overall `indeterminate`.

## 7. Compensation — `course-smf-dcf-zero-residual-v1` (compensation.py)

Modes (scenario `compensation.mode`):

| mode | solve |
|---|---|
| `solve_dcf_length` | `L_dcf = −D_smf × L_smf / D_dcf` (given SMF length → zero residual) |
| `solve_smf_length` | `L_smf = permitted_ps × 2.35 / (|D_smf| × Δλ)` (given pulse budget → max SMF) |
| `residual_target` | `L_dcf = (R − D_smf × L_smf) / D_dcf` (given target residual R) |
| `solve_smf_then_dcf_zero_residual` | T2.3 P5's exact mode (A0-8): max SMF from the pulse budget, then zero-residual DCF for it |

- Signed accumulation BEFORE abs (shared with §4); results carry
  `bit_period_ps`, `permitted_broadening_ps`, `residual_dispersion_ps_nm`,
  `residual_broadening_ps`, feasibility.
- Solver strictness: missing solver inputs raise
  `CalculationError(missing_required_input)`; zero-residual modes require
  `D_smf > 0` and `D_dcf < 0` else `invalid_solver_input` — same-sign spans
  cannot cancel.
- **Role convention (v1 limitation):** first route edge = SMF span, second =
  DCF span; exactly two edges required (no per-edge role field exists in the
  scenario data model).
- **Algebraic vs rounded design stays distinct:** the engine reports the
  algebraic value (T2.3 P5: L_smf ≈ 17.3 km) and the course slide's rounded
  design suggestion (20 km) separately, labelled — the rounded value is never
  presented as computed (plan §8 Phase 4, CONTRACTS §5.7).

## 8. Repeater planning — `course-gain-budget-v1` (repeaters.py)

- **Optical amplifier plan:** per-segment loss, required gain = segment loss,
  selected EDFA profile, gain-range/band/output checks (null-safe: missing
  profile data → check `not_evaluated`, never pass, never invented), margin.
  Output is labelled `evidence_class: "gain_budget_estimate"` — **NEVER a
  validated QoT result** (plan §5.8, §12.5).
- **v1 gain model (declared limitation, F-LE007-04):** `required_gain_db` =
  segment **fiber loss only**; per-segment connector attribution unsupported
  (connectors are route-wide in the scenario model); `band_ok` and
  `output_power_ok` are always `None` (no band-boundary or per-segment
  input-power model).
- **Aggregate dual reporting (A0-7):** scenario may declare
  `proposed_gain_db` (the slide's amplifier set) and `course_required_gain_db`
  (the course's own computed requirement, with provenance). The plan reports
  BOTH `engine_required_gain_db` (engine-computed) and the declared course
  requirement; the shortfall check evaluates Σ(proposed) against BOTH and flags
  any divergence (`requirement_divergence_db`). T2.3 P4 golden: proposed
  Σ = 135.0 dB vs course-declared 135.9 dB → `shortfall_db: 0.9`, status
  `infeasible` — the engine never marks the proposed combination sufficient and
  never silently replaces the course arithmetic (plan §12.4).
- **The 135.9 dB claim is a FLAGGED course claim, not an engine result**
  (ruling R-LE004-1/R-LE004-2, `LE-007-findings.md` F-A5-1): the slide value is
  UNRECONCILABLE from the stated inputs under the declared policy; it is
  recorded with A0's ratification, the 0.9 dB flag is claim-scoped (it does not
  assert physical insufficiency under all splice conventions), and the value is
  never emitted as a derived engine result.
- **3R semantics:** resets ONLY `resets_impairments` declared by its profile
  (v1: `[chromatic_dispersion]`) and re-transmits at declared power; explicitly
  NOT vendor-calibrated or bit-accurate (plan §6.4). Declared limitation
  (F-LE007-03): v1 records the reset declaration in `assumptions` but applies
  no per-segment dispersion/PMD reset arithmetic — consumers must not read this
  as a calibrated per-segment 3R simulation. An EDFA does NOT reset dispersion
  (plan §5.8); a 3R is never a gain node.

## 9. Units used by the formulas

Canonical set only (CONTRACTS §3 / `engineering/SCHEMA.md` §4): dBm absolute
power, dB ratios, dB/km attenuation, km length, nm wavelength, SIGNED
ps/(nm·km) dispersion, ps/√km PMD coefficient, bit/s rate, ps time, nm spectral
width. Full float precision internally; rounding ONLY in `report.py`
presentation (dB 2 dp, km 1 dp, ps 2 dp, dBm 2 dp, Gbps 3 dp — label printed at
the top of every Markdown report).
