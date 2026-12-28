# PROFILES.md — Adding fiber / component profiles (and when code IS required)

How to extend the analytical engine with new ITU-T standards, vendor variants
or study values. The governing rule is the plan §3.4 decision tree, restated in
`engineering/ARCHITECTURE.md` §3:

| Change | Work required | Code change? |
|---|---|---|
| New fiber/vendor variant using **existing model fields** | Profile YAML + tests only | **NONE** (data-only) |
| Existing model + **new optional parameter** | Compatible schema extension + docs + tests; older profiles keep validating | schema/loader only, via A0 |
| **New physical phenomenon** or calculation | New model behind `models/interfaces.py`, registered in `models/__init__.py`, golden-tested independently | NEW model module required |
| Simulator cannot represent the profile | Adapter returns an explicit `unsupported` capability report; analytics unaffected | none — never coerce |

The calculation core consumes **resolved numeric values only**. There are no
`if fiber_type == "G652B"` branches anywhere in formulas (A5 enforces by grep:
`tests/unit/test_engine_import_independence.py::test_no_fiber_variant_literals_in_a2_modules`
/ `::test_no_fiber_identity_branches_in_a2_modules`, plus the adapter-source
grep in `tests/integration/adapters/test_adapter_gnpy_capability.py`), so a
profile that provides the properties an existing model needs is instantly
usable by every formula.

---

## 1. File layout

```
engineering/
  profiles/
    fibers/       <profile-id>.yaml     # fiber_profile_schema_version: 1
    components/   <component-id>.yaml   # component_profile_schema_version: 1
  scenarios/      <case>/…              # reference profiles by id
  schemas/        *.schema.json         # frozen v1 contracts (do not edit casually — A0)
```

Catalogue discovery (`catalog.py::load_catalog`) walks `profiles/fibers/` and
`profiles/components/` recursively, decides fiber vs component by the document's
own version key, and rejects **duplicate ids across files** (`duplicate_id:`).
The default catalogue root is resolved from the module location, never from the
CWD; `--catalog <root>` overrides it (used for isolated tests and the worked
example below).

## 2. Adding a fiber profile — data-only procedure

1. **Choose a unique `profile_id`** matching `^[a-z0-9][a-z0-9-]*$`. Convention:
   `<source>-<family>[-<window>][-<variant-tag>]`, e.g. `course-g652b-1310`.
   If two sources give conflicting values for the same family/window, create
   **one profile per source document** (amendment A0-11) — never merge, never
   silently correct.
2. **Create the YAML** in `engineering/profiles/fibers/` with all required
   fields (full field semantics: `engineering/SCHEMA.md` §2):
   `fiber_profile_schema_version: 1`, `profile_id`, `display_name`, `standard`
   (organization/recommendation/variant — variant is explicit, never inferred),
   `fiber_class`, `wavelength_coverage_nm`, `spectral_properties` (with the
   required `interpolation` key), `provenance` (≥1 record), `limitations`.
3. **Declare wavelength coverage and interpolation honestly.**
   - `wavelength_coverage_nm: [min, max]` is inclusive; resolution FAILS
     outside it (`wavelength_out_of_coverage:`) — never extrapolation, never
     window substitution.
   - `spectral_properties.interpolation: linear` ONLY if you actually intend
     bracketed requests to interpolate; `null` means points-only. Undeclared
     interpolation on a bracketed request → `interpolation_undeclared:`.
   - Attenuation points: ascending wavelength, values ≥ 0. Dispersion points:
     ascending, **SIGNED** ps/(nm·km). A property with no data (`[]`/absent)
     resolves `method: "absent"` — power budgets requiring it then report
     `indeterminate` with the missing input named (amendment A0-2). This is a
     legitimate state (e.g. `course-smf-1550` has dispersion but no attenuation).
   - Point-level `basis` is the frozen enum
     `typical | maximum | minimum | range | measured | course_input`. Course/exam
     numbers MUST be `course_input`. The enum has no `synthetic` member: mark
     invented study values via the provenance record (`source_type: synthetic`
     + `extraction_note` saying so), as the repo's own fixtures do.
4. **Provenance rules** (`provenance.py`, CONTRACTS §4.4 / SCHEMA.md §2.2):
   - Every record: unique `id`, `source_type` ∈
     `standard|datasheet|paper|course_material|synthetic|measurement`,
     `title`, `extraction_note`, `access_date`.
   - `standard`/`datasheet`/`paper` records REQUIRE `revision` + `url` — a
     normative claim must be traceable; an ITU-T identifier **never** upgrades a
     course value to a normative limit.
   - `synthetic` records require an `extraction_note` stating the values are
     invented study values (`synthetic_without_note:` otherwise).
   - A point's optional `source: <record-id>` must resolve within the same file;
     it is required when a profile merges values from more than one document.
   - Distinguish value classes explicitly: **normative** (standard + revision +
     url), **typical/vendor** (datasheet + revision + url), **course/exam**
     (`course_material` + `course_input`), **synthetic** (invented, labelled).
5. **Validate with the real loader** (no pytest required):

   ```bash
   export PATH="/tmp/opencode/le-venv/bin:$PATH"
   cd /workspaces/sdon_lab
   python3 - <<'EOF'
   import sys; sys.path.insert(0, 'engineering')
   from pathlib import Path
   from optical_engineering.catalog import validate_profile_file, load_catalog
   from optical_engineering.profile import resolve_fiber_properties

   path = Path('engineering/profiles/fibers/<your-profile>.yaml')
   print('file errors:', validate_profile_file(path))   # [] = valid

   catalog = load_catalog()                             # whole default catalogue
   profile = catalog.fibers['<your-profile>']
   print('sha256:', catalog.fiber_sha256['<your-profile>'])
   r = resolve_fiber_properties(profile, 1550.0)
   print('attenuation:', r.attenuation_db_per_km, r.resolution['attenuation'].method)
   print('dispersion :', r.chromatic_dispersion_ps_nm_km, r.resolution['dispersion'].method)
   EOF
   ```

   `validate_profile_file` returns rule-class-prefixed error strings (`[]` =
   valid). The same checks run inside `load_catalog`, so a profile that loads
   there passes the catalogue-wide duplicate-id and cross-file checks.
6. **Hash determinism:** `Catalog.fiber_sha256` is the SHA-256 of the raw YAML
   bytes; a value change changes the hash deterministically (G2 criterion).
   Every result embeds profile hashes in its provenance envelope, so editing a
   profile is visible in every downstream result — never edit a profile that
   landed goldens depend on without re-deriving (evidence discipline:
   `engineering/docs/MAINTENANCE.md`).
7. **Use it in a scenario:** reference the `profile_id` from a route edge
   (`fiber_profile_id:`). Then
   `./scripts/labctl linkcalc validate <scenario.yaml>` and any calculation
   subcommand run it with **zero calculation-code change**.
8. **Add tests** (house requirement for a new profile): at minimum a loading +
   resolution test mirroring `tests/catalog/test_extensibility.py` (the G2
   keystone: a brand-new profile loads and resolves using ONLY existing schema
   fields) and a provenance test if the record shape is unusual. Negative
   fixtures live in `tests/fixtures/profiles/`.

## 3. Adding a component profile

Same procedure, `profiles/components/<component-id>.yaml`,
`component_profile_schema_version: 1`. Required: `component_id`, `kind`
(`connector|splice|splitter|edfa|regenerator-3r|attenuator|filter`),
`provenance`, `limitations`. Kind-specific fields (explicit splitter loss used
AS-IS, ideal split loss never added on top; EDFA gain range/band/noise; 3R
`resets_impairments` + `idealized: true` required in v1): `engineering/SCHEMA.md`
§2.4. Scenarios reference components via `component_profile_id` (connectors,
splitters, repeaters). Explicit scenario values (e.g. `loss_db_each`) win over
the profile; the profile is the default, the scenario is the declaration.

## 4. Worked example (SYNTHETIC values — verified 2026-12-28)

Shipped under `engineering/examples/worked-profile/` (outside the real
catalogue, so it cannot pollute landed data):

```
engineering/examples/worked-profile/
  catalog/fibers/vendor-x-smf-1550.yaml      # synthetic fiber, linear interpolation declared
  scenarios/demo-vendor-x-20km.yaml          # minimal 20 km scenario referencing it
```

The profile (full text in the file): `profile_id: vendor-x-smf-1550`,
`source_type: synthetic` provenance with `extraction_note: "invented study
values for documentation; proves data-only profile addition; not a real fiber"`,
coverage [1530, 1570] nm, attenuation points 0.32 @1540 / 0.34 @1560 dB/km,
dispersion +4.5 @1550 ps/(nm·km), `interpolation: linear`.

### Verify it with the real loader

```bash
export PATH="/tmp/opencode/le-venv/bin:$PATH"
cd /workspaces/sdon_lab
python3 - <<'EOF'
import sys; sys.path.insert(0, 'engineering')
from pathlib import Path
from optical_engineering.catalog import validate_profile_file, load_catalog
from optical_engineering.profile import resolve_fiber_properties

root = Path('engineering/examples/worked-profile/catalog')
print('file errors:', validate_profile_file(root / 'fibers' / 'vendor-x-smf-1550.yaml'))
cat = load_catalog(root)
r = resolve_fiber_properties(cat.fibers['vendor-x-smf-1550'], 1550.0)
print('attenuation @1550:', r.attenuation_db_per_km, '(', r.resolution['attenuation'].method, ')')
print('dispersion  @1550:', r.chromatic_dispersion_ps_nm_km, '(', r.resolution['dispersion'].method, ')')
EOF
```

Verified output (2026-12-28, CPython 3.12.16):

```text
file errors: []
attenuation @1550: 0.33 ( linear_interpolation )   # midpoint of 0.32/0.34 — declared linear
dispersion  @1550: 4.5 ( exact )
```

A request outside coverage fails closed (verified):
`resolve_fiber_properties(profile, 1600.0)` →
`WavelengthRangeError: wavelength_out_of_coverage: profile 'vendor-x-smf-1550'
attenuation_db_per_km (dB/km) does not cover 1600.0 nm; declared coverage
[1530.0, 1570.0] nm`.

### Run a scenario on the new profile — no code change

```bash
./scripts/labctl linkcalc validate \
    engineering/examples/worked-profile/scenarios/demo-vendor-x-20km.yaml \
    --catalog engineering/examples/worked-profile/catalog
./scripts/labctl linkcalc budget \
    engineering/examples/worked-profile/scenarios/demo-vendor-x-20km.yaml \
    --catalog engineering/examples/worked-profile/catalog
```

Verified output (2026-12-28): validate → `VALIDATE RESULT: PASS (0 errors…)`
exit 0; budget → `Status: feasible`, `physical_loss_db 7.60 dB`
(20 km × 0.33 dB/km interpolated = 6.60 + 2 × 0.50 dB connectors),
`received_power_dbm -7.60`, `raw_margin_db 22.40`, `residual_margin_db 21.40`
(exit 0). This is the gate-G8 acceptance path end to end: **new profile →
validated → scenario executed, zero calculation-code modification.**

## 5. When code IS required: a genuinely new physical phenomenon

A new fiber variant is data. A **new physical phenomenon** (nonlinear
impairments, second-order PMD, …) is NOT — it needs a new model implementation
behind the documented interface:

1. Implement a module under `engineering/optical_engineering/models/` exposing
   the `ModelProtocol` of `models/interfaces.py`: pure and deterministic
   `evaluate(inputs: dict) -> dict`; missing inputs reported as semantic `None`
   outputs, never defaulted; NaN/±inf/bool rejected via `units.py` rules BEFORE
   any arithmetic; **no fiber-identity branches** (no profile_id / fiber_class /
   variant checks — formulas consume resolved numbers + declared policies).
2. Declare the frozen metadata constants: `FORMULA_ID` (or `FORMULA_IDS`),
   `MODEL_VERSION`, and a `CONVENTIONS` dict documenting every convention
   constant (plan §12.3: never present course conventions as universal physics).
3. Register the module in `models/__init__.py` (the formula-id → module
   registry) so results embed `formula_id` + `model_version` automatically.
4. Add **independent golden tests** (A5 convention: derived from plan/source
   text, never copied from implementation output; tolerances per CONTRACTS §11)
   plus unit negatives, before any scenario relies on it.
5. Report the interface need to A0 if the frozen contracts (units, result
   envelope, scenario schema) must change — never patch another agent's
   contract file.

## 6. When the simulator cannot represent the profile

Analytical availability implies NOTHING about simulator representability. The
adapters answer per scenario/profile with a frozen `CapabilityReport`
(`adapters/interfaces.py`): any material mismatch (band, fiber properties,
component fidelity) ⇒ `verdict != supported`, and `require_mapping()` raises
`CapabilityDenied` rather than coercing. Today **all 26 delivered reports are
`unsupported`/`neither`** and no simulation has been executed — see
`engineering/docs/SIMULATOR-CAPABILITY.md`. Analytics remain fully available
for every profile regardless; a future `supported` verdict requires a reviewed
model-set extension (plan §6.2), not adapter code.
