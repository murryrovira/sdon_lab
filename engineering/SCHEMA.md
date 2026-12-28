# SCHEMA.md — Schemas, units, resolution rules, validation and result semantics

User-facing reference for the `engineering/` subsystem data contracts. The
**frozen authority** is `engineering/CONTRACTS.md` (G1, 2026-12-21); this file
explains and indexes it against the code that actually implements it
(`engineering/optical_engineering/`). Where the two differ, CONTRACTS.md wins
and the mismatch is reported to A0 — never patched unilaterally.

## 1. The three schema versions

All three engineering schemas are at **version 1** and are independent of
`topology/SCHEMA.md` (topology schema_version 1 is a different contract — the
protected SDON topology domain; ADR-003 §2 explains why they are not merged).

| Schema file | Version key | Accepts | Applies to |
|---|---|---|---|
| `engineering/schemas/fiber-profile.schema.json` | `fiber_profile_schema_version: 1` | const `1` only | `engineering/profiles/fibers/*.yaml` |
| `engineering/schemas/component-profile.schema.json` | `component_profile_schema_version: 1` | const `1` only | `engineering/profiles/components/*.yaml` |
| `engineering/schemas/link-scenario.schema.json` | `scenario_schema_version: 1` | const `1` only | `engineering/scenarios/**/*.yaml` |

Any other version value → `ScenarioSchemaError` / `ProfileSchemaError` with
rule prefix `unsupported_schema_version:` (v1 supports 1 only; there is no
compatibility shim yet). The JSON files are the documented contract; validation
is **hand-rolled** in `profile.py` / `scenario.py` (house style — `jsonschema`
is not installed on the host and must not be required, CONTRACTS §1).
`ENGINE_VERSION = "1.0.0"` (`optical_engineering/__init__.py`, A0-owned; bump
only via A0 — see `engineering/docs/MAINTENANCE.md`).

## 2. Fiber profile fields (`profiles/fibers/*.yaml`)

Required: `fiber_profile_schema_version`, `profile_id`, `display_name`,
`standard`, `fiber_class`, `wavelength_coverage_nm`, `spectral_properties`,
`provenance`, `limitations`. Optional: `pmd_coefficient`, `effective_area_m2`,
`nonlinear_parameters`, `validity_conditions`, `extensions`. Unknown top-level
keys are rejected (`invalid_type:`).

| Field | Semantics |
|---|---|
| `profile_id` | `^[a-z0-9][a-z0-9-]*$`; **unique across the whole catalogue** (duplicates across files → `duplicate_id:` at load). |
| `standard.organization` / `.recommendation` / `.variant` | All nullable strings. `variant` is **explicit data, never inferred** from the family name (plan §3.3). A recommendation id never upgrades a course value to normative status (A0-4). |
| `fiber_class` | enum: `single-mode`, `multimode-step`, `multimode-graded`, `specialty`. |
| `wavelength_coverage_nm` | `[min, max]` inclusive; `min > max` → `impossible_range:`; resolution **fails outside** it (never extrapolates). |
| `spectral_properties.interpolation` | required key; v1 accepts `"linear"` or `null` only. Linear interpolation applies **only** when declared here **and** the request is bracketed by declared points. |
| `spectral_properties.attenuation_db_per_km` | wavelength-indexed points, strictly ascending wavelength, values ≥ 0 (negative → schema error, not UnitError). `[]`/absent ⇒ property **absent** → resolves `method: "absent"` (amendment A0-2). |
| `spectral_properties.chromatic_dispersion_ps_nm_km` | same ordering rules; values **SIGNED** ps/(nm·km). SMF(+)/DCF(−) must be able to cancel. |
| each spectral point | `{wavelength_nm, value, basis, source?}`; `source` must resolve to a `provenance` record id in the same file (required when a profile merges >1 source document, A0-4). |
| `pmd_coefficient` | optional `{value, unit: "ps/sqrt-km", basis, source?}`. |
| `provenance` | ≥1 record; frozen shape §2.4. |
| `limitations` | explicit statements of missing/assumed/unverified values. |

### 2.1 The `basis` enum (frozen)

`typical | maximum | minimum | range | measured | course_input`

- Course/exam numeric inputs **MUST** use `course_input` (plan §4.3, §12.2).
- `range` values may carry `{min, max}`; v1 formulas consume single values only
  (range handling documented, not silently reduced — CONTRACTS §4.1).
- The enum has **no `synthetic` member**: invented study values are marked by
  the provenance record (`source_type: synthetic` + an `extraction_note` saying
  the values are invented), following the repo's own fixtures
  (`tests/fixtures/profiles/valid-fiber.yaml`, `tests/catalog/test_extensibility.py`).
  Never upgrade a synthetic or course value to `typical`/`measured`/standard status.

### 2.2 Provenance records (frozen shape, CONTRACTS §4.4)

```yaml
- id: prov-exam-b            # unique within the file; referenced by point-level `source`
  source_type: course_material   # standard|datasheet|paper|course_material|synthetic|measurement
  title: "..."               # required
  document_id: null          # e.g. ITU-T G.652 (corrected version)
  revision: null             # REQUIRED for standard/datasheet/paper
  page_or_table: null        # e.g. "slide 12" / "Table 3/G.652"
  url: null                  # REQUIRED for standard/datasheet/paper
  extraction_note: "..."     # required; synthetic records must say values are invented
  access_date: "2026-12-21"  # required
  sha256: null               # SHA-256 of the source artifact where applicable
```

Rules enforced by `provenance.py::validate_provenance_records`:
≥1 record; unique ids matching `^[a-z0-9][a-z0-9-]*$`; `source_type` from the
frozen enum (`invalid_source_category:` otherwise); `standard`/`datasheet`/
`paper` require `revision` + `url`; `synthetic` requires an `extraction_note`
stating the values are invented study values (`synthetic_without_note:`).
**An ITU-T identifier never upgrades a course value to normative status** —
`basis: course_input` + `source_type: course_material` is the only legal
representation of exam numbers (plan §12.2).

### 2.3 Conflicting course sources stay separate (A0-11)

When two course documents state different values for the same fiber family at
the same wavelength, the catalogue carries **two profiles, one per source
document**, each with its own provenance — never one merged profile and never a
silent correction. Landed example: `course-g655-1550` (0.35 dB/km, T2.3 P4 /
Exam V P2) vs `course-g655-1550-exam-b` (0.3 dB/km + D + PMD, Exam B P2).

### 2.4 Component profile fields (`profiles/components/*.yaml`)

Required: `component_profile_schema_version`, `component_id`, `kind`,
`provenance`, `limitations`. `kind` enum: `connector | splice | splitter |
edfa | regenerator-3r | attenuator | filter`. Kind-specific optional fields:

| kind | fields |
|---|---|
| `connector` / `splice` / `attenuator` / `filter` | `insertion_loss_db` (per mated connection / per splice) |
| `splitter` | `split_ratio` (1:N), `insertion_loss_db_per_output` — explicit measured/datasheet loss is **used AS-IS**; the ideal `10·log10(N)` split loss is NEVER added on top (plan §4.4); ideal fallback only when the profile lacks an explicit loss, then with warning `splitter_ideal_loss_used` |
| `edfa` | `operating_band` (C/L/...), `gain_range_db`, `target_gain_db`, `noise_figure_db`, `max_output_power_dbm` (optional constraint) |
| `regenerator-3r` | `resets_impairments` (explicit; nothing else is reset), `supported_rates_gbps`, `supported_bands`, `idealized` (**MUST be true in v1**, plan §6.4) |

## 3. Scenario fields (`scenarios/**/*.yaml`)

Required: `scenario_schema_version`, `scenario_id`, `purpose`, `description`,
`provenance`, `operating_point`, `route`, `components`, `reserves`,
`calculation_policy`, `assumptions`. Optional: `fec`, `dispersion_budget`,
`pmd`, `compensation`, `repeaters`.

- **Granularity (A0-1):** one scenario per *exercise part × wavelength window*;
  never a combined file with hidden parameter overrides.
- `operating_point`: `transmitter_power_dbm` and `receiver_sensitivity_dbm` are
  **nullable** (null = source provides no value → power outputs `not_evaluated`,
  never invented); `wavelength_nm` — a scenario operates at ONE declared
  wavelength; `spectral_width_nm` null → broadening `not_evaluated`;
  `bit_rate_gbps` converted to `bit_rate_bps` once at load; `required_ber`
  informational in v1 (never synthesized).
- `route`: `source`/`destination` endpoints must exist in `nodes`; directed
  `edges` with `fiber_profile_id` + `length_km` (nullable per A0-5: null =
  "length not specified by the source" → length-dependent quantities
  `not_evaluated`, length-free outputs still compute); `graph.py` validates
  connectivity (v1: exactly one simple path per enumerated route; branches via
  `components.splitters[].selected_outputs`).
- `components`: `connectors` (`count`, `loss_db_each`, optional
  `component_profile_id` — explicit scenario values win over the profile;
  `assumed: true` forces a warning), `splices` (policy below), `splitters`
  (node + profile + selected outputs), `other_passive`.
- `reserves`: `fiber_aging_db_per_km`, `equipment_aging_db`, `isi_penalty_db`,
  `safety_margin_db` — kept distinct, separately reported; never summed into
  physical loss.
- `fec`: `{value_db, treatment}` with `treatment ∈ coding_gain | penalty |
  ambiguous | null`. `ambiguous` → the engine computes **both** interpretations
  and stays `indeterminate` (warning `fec_treatment_ambiguous`); a non-ambiguous
  value without a source definition warns `fec_source_unspecified`.
- `calculation_policy`: `course_compatible | discrete_component` (enum enforced).
- `dispersion_budget`, `pmd.allowable_delay_ps`: absent → feasibility
  `not_evaluated`, never invented.
- `repeaters[]`: `{kind: edfa|regenerator-3r, node?, component_profile_id,
  proposed_gain_db?, course_required_gain_db?, course_required_gain_provenance?}`
  — dual reporting per A0-7 (see `docs/FORMULAS.md` §8).

### 3.1 Splice policies (frozen, CONTRACTS §5.3)

| policy | formula |
|---|---|
| `explicit_count` | `splice_loss_db = count × loss_db_each` |
| `course_reel_rate` | `alpha = loss_db_each / reel_length_km` added to the per-km coefficient (course continuous average method) |
| `discrete_reel_count` | `reels = ceil(L_km / reel_length_km)`; `splices = max(0, reels − 1)`; loss = `splices × loss_db_each` (piecewise reach) |

The selected policy is echoed in the result; switching policies changes results
and is never silent. The engine never switches policy on its own.

## 4. Units (frozen canonical set, CONTRACTS §3)

Internal canonical units — every unit-bearing field name carries its unit suffix:

| Quantity | Canonical unit | Field suffix examples |
|---|---|---|
| Power (absolute) | dBm | `transmitter_power_dbm`, `received_power_dbm` |
| Power ratio / loss / gain | dB | `physical_loss_db`, `splice_loss_db`, `margin_db` |
| Attenuation | dB/km | `attenuation_db_per_km` |
| Length | km | `length_km`, `smf_length_km` |
| Wavelength | nm | `wavelength_nm` |
| Chromatic dispersion | ps/(nm·km) | `dispersion_ps_nm_km` (**SIGNED**) |
| PMD coefficient | ps/√km | `pmd_coefficient_ps_sqrt_km` |
| Bit rate | bit/s | `bit_rate_bps` (scenarios give `bit_rate_gbps`; loader converts once) |
| Time | ps | `pulse_broadening_ps`, `pmd_delay_ps`, `bit_period_ps` |
| Frequency | Hz | `frequency_hz` |
| Spectral width | nm | `spectral_width_nm` |

Rules (`units.py`, tested): dBm and dB are different quantities — no function
adds a dBm and a dB; `dbm − db = dbm` only via explicit named operations.
Frozen conversion names: `dbm_to_mw`, `mw_to_dbm`, `db_to_linear`,
`linear_to_db`, `wavelength_nm_to_frequency_hz`, `frequency_hz_to_wavelength_nm`
(c = 299792458.0 m/s exactly), `gbps_to_bps`, `mbps_to_bps`, `bps_to_gbps`,
`km_to_m`, `m_to_km`, `hz_to_thz`. Rejected with typed `UnitError`: NaN, ±inf,
`bool` where a number is expected, negative physical lengths, negative absolute
powers in mW, unknown unit strings. Negative fiber attenuation is a **schema**
error, not a UnitError. Internal calculations keep full float precision;
rounding happens ONLY in `report.py` presentation (documented per field).

## 5. Wavelength resolution (CONTRACTS §6; implemented in `profile.py`)

```python
resolve_fiber_properties(profile: FiberProfile, wavelength_nm: float) -> ResolvedFiberProperties
```

Returns `wavelength_nm`, resolved `attenuation_db_per_km`, SIGNED
`chromatic_dispersion_ps_nm_km`, `pmd_coefficient_ps_sqrt_km | None`, and a
per-property `resolution` map of `ResolutionTrace`s
(`method`, `contributing_points`, `source_value`, `basis`).

**Methods actually produced by v1** (verified against `profile.py`):

| method | when |
|---|---|
| `exact` | a declared point sits exactly at the requested wavelength |
| `linear_interpolation` | the request is bracketed by declared points **and** the profile declares `interpolation: linear` |
| `absent` | the property carries no data for this profile (e.g. `course-smf-1550` attenuation) → value `None`, only calculations that REQUIRE it report `indeterminate` with the missing input named (A0-2) |

`interval` / `constant` are reserved trace values in the contract; **v1 never
produces them** (no interval-valued property exists yet).

Hard rules: resolution FAILS outside `wavelength_coverage_nm`
(`WavelengthRangeError: wavelength_out_of_coverage:`); **never extrapolate**;
**never substitute** another fiber/window; bracketed request with undeclared
interpolation → `WavelengthRangeError: interpolation_undeclared:`;
non-monotonic samples → schema error at load; duplicate wavelengths → schema
error. Resolution is pure and deterministic; attenuation and dispersion resolve
**independently** (A0-2). Out-of-coverage applies per property that IS present —
an `absent` property does not trigger it.

## 6. Validation rules and error taxonomy (CONTRACTS §8; `errors.py` A0-owned)

```
OpticalEngineeringError              (base; every message prefixed with a rule class)
├── ProfileError
│   ├── ProfileNotFoundError         ("profile_not_found: ...")
│   ├── ProfileSchemaError           ("bad_units: ...", "impossible_range: ...", "duplicate_point:",
│   │                                "non_monotonic_samples:", "interpolation_undeclared:" via
│   │                                WavelengthRangeError, "missing_field:", "invalid_type:", ...)
│   ├── ProvenanceError              ("missing_source: ...", "invalid_source_category: ...",
│   │                                "synthetic_without_note:", ...)
│   └── WavelengthRangeError         ("wavelength_out_of_coverage: ...")
├── ScenarioError
│   ├── ScenarioSchemaError          ("unsupported_schema_version: ...", "missing_field:", ...)
│   ├── RouteError                   ("dangling_node: ...", "duplicate_edge: ...", "endpoint_mismatch:", ...)
│   └── UnknownProfileReferenceError ("unknown_fiber_profile: ...", "unknown_component_profile: ...")
├── UnitError                        ("nan_value: ...", "infinity_value: ...", "bool_as_number: ...",
│                                     "negative_length: ...", ...)
└── CalculationError                 ("missing_required_input: ...", "invalid_solver_input: ...", ...)
```

Rule-class prefixes follow the `topology/converters/canonical.py` house style so
negative tests assert the class that fired. Scenario validation additionally
enforces: unique ids; every edge endpoint exists; route connects
source→destination; every referenced profile id exists in the catalogue;
`length_km > 0` OR null; splice-policy fields consistent; `fec.treatment:
ambiguous` forces dual-interpretation results; `assumed: true` connectors force
a warning; `calculation_policy` enum enforced.

**CLI exit-code mapping** (A3): schema/route/unit/profile errors AND
`CalculationError` (structurally invalid calculation REQUEST) → **exit 2**;
`indeterminate` engineering outcomes → **exit 0** with status in the output
(computation error ≠ engineering infeasibility); unexpected internal errors →
**exit 1**.

## 7. Result semantics and statuses (CONTRACTS §5)

### 7.1 Statuses

- Overall result status: `feasible | infeasible | indeterminate`.
- Per-model/constraint status: `evaluated | not_evaluated | infeasible`
  (`infeasible` added by A0-6 for degenerate reach constraints — per-km ≤ 0 or
  available − fixed ≤ 0; the draft's `assumption` value is NOT used by any v1
  model).
- `feasible` is **NEVER** returned when a required impairment was not evaluated
  — missing inputs yield `indeterminate` + the missing-input list.
- Nulls are semantic (house rule, `qot/contract.py`): null = "not produced /
  not applicable", never "unknown measurement" and never 0.

### 7.2 Power budget identities (A0-9 / A0-10)

```
physical_loss_db           = fiber + connector + splice + splitter + other_passive
                             (NOT aging, NOT reserves)
available_power_budget_db  = transmitter_power_dbm − receiver_sensitivity_dbm   # the plan's "raw power budget"
received_power_dbm         = transmitter_power_dbm − (physical_loss_db + fiber_aging_db)
raw_margin_db              = received_power_dbm − receiver_sensitivity_dbm      # AFTER physical loss
total_allocated_db         = physical_loss_db + fiber_aging_db + equipment_aging_db
                             + isi_penalty_db + safety_margin_db
residual_margin_db         = raw_margin_db − equipment_aging_db − isi_penalty_db
                             − safety_margin_db ± fec_effective_db
```

`available_power_budget_db` (Exam B PON golden: 30 dB) is DISTINCT from
`raw_margin_db` (PON golden: 4.2 dB); both are always reported (null when a
power input is null) and must not be conflated in reports or goldens.

### 7.3 Result envelope (every result, CONTRACTS §5.9)

Every result object carries a `provenance` block built by `provenance.py`:
`engine_version`, `scenario_id`, `scenario_sha256`, `profile_ids` +
`profile_sha256` map, `component_profile_ids` + hashes, `models`
(`formula_id` + `model_version` list), `resolved_inputs` (spectral values +
interpolation metadata), `assumptions`, `warnings`, `timestamp_utc` (the ONLY
non-reproducible field; excluded from byte-identity reproducibility tests),
`units` (canonical unit map for the result's numeric fields).

Canonical serialisation (house rule):
`json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)`.
Reproducibility: same inputs + models ⇒ byte-identical canonical JSON excluding
`timestamp_utc` (plan §9.8; tested in `tests/properties/test_reproducibility.py`).
