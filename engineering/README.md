# engineering/ — Optical Link-Engineering Subsystem

Standalone, **data-driven analytical link engineering** for the SDON lab: power
budgets, attenuation / chromatic-dispersion / PMD reach, signed SMF+DCF
compensation, and EDFA / 3R repeater planning for course and exam optical-link
designs — plus **capability-reported, optional** bridges into the lab's
simulators (GNPy, Mininet-Optical), which are **never required**.

- **Spec authority:** `AI_AGENT_PLAN_OPTICAL_LINK_ENGINEERING.md` (repo root)
- **Frozen contract:** `engineering/CONTRACTS.md` (units, schemas, results, errors)
- **Boundaries / data flow:** `engineering/ARCHITECTURE.md`
- **Domain decision:** `docs/decisions/ADR-003-optical-engineering-domain.md`
- **Schema reference:** `engineering/SCHEMA.md` (this directory)
- **Profile authoring:** `engineering/PROFILES.md` (this directory)
- **Formula reference:** `engineering/docs/FORMULAS.md`
- **Simulator capability:** `engineering/docs/SIMULATOR-CAPABILITY.md`
- **Testing:** `engineering/docs/TESTING.md`
- **Maintenance:** `engineering/docs/MAINTENANCE.md`
- **Evidence index:** `engineering/evidence/implementation/evidence-index.md`

## 1. Installation-free analytical quick start

The analytical core needs **only** Python stdlib + PyYAML. No Docker, no ONOS,
no GNPy, no Mininet-Optical, no network. On this host the lab interpreter is
the LE venv (host `python3` was absent at session start; see
`engineering/evidence/implementation/architecture-decisions.md` §4):

```bash
export PATH="/tmp/opencode/le-venv/bin:$PATH"   # CPython 3.12.16, pytest 9.2.0, PyYAML 6.0.5
cd /workspaces/sdon_lab
```

`labctl linkcalc` is an **additive** command group in `scripts/labctl` backed by
`engineering/optical_engineering/cli.py`. Every command below was run from the
repo root and verified (exit codes recorded in
`engineering/evidence/implementation/final-test-matrix.md`).

### Validate a scenario (schema / route / profile-reference checks only)

```bash
./scripts/labctl linkcalc validate engineering/scenarios/course/t23-p2-g653-50km.yaml
```

→ `VALIDATE RESULT: PASS (0 errors; validation only — no computation performed)`, exit 0.

### One calculation per subcommand

```bash
# power budget (ambiguous FEC -> BOTH interpretations reported, status indeterminate)
./scripts/labctl linkcalc budget engineering/scenarios/exams/exam-b-pon-6km.yaml

# chromatic dispersion + reach + inverse bit rate
./scripts/labctl linkcalc dispersion engineering/scenarios/course/t23-p1a-1550nm.yaml

# PMD delay + feasibility (never pass without a stated threshold)
./scripts/labctl linkcalc pmd engineering/scenarios/exams/exam-b-10g-g655-1550.yaml

# all constraints + limiting impairment
./scripts/labctl linkcalc reach engineering/scenarios/course/t23-p4-g655-700km.yaml

# SMF/DCF compensation solve (algebraic vs rounded design kept distinct)
./scripts/labctl linkcalc compensate engineering/scenarios/course/t23-p5-smf-dcf.yaml

# gain-budget repeater plan (declared course claims flagged, never marked sufficient)
./scripts/labctl linkcalc repeaters engineering/scenarios/course/t23-p4-g655-700km.yaml

# every calculation above in one ordered report (one envelope)
./scripts/labctl linkcalc all engineering/scenarios/exams/exam-b-pon-6km.yaml
```

All eight commands exit **0**. Exit-code contract (CONTRACTS §8):
`0` = engineering outcome computed (`feasible` / `infeasible` / `indeterminate`
— the status is in the output; `indeterminate` is an outcome, not an error);
`2` = invalid input (schema/route/unit/profile error, or a structurally invalid
calculation request); `1` = unexpected internal error.

### Machine-readable output and catalogue override

```bash
# canonical JSON (deterministic; only timestamp_utc varies between runs)
./scripts/labctl linkcalc budget engineering/scenarios/exams/exam-b-pon-6km.yaml --format json

# write the report to a file instead of stdout
./scripts/labctl linkcalc all engineering/scenarios/exams/exam-b-pon-6km.yaml --output /tmp/opencode/linkcalc-report.md

# run against an isolated profile catalogue (used by the PROFILES.md worked example)
./scripts/labctl linkcalc validate engineering/examples/worked-profile/scenarios/demo-vendor-x-20km.yaml \
    --catalog engineering/examples/worked-profile/catalog
```

Default catalogue root is `engineering/profiles/` (resolved from the module
location, never from the CWD). Markdown is the default display format; it is
**rounded for display only** (dB 2 dp, km 1 dp, ps 2 dp, dBm 2 dp, Gbps 3 dp —
label printed at the top of every report); full precision lives in the engine
dataclasses and the JSON output.

### What the exit codes look like on bad input (verified)

```bash
./scripts/labctl linkcalc validate engineering/scenarios/nope.yaml
# ERROR: missing_file: scenario file ... does not exist          -> exit 2

./scripts/labctl linkcalc validate engineering/scenarios/exams/exam-b-pon-6km.yaml --catalog /tmp
# ERROR: unknown_fiber_profile: ['course-g652'] are not in the catalogue   -> exit 2
```

## 2. Subsystem boundary (one paragraph)

`engineering/` is a new top-level, offline, analytical domain (ADR-003). YAML
profiles (fiber/component physics data) are validated by hand-rolled schema
validators, loaded deterministically with per-file SHA-256 hashes, and resolved
per wavelength with an explicit resolver (exact point / declared linear
interpolation / `absent` — never extrapolation, never window substitution).
Scenarios (one design per file: route graph, operating point, component counts,
splice policy, reserves, FEC treatment, assumptions) reference profiles by id;
pure calculation modules consume **resolved numeric values only** (no
fiber-identity branches anywhere in formulas) and emit typed results with
status, warnings, assumptions and a full provenance envelope (engine version,
scenario/profile hashes, formula ids, model versions, units). The CLI renders
Markdown/JSON. Simulators are reached **only** through `adapters/` capability
reports that fail closed on material mismatch; analytical results are never
labelled simulator results and vice versa (plan §12.5). Nothing in this
subsystem imports or modifies the protected SDON topology/QoT stack
(`topology/`, `models/gnpy/`, `qot/`, `orchestrator/`, …). Full boundary
diagram: `engineering/ARCHITECTURE.md`.

## 3. Delivered data catalogue

**Fiber profiles** (`engineering/profiles/fibers/`, schema version 1, 7 files):
`course-g652` (1300/1550 points), `course-g652b-1310`, `course-g653-1550`,
`course-g655-1550` and `course-g655-1550-exam-b` (two separate G.655@1550
profiles because two course sources disagree — amendment A0-11; never merged),
`course-smf-1550` and `course-dcf-1550` (dispersion-only T2.3 P5 study;
attenuation resolves `absent`).

**Component profiles** (`engineering/profiles/components/`):
`connector-course`, `splice-course`, `splitter-1x8-course`,
`edfa-course-example`, `regenerator-3r-idealized`.

**Scenarios** (`engineering/scenarios/`, 12 files; one exercise part ×
wavelength window each — amendment A0-1):

| File | Purpose |
|---|---|
| `course/t23-p1a-1300nm.yaml` | T2.3 P1a: G.652 dispersion reach at 1300 nm |
| `course/t23-p1a-1550nm.yaml` | T2.3 P1a: G.652 dispersion reach at 1550 nm |
| `course/t23-p1b-50km.yaml` | T2.3 P1b: max bit rate at 50 km (worked-solution length) |
| `course/t23-p2-g653-50km.yaml` | T2.3 P2: 50 km G.653 STM-4 power budget + dispersion reach |
| `course/t23-p3-g653-2p5g.yaml` | T2.3 P3: same link raised to 2.5 Gbps |
| `course/t23-p4-g655-700km.yaml` | T2.3 P4 / Exam V P2: 700 km G.655 2.5 Gbps backbone |
| `course/t23-p5-smf-dcf.yaml` | T2.3 P5: SMF+DCF dispersion compensation |
| `exams/exam-b-pon-6km.yaml` | Exam B Problem 1: 6 km PON access power budget (30 Nov 2026) |
| `exams/exam-b-10g-g652b-1310.yaml` | Exam B Problem 2 (G.652B arm): 10 Gbps reach comparison |
| `exams/exam-b-10g-g655-1550.yaml` | Exam B Problem 2 (G.655 arm): 10 Gbps reach comparison |
| `exams/exam-v-pon-6km.yaml` | Exam V Problem 1: 6 km PON access power budget (4 Nov 2026) |
| `exams/exam-v-g655-700km.yaml` | Exam V Problem 2: 700 km G.655 2.5 Gbps backbone |

All scenario numbers are **course-provided inputs** (`basis: course_input`,
`source_type: course_material`); no course value is a normative ITU-T limit
(plan §12.2). Known source discrepancies (60 vs 50 km in T2.3 P1; the 135.9 dB
vs 135 dB EDFA claim in T2.3 P4; ambiguous 2 dB FEC in Exam B PON; absent PMD
thresholds) are preserved in scenario `assumptions`/descriptions and flagged in
reports — never silently corrected. Golden derivations:
`engineering/tests/fixtures/golden/DERIVATION.md`.

## 4. Worked example: add a profile without touching code

`engineering/examples/worked-profile/` contains a **synthetic** (invented,
clearly labelled) fiber profile + minimal scenario proving the data-only
extensibility path end to end (validator + resolver + CLI, zero calculation-code
change). Guide: `engineering/PROFILES.md` §4.

## 5. Honest status summary (gate G7/G8)

- **Analytical:** works offline for all 12 delivered scenarios; 448 tests pass
  (`./engineering/tests/run_all.sh`, exit 0, 2026-12-28; see
  `engineering/docs/TESTING.md`).
- **Simulator-backed:** **nothing.** All 26 capability-matrix reports
  (12 scenarios × referenced profiles × 2 adapters) are
  `unsupported` / `neither`; `require_mapping()` raises `CapabilityDenied`.
  **No simulation was executed** in this environment (zero Docker images).
  See `engineering/docs/SIMULATOR-CAPABILITY.md`.
- **Idealized approximations:** EDFA planning is a gain-budget estimate
  (`evidence_class: gain_budget_estimate`, never QoT); 3R regenerators are
  planning abstractions (plan §6.4).
- **Unsupported:** O-band GNPy mapping (no proven path in the pinned set),
  APD/direct-detection receivers, splitters/3R in either simulator, PMD
  `ps/√km` mapping. See `engineering/evidence/implementation/limitations.md`.
