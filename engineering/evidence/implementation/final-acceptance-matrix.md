# Final Acceptance Matrix — Optical Link-Engineering Subsystem (gate G9 / plan §14)

- **Owner:** A0 (lead architect/integrator)
- **Date (UTC):** 2026-12-28T16:45:00Z
- **Independent review:** A5 `LE-009-review.md` — verdict **ACCEPT** (no open CRITICAL/HIGH defect)
- **Repo state:** HEAD `09e0edd` (branch `task-le-optical-link-engineering`), working tree contains the LE-007 remediation diffs + task/evidence updates. **Uncommitted by design** (plan §7.2 forbids agent commits; see open item F-1 below).
- **Environment:** CPython 3.12.16 (`/tmp/opencode/le-venv`, pytest 9.2.0, PyYAML 6.0.5); zero Docker images; `gnpy`/`mininet_optical` not importable. Baseline drift recorded in `architecture-decisions.md` §4.

## 1. Plan §14 checklist → verified state

### Architecture and extensibility

| Requirement | State | Evidence |
|---|---|---|
| New `engineering/` subsystem independent of SDON topology schema | **PASS** | ADR-003; `ARCHITECTURE.md`; 20 analytical modules import with all simulator modules blocked (LE-009 check 5) |
| Existing topology schema v1 + reference diamond retain behavior | **PASS** | 19/20 baseline hashes OK; `labctl topology validate` PASS; `topology-tests` 43 passed (LE-009 check 8) |
| Fiber properties data-driven and wavelength-aware | **PASS** | 7 fiber profiles; resolver exact/linear/absent only, never extrapolates (LE-009 wavelength probe) |
| New fiber using existing fields = data-only addition | **PASS** | `PROFILES.md` worked synthetic example validated end-to-end with real loader (A6 log; `examples/worked-profile/`) |
| New physics via documented model interface | **PASS** | `models/interfaces.py` + registry; `PROFILES.md` §5 procedure |
| Profile/component provenance validated and hashed | **PASS** | `provenance.py`; catalog sha256 per file; negative provenance fixtures (LE-002) |
| Unsupported wavelengths/profiles rejected, not approximated | **PASS** | `wavelength_out_of_coverage` errors; 26/26 capability reports `unsupported` with `CapabilityDenied` |

### Analytical functionality

| Requirement | State | Evidence |
|---|---|---|
| Power budgets with fiber/connector/splice/splitter/reserve breakdowns | **PASS** | `budget.py`; golden PON 25.8 dB physical / −25.8 dBm received (LE-004) |
| FEC treatment explicit; ambiguous exam input surfaced | **PASS** | dual interpretations (+2/−2 dB → 4.2/0.2 residual), `fec_treatment_ambiguous`, `indeterminate` (LE-009 check 6) |
| Course dispersion equation with documented units | **PASS** | 440 coefficient + 2.35 factor documented in `FORMULAS.md`, not hidden constants |
| Signed dispersion accumulation + DCF compensation | **PASS** | T2.3 P5: L_smf 17.279 km algebraic vs 20 km slide suggestion, distinct (LE-004) |
| PMD estimated; never pass without threshold | **PASS** | all 12 scenarios `not_evaluated` without `allowable_delay_ps` (LE-009 check 6) |
| Attenuation/dispersion/PMD reach constraints independent | **PASS** | `reach.py` min over EVALUATED constraints; per-constraint status/reasons |
| EDFA and 3R placement separate planning decisions | **PASS** | `repeaters.py` `evidence_class: gain_budget_estimate`; 3R resets only declared impairments |

### Validation

| Requirement | State | Evidence |
|---|---|---|
| All T2.3 Problems 1–5 golden scenarios | **PASS** | 7 scenario files; 67 golden tests; `derive_golden.py` exit 0 |
| Both uploaded exam variants machine-readable | **PASS (transcribed)** | 5 exam scenario files; each `extraction_note` states transcribed from plan §8 Phase 4 — exam PDFs are NOT in the workspace (A6 caveat C2) |
| Known source discrepancies preserved and flagged | **PASS** | 60-vs-50 km P1b; 135.9 dB flagged claim + 0.9 dB shortfall vs stated claim (R-LE004-1/2); ambiguous FEC dual |
| Negative, property, sensitivity, boundary, graph tests pass | **PASS** | 448 total: catalog 41, unit 130, golden 67, properties 88, scenarios 37, cli 42, adapters 43 |
| Current SDON regression tests pass | **PASS** | topology 43; observability/experiments suites PASS; regeneration determinism verified (LE-007) |
| Simulator tests only for declared-supported combos | **PASS (vacuous)** | no combo is supported; all denials tested (26/26 `CapabilityDenied`) |
| Reproducible results + provenance | **PASS** | byte-identical canonical JSON except timestamp (LE-009 check 10); provenance envelope on every result |

### Handoff

| Requirement | State | Evidence |
|---|---|---|
| `labctl linkcalc` documented, works without Docker | **PASS** | additive-only +47/−0 diff; all 8 verbs verified with exit codes (A6 log) |
| Fiber-profile authoring guide | **PASS** | `PROFILES.md` |
| Formula/model limitations + simulator capability matrix published | **PASS** | `docs/FORMULAS.md`, `docs/SIMULATOR-CAPABILITY.md`, `simulator-capability-matrix.json` |
| Evidence files and checksums present | **PASS** | `evidence-index.md`, `SHA256SUMS` (156 files, `sha256sum -c` OK); LE-009 artifacts indexed in `LE-009-review.md` |
| A5 independent review completed | **PASS** | `LE-009-review.md`, verdict ACCEPT |
| A0 final acceptance recorded | **PASS** | this file |

## 2. What works, what does not (honest statement)

**Analytically delivered and verified (448 offline tests):** power budgets, attenuation/dispersion/PMD reach, signed SMF+DCF compensation, repeater gain-budget planning, connector/splice/splitter inventories, course splice policies, FEC dual-interpretation, wavelength-aware profile resolution with provenance hashing, JSON/Markdown reports via `labctl linkcalc`.

**NOT simulator-backed:** zero of the 12 delivered scenarios has a supported GNPy or Mininet-Optical mapping (26/26 capability reports `unsupported`/`neither`). No simulator execution was performed or claimed. G.652B@1310 nm stays analytical-only per the frozen O-band ruling.

**Idealized approximations (labelled as such):** EDFA planning is a gain-budget estimate, not QoT validation; 3R regenerators reset only profile-declared impairments at planning level (no per-segment arithmetic in v1); course conventions (440, 2.35, reel-rate) are course-specific, not universal physics.

**BLOCKED (environment, never passed):** 2 Docker adapter probes (images absent); `qot/tests` (no `gnpy` module); `orchestrator` integration tests (no live adapter); `adapters/onos/phase5_suite.sh`, `orchestrator/tests/phase7_suite.sh` (live stack required).

## 3. Open items

| ID | Severity | Item | Disposition |
|---|---|---|---|
| F-1 | MEDIUM (process) | LE-007 remediation diffs (`budget.py`, `models/chromatic_dispersion.py`, `reach.py`) and all evidence/task updates are **uncommitted** in the working tree. | Agents are forbidden to commit (plan §7.2). **The human integrator must commit before merge**, or the two CLOSED defects regress. Acceptance is pinned to HEAD `09e0edd` + the three remediation hashes recorded in `LE-007-remediation-evidence.md` §1. |
| F-A5-1 | HIGH (source material, flagged by design) | T2.3 P4 "350 km gain = 135.9 dB" UNRECONCILABLE; proposed 135 dB short 0.9 dB vs the stated claim. | Not an engine defect. Ruling R-LE004-1/2 ratified: flagged claim, never derived, never marked sufficient. |
| F-A5-7 | LOW | `exam-b-10g-g655-1550.yaml` description prose field-name misnomer; engine correct. | Carried; prose-only, zero computational impact. |
| F-LE007-03/04 | LOW | v1 repeater limitations (fiber-loss-only gain; band/output checks null). | Documented in `limitations.md`; future model work behind `models/interfaces.py`. |
| obs-1/obs-2 | INFO | Multi-tree pytest conftest collision (mitigated); qot/orchestrator environment blocks. | Recorded. |

## 4. A0 acceptance

**ACCEPTED** for the analytical engineering subsystem at the verified working-tree state above, conditional on F-1 being resolved by the human integrator at merge time. All gates G0–G9 passed; no critical/high open defect in formulas, units, data provenance or simulator mapping.
