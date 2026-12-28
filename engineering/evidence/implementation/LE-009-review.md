# LE-009 — Final Independent Review (Gate G9)

**Task:** TASK-LE-009 · **Gate:** G9 (final adversarial acceptance review)
**Reviewer:** A5 — independent verification agent. I did NOT author the calculator,
catalogue, CLI, simulator adapters, golden fixtures, or documentation under review.
I certify nothing about my own work; every expected value below was derived
independently (hand arithmetic from plan §5/§8 + CONTRACTS §5) BEFORE comparing
against implementation output, and every check reports exact commands + outcomes.
**Date:** 2026-12-28 (UTC)
**Environment:** CPython 3.12.16 (`/tmp/opencode/le-venv`), pytest 9.2.0,
PyYAML 6.0.5. `export PATH="/tmp/opencode/le-venv/bin:$PATH"` required in every shell.
**Repo state:** HEAD `09e0edd` (branch `task-le-optical-link-engineering`),
"Pending changes exported from your codespace". Uncommitted working-tree changes:
A2 remediation diffs (`budget.py`, `models/chromatic_dispersion.py`, `reach.py`)
and `.tasks/TASK-LE-002..009`. Zero Docker images; `gnpy`/`mininet_optical`
not importable (verified, Check 5).

**Scope note (ownership):** I created only NEW files under
`engineering/tests/verification/` (my adversarial probes) and this review.
No existing file, implementation code, test, doc, `.tasks/`, or `CONTRACTS.md`
was modified by me.

---

## Verdict summary

| # | Check | Verdict |
|---|-------|---------|
| 1 | Hand re-derivation of golden values (≥6, plan §5/§8) | **PASS** (69/69) |
| 2 | No engine-copied expectations; DERIVATION.md coverage | **PASS** |
| 3 | Protected reference artifact hashes | **PASS** (19/20 + documented labctl drift) |
| 4 | No fiber-family branches in formulas | **PASS** |
| 5 | No simulator import at analytical import time | **PASS** (hard-blocked) |
| 6 | Ambiguity handling (FEC/PMD/splice/135.9/60-vs-50) | **PASS** |
| 7 | F-LE007-01/02 remediation review | **PASS** |
| 8 | Existing SDON regression + evidence hashes | **PASS** (448/0/2; 154 OK) |
| 9 | Documentation honesty spot-check | **PASS** (8 claims) |
| 10 | Determinism of `linkcalc all --format json` | **PASS** (byte-identical) |
| + | Unsupported GNPy/Mininet-Optical mappings | **PASS** (26/26 denied) |
| + | Wavelength resolution rules (adversarial probe) | **PASS** |

**No CRITICAL or HIGH defect found. No open defect in formulas, units,
provenance, or simulator conversion. Gate G9: ACCEPT** (one MEDIUM process
risk recorded, F-1; it does not block acceptance of the working-tree state
verified here, but must be committed before merge — see Findings).

---

## Check 1 — Hand re-derivation of golden values (PASS)

**Method:** `engineering/tests/verification/independent_rederivation.py` (A5,
new file) recomputes 69 golden values from the plan §5/§8 formula conventions
ALONE — course dispersion constant `440` (plan §12.3, a course convention,
NOT universal) and Gaussian factor `2.35` (plan §5.4) — reading only the landed
scenario YAML INPUTS, comparing to `expected-values.json` at the fixture's OWN
tolerance (rel 1e-9; no override anywhere in the script — verified 0
`tol=1e-8` overrides remain). It does NOT import `optical_engineering`.

**Command:**
```
export PATH="/tmp/opencode/le-venv/bin:$PATH" && \
python3 engineering/tests/verification/independent_rederivation.py
```
**Outcome:** exit 0; input-parity guard passed (landed YAMLs match
hand-derivation inputs); **69/69 values MATCH**.

Sample of the hand arithmetic (all units explicit; conventions per CONTRACTS §5):

| Value | Derivation (units) | Hand result | Fixture |
|---|---|---|---|
| P1a reach @1300 | 440/(0.155·3·3) km | 315.4121863799283 | = |
| P1a reach @1550 | 440/(0.155·3·20) km | 47.311827956989255 | = |
| P1b B_max 50 km | 440/(50·3·3) Gbps | 0.9777777777777777 | = |
| P1b B_max 60 km | 440/(60·3·3) Gbps | 0.8148148148148148 | = |
| P2 splices | 50/2 − 1 = 24; loss 24·0.1 = 2.4 dB | 24 / 2.4 | = |
| P2 fiber | (0.35+0.05)·50 = 20.0 dB (bundled; split 17.5+2.5) | 20.0 | = |
| P2 connectors | 2·0.7 = 1.4 dB | 1.4 | = |
| P2 total | 20.0+2.4+1.4+(3+1+1) = 28.8 dB | 28.8 | = |
| P2 margin | (35−sens) − 28.8 = 6.2 dB | 6.2 | = |
| P2 disp reach | 440/(0.622·2·3) km | 117.89924973204715 | = |
| P2 policy contrast | (0.1/2)·50 = 2.5 dB (continuous) | 2.5 | = |
| P3 Δλ_max @50 km | 440/(50·2.5·3) nm | 1.1733333333333333 | = |
| P3 reach @1 nm | 440/(2.5·1·3) km | 58.66666666666667 | = |
| P4 usable | 35−(2·0.7)−(3+1+1) = 28.6 dB | 28.6 | = |
| P4 reach | 28.6/0.45 km | 63.555… | = |
| P4 candidates | 151.1 / 116.2 dB (both MISMATCH the 135.9 claim) | = | = |
| P4 shortfall | 135.9 − 135.0 = 0.9 dB | 0.9 | = |
| P5 T_b | 1000 ps/10 Gbps = 100 ps | 100 | = |
| P5 L_smf | 25·2.35/(17·0.2) km | 17.27941176470588 | = |
| P5 L_dcf | −17·17.2794…/(−80) km | 3.671875 | = |
| P5 residual | 17·17.2794… + (−80)·3.671875 = 0.0 ps·nm/km | 0 | = |
| P5 uncompensated | 17·20·0.2/2.35 = 28.936 ps > 25 ps | 28.936 | = |
| PON physical | 25.8 dB → −25.8 dBm; raw margin 4.2; FEC +2/−2 → 4.2/0.2 | = | = |
| Exam-B G.652B | coeff 0.47; reach 33.191489…; disp 220; PMD 0.2·√33.19… = 1.152241 ps | = | = |
| Exam-B G.655 | coeff 0.37; reach 42.162162…; disp 88; PMD 0.1·√42.16… = 0.649324 ps | = | = |
| Exam-B sweeps | @0 conn 36.170212…; @4 conn 30.212765… | = | = |

Only last-digit float noise observed (e.g. 42.16216216216217 vs
42.16216216216216, rel ~2e-15), well inside the fixture's own rel=1e-9 —
tolerance policy working as designed (see F-4).

## Check 2 — No engine-copied expectations (PASS)

1. `engineering/tests/golden/golden_support.py:3-8` states the independence
   rule: every asserted value comes from `expected-values.json` (wave-1) or
   DERIVATION.md wave-2 appendices; "Nothing is read from implementation
   output, `result_to_dict` or calculator return values. Tolerances are taken
   FROM THE FIXTURE, per value, and are never widened here." Verified: the
   helper loads fixture tolerances verbatim; a scan of all golden tests shows
   only `rel=1e-9` (fixture default) plus `abs=1e-9`/`abs=1e-12` for exact
   zeros — no widened tolerance anywhere.
2. `engineering/tests/fixtures/golden/derive_golden.py` is stdlib-only
   (json/math/sys/pathlib; no `optical_engineering` import — verified by grep)
   and recomputes every fixture value from plan §5/CONTRACTS §5 conventions.
   Command: `python3 engineering/tests/fixtures/golden/derive_golden.py` →
   exit 0, `RESULT: PASS` (re-run as part of Check 8 evidence chain).
3. DERIVATION.md coverage: all **71** `expected` value leaves of
   `expected-values.json` have explicit prose derivations (formula + units +
   plan citation) in `DERIVATION.md` §1–§7 + wave-2 §11–§13. Verified by
   programmatic key scan + manual inspection of sections (e.g. P2 splice
   count `50/2 − 1 = 24` at DERIVATION.md:81; P3 `Δλ_max = 440/375 =
   1.1733…` at :108; P5 `L_smf = 58.75/3.4 = 17.2794…` at :188; P4 135.9 dB
   reconciliation table at :132-157).
4. Golden pytest suite (67 tests) passes inside run_all (Check 8).

## Check 3 — Protected reference artifact hashes (PASS)

**Command:**
```
sha256sum -c engineering/evidence/implementation/baseline-hashes.txt
```
**Outcome:** **19/20 OK**; only `scripts/labctl` FAILED — the documented,
ratified drift:
- Drift is **additive-only** (+47/−0 lines, diff `416e0a4`→HEAD), i.e. the
  TASK-LE-005 `linkcalc` command group; no existing behavior changed.
- Pre-LE-005 hash `ebd5954d…` matches the register entry; current hash
  `0af55345e4a3d72a47ec89e27db865fb909b0a87d7c2ca3764f216005f5e6364` matches
  the LE-005 documented value (baseline.md §2 exception record).
- All truly protected artifacts OK: `topology/reference-diamond.yaml`,
  `models/gnpy/MANIFEST.json`, `models/gnpy/eqpt_config.json`,
  `qot/worker.py`, `qot/contract.py`.

The register was NOT edited by me; the exception is recorded in the evidence,
not in the register.

## Check 4 — No fiber-family branches (PASS)

**Command:**
```
grep -rn -E '(profile_id|fiber_class|fiber_profile_id)\s*==|==\s*"(course-|g65)' \
  engineering/optical_engineering/ --include='*.py'
```
**Outcome:** only hit inside `adapters/mininet_optical.py:565` (adapter, outside
CONTRACTS §10.3 scope). Per-file scan of `budget.py`, `reach.py`,
`compensation.py`, `repeaters.py`, `models/*.py`: no `profile_id ==` /
`fiber_class ==` identity branches; the only `*_profile_id` uses are catalog
LOOKUPS (`budget.py:216`, `reach.py:358`, `repeaters.py:165,189`) and
`FORMULA_ID` strings (`course-power-budget-v1`, `course-atten-reach-v1` —
convention names, not fiber-family branches). `models/interfaces.py:15`
documents the no-identity-branch rule. `unit/test_engine_import_independence.py`
self-greps for `g652/g653/g655/g.65*` literals + identity regexes and passes
inside run_all. The property test
`test_identical_physical_properties_with_different_profile_id_give_identical_outputs`
(`properties/test_monotonic_invariants.py:436`) proves outputs depend only on
resolved physical properties, not profile identity.

## Check 5 — No simulator import at analytical import time (PASS)

**Command:**
```
PYTHONPATH=engineering python3 engineering/tests/verification/import_independence_blocked.py
```
(A5 new file: fresh interpreter; a `sys.meta_path` hook HARD-BLOCKS
`gnpy`/`mininet`/`mnoptical`/`docker`/`onos` and any submodule with ImportError.)
**Outcome:** exit 0 — "PASS: 20 analytical modules imported with
gnpy/mininet/mnoptical/docker/onos hard-blocked; no blocked module in
sys.modules; `optical_engineering.adapters` NOT imported at package load or by
any analytical module." (Modules: package, units, errors, results, provenance,
profile, catalog, scenario, graph, models{,.interfaces,.attenuation,
.chromatic_dispersion,.pmd}, budget, reach, compensation, repeaters, report, cli.)

## Check 6 — Ambiguity handling (PASS)

**Command:**
```
python3 engineering/tests/verification/check6_ambiguity.py
```
(A5 new file; expected semantics from CONTRACTS §5.2/§5.3/§5.5 + amendments
A0-5/A0-7/A0-11 + plan §8/§12.4 — never from engine output.)
**Outcome:** exit 0, all OK:
- **6a Ambiguous FEC** (exam-b-pon-6km, exam-v-pon-6km): BOTH interpretations
  present — `coding_gain` +2 dB → residual 4.2 dB; `penalty` −2 dB → residual
  0.2 dB; warning `fec_treatment_ambiguous` fires; status `indeterminate`;
  single-valued `fec_effective_db`/`residual_margin_db` stay null. ✓
- **6b PMD without threshold:** all 12 landed scenarios with pmd blocks →
  feasibility `not_evaluated`, never `feasible`/pass. Null edge lengths (A0-5)
  → semantic-null route delay; informational delay at the hand-derived
  attenuation reach via pure core: 0.2·√33.191489… = 1.152241 ps (G.652B),
  0.1·√42.162162… = 0.649324 ps (G.655). ✓
- **6c Splice policy per-scenario, never switched silently:** P2 pins
  `discrete_reel_count` (24 splices / 2.4 dB echoed); P4 pins
  `course_reel_rate` (0.05·700 = 35.0 dB echoed); exam-b G.652B pins
  `course_reel_rate` with null lengths → semantic null (never invented 0.0),
  missing length input named in status reasons. ✓
- **6d 135.9 dB claim:** echoed as the DECLARED course claim in both P4 files;
  `engine_required_gain_db` null (unanchored repeaters); `requirement_
  divergence_db` null; proposed sum 135.0; shortfall 0.9 dB flagged vs the
  claim ONLY; status `infeasible`, never "sufficient"; unanchored-repeater
  reason present. ✓ (Ratified by A0 ruling R-LE004-1: course CLAIM, not an
  engine defect.)
- **6e 60-vs-50 km:** `t23-p1b-50km.yaml` preserves BOTH figures (statement's
  60 km flagged in assumptions; worked solution's 50 km kept as edge length);
  in-memory 60 km variant yields B_max = 440/540 = 0.814815 Gbps vs 50 km
  440/450 = 0.977778 Gbps; YAML never edited. ✓

## Check 7 — F-LE007-01/02 remediation review (PASS)

**Diffs reviewed:** `git diff HEAD -- engineering/optical_engineering/budget.py
engineering/optical_engineering/models/chromatic_dispersion.py
engineering/optical_engineering/reach.py` (uncommitted working-tree changes).

- **F-LE007-01** (unresolved attenuation must not report 0.0 dB fiber loss):
  `budget.py:261` adds `fiber_resolved` flag set false on missing length
  (`:268`) or unresolved attenuation (`:275`); `:285-286` gate
  `fiber_loss_db`/`fiber_aging_db` to semantic null. The previously-xfail test
  `scenarios/test_graph_topologies.py::test_unresolved_attenuation_must_not_
  report_zero_fiber_loss` (line 329) has its strict-xfail marker REMOVED and
  assertions UNCHANGED (`fiber_loss_db is None`, `physical_loss_db is None`,
  `total_allocated_db is None`).
- **F-LE007-02** (zero-dispersion boundary): `models/chromatic_dispersion.py`
  raises `non_physical_value:` reasons (`:155`, `:175`, `:231`) at the
  scenario/boundary layer, while the PURE CORE keeps the frozen shared
  lower-bound prefix `negative_length:` (`units.py:66` default
  `below_prefix="negative_length"`); `reach.py:158,190` pass
  `below_prefix="non_physical_value"` at its boundaries. Placement is sound:
  the frozen golden test `golden/test_golden_semantics.py::test_dispersion_
  dimensional_boundaries_raise_typed_errors` (lines 96-118) still asserts the
  pure-core prefixes (`non_physical_value:` for zero D, `negative_length:` for
  zero rate/negative width, `nan_value:`, bool-before-number) and PASSES.
  The previously-xfail `scenarios/test_graph_negatives.py::test_zero_
  dispersion_input_must_not_raise_length_prefixed_error` (both params) has its
  marker removed, assertions unchanged.
- **No assertion weakened anywhere:** `grep -rn 'pytest.mark.xfail'
  engineering/tests` → 0 hits (was 2 before remediation).
- **Command:**
  ```
  python3 -m pytest engineering/tests/scenarios/test_graph_topologies.py::test_unresolved_attenuation_must_not_report_zero_fiber_loss \
    engineering/tests/scenarios/test_graph_negatives.py::test_zero_dispersion_input_must_not_raise_length_prefixed_error \
    engineering/tests/golden/test_golden_semantics.py::test_dispersion_dimensional_boundaries_raise_typed_errors -v
  ```
  **Outcome:** 4 passed (2 params of the negatives test), 0.22 s.
- **Hashes match LE-007-remediation-evidence.md exactly:**
  `f7a92062c7911b02e6cad9bb57f8b399e5e50b39de26fbcc147b6c20e3805f15` (budget.py),
  `837edb64f8c407765ba988e4c50e67db9f44bc749b678f7b9fd38d00f0ea3cf6`
  (chromatic_dispersion.py), `ea59a069ccd13c606695a19f86730633621ffc75cbe1768d8bb60802812690a2`
  (reach.py).

## Check 8 — Existing SDON regression + evidence hashes (PASS)

**Commands + outcomes (all re-run fresh for this review):**
```
./engineering/tests/run_all.sh                     -> exit 0; TOTAL 448 passed, 0 failed, 2 skipped, 0 xfailed, 0 errors
./scripts/labctl topology validate topology/reference-diamond.yaml -> exit 0; VALIDATE RESULT: PASS (0 errors)
python3 -m pytest topology-tests -q                -> 43 passed
./observability/tests.sh                           -> exit 0; PHASE9 TESTS: PASS
./experiments/tests.sh                             -> exit 0; TESTS: PASS
sha256sum -c engineering/evidence/implementation/SHA256SUMS -> 154 OK, 0 FAILED (run from repo root)
```
Suite table (run_all): catalog 41, unit 130, golden 67, properties 88,
scenarios 37, cli 42, integration/adapters 43 (+2 skips). The 2 skips are
Docker image probes (`sdon-lab/gnpy:local`, `sdon-lab/optical-emulator:local`
absent on this host) — environment reason, documented; capability evidence is
MANIFEST-driven and does not require the images
(`docs/SIMULATOR-CAPABILITY.md:21-24`). Note: an earlier bare
`labctl topology validate` (no file arg) exits 2 with a usage error — that is
correct CLI behavior (argument required), not a regression; the documented
invocation includes `topology/reference-diamond.yaml`
(`DERIVATION.md:314`).

## Check 9 — Documentation honesty spot-check (PASS, 8 claims)

1. `README.md:175` "works offline for all 12 delivered scenarios; 448 tests
   pass" → 12 scenario YAMLs (`find engineering/scenarios -name '*.yaml' |
   wc -l` = 12); 448 passed (Check 8). ✓
2. `README.md:179` + `docs/SIMULATOR-CAPABILITY.md:13-14` "26 reports
   (12 scenarios × referenced fiber profiles × 2 adapters)" → my independent
   probe generated exactly 26 reports (GNPy 13 + Mininet-Optical 13); the
   frozen matrix artifact `simulator-capability-matrix.json` rebuilds
   byte-equal (`artifact == rebuilt: True`). ✓
3. `SIMULATOR-CAPABILITY.md:21-24` "Every report: verdict unsupported,
   suitability neither, non-empty reasons (verified: 26/26)" → probe confirms
   26/26 + `require_mapping` raised `CapabilityDenied` on all 26 calls. ✓
4. `README.md:71` "All eight commands exit 0" → validate/budget/dispersion/
   pmd/reach/compensate/repeaters/all all exit 0. ✓
5. `README.md:99-103` exit codes on bad input → missing file exit 2
   (`missing_file:`), `--catalog /tmp` exit 2 (`unknown_fiber_profile:`). ✓
6. `README.md:84` `--output` writes the rounded display report with the
   rounding label printed at top → verified (file written, label present). ✓
7. `README.md:87-88` isolated-catalogue worked example
   (`--catalog engineering/examples/worked-profile/catalog`) → PASS, resolves
   `vendor-x-smf-1550` from the isolated catalogue. ✓ (My first attempt used
   the wrong path and correctly failed — the README path is right.)
8. `README.md:80` "canonical JSON (deterministic; only timestamp_utc varies)"
   + Markdown rounding claim → JSON carries full precision (PON residuals
   4.199999999999999 / 0.1999999999999993; P1b rate 0.9777777777777777);
   Markdown prints the "ROUNDED FOR DISPLAY ONLY" label; two `all --format
   json` runs byte-identical (Check 10). ✓

## Check 10 — Determinism (PASS)

**Command:**
```
./scripts/labctl linkcalc all engineering/scenarios/exams/exam-b-pon-6km.yaml --format json > a.json
./scripts/labctl linkcalc all engineering/scenarios/exams/exam-b-pon-6km.yaml --format json > b.json
cmp a.json b.json
```
**Outcome:** `BYTE_IDENTICAL=yes` (zero diff) — stronger than the CONTRACTS
§10.2 requirement (byte-identical minus `timestamp_utc`; here even the
`generated_utc` field matched between runs).

## Additional probe A — Unsupported simulator mappings (PASS)

**Command:**
```
python3 engineering/tests/verification/check_unsupported_mappings.py
```
(A5 new file: for every landed scenario × referenced fiber profile, both
adapters must produce unsupported/neither reports with non-empty reasons, and
`require_mapping` must fail closed.)
**Outcome:** exit 0 — "PASS: 26 scenario x profile reports across 2 adapters,
all unsupported/neither with reasons; require_mapping raised CapabilityDenied
on all 26 calls; O-band ruling verbatim present." The GNPy O-band denial carries
the verbatim ruling "no proven O-band model path in the pinned GNPy 3.0.1 set"
and makes NO simulation claim. Note: `assess()` correctly REFUSES profiles not
referenced by the scenario (ValueError) — my first probe's union-of-all-profiles
approach was wrong; the engine's reference validation is correct behavior.

## Additional probe B — Wavelength resolution rules (PASS)

**Command:**
```
python3 engineering/tests/verification/check_wavelength_rules.py
```
(A5 new file; hand-derived interpolation arithmetic.)
**Outcome:** exit 0:
- g652 @1300 nm: exact point, 0.4 dB/km verbatim, method `exact`. ✓
- g652 @1400 nm dispersion (two-point series 1300→3.0, 1550→20.0,
  `interpolation: linear` declared): hand-derived
  D(1400) = 3.0 + 17.0·100/250 = **9.8 ps/nm/km**; engine matches; method
  `linear_interpolation`. ✓
- g652 @1400 nm attenuation (SINGLE declared point, no bracket): method
  `absent`, value None — semantic null, no invention, no extrapolation. ✓
- g652 @1200 / @1600 nm (outside [1280, 1580]): `WavelengthRangeError`, never
  extrapolated. ✓
- g652 @1280 nm (coverage edge): inclusive, resolved. ✓
- g653 @1550: exact 0.35 dB/km; g653 @1540 (within coverage, point-only
  profile): method `absent`, value None — recorded, no silent invention. ✓
- Landed-set guard: no landed scenario needs interpolation
  (`golden/test_golden_wavelength_resolution.py:79-92`). ✓

## Property/sensitivity invariants (verified within the 88-test properties suite)

Directional invariants (no exact-value copying possible; derived from the
equations' monotonicity):
- Attenuation ↑ ⇒ attenuation reach non-increasing
  (`test_attenuation_up_monotone_decreases_attenuation_reach:51`,
  strictly-non-increasing sweep `:83`).
- Connector/splice/splitter loss ↑ ⇒ received power/margin never increase
  (`:107`, `:144`, `:165` + strictly-decreasing sweeps `:127`, `:192`).
- Tx power ↑ ⇒ margin never decreases (`:215`); more-sensitive receiver ⇒
  budget never decreases (`:233`).
- Spectral width ↑ ⇒ chromatic reach never improves
  (`test_spectral_width_up_never_improves_chromatic_reach:252`, strictly
  decreasing sweep `:270`).
- |D| ↑ ⇒ reach never improves (`:288`).
- Signed DCF reduces residual accumulated dispersion (`:325`); compensation
  solver matches independent algebra (`:346`).
- 3R resets ONLY profile-declared impairments (`:524`); EDFA never resets
  dispersion (`unit/test_repeaters.py:244`); EDFA gain-range violations listed
  (`:152`); missing NF/max-output data → checks not evaluated (`:163`);
  no-repeaters → indeterminate, never feasible (`:86`).

## Graph / inventory / multi-fiber coverage (within scenarios suite)

Linear point-to-point (`test_graph_topologies.py:67`); two splitters IN SERIES
(cascade, `:97`); splitter branches with different output losses (`:163`);
two alternative paths compared as single-path scenarios (`:248`); mixed-fiber
SMF+DCF signed series (`:305`); mixed-fiber uniformity honesty (`:343`);
multiple wavelength windows on one profile (`:394`); intermediate wavelength
linear interpolation (`:404`); explicit connector + splice inventory (`:423`);
course_reel_rate vs discrete_reel_count policy contrast (`:448`); EDFA gain
limits + 3R boundary route (`:491`); feasible EDFA segment + zero-repeaters
indeterminate (`:556`). Unit round-trips: wavelength↔frequency (c exact,
`test_units.py:43`), Gbps→bps (0.155 → 155e6 anchor, `:60`), km↔m (`:74`),
dB↔linear (`:83`); dimensional boundaries: `units.py:60-100` check_number
(bool before number, NaN, inf, lower-bound prefix parameterization).

---

## Findings (severity order)

### F-1 — MEDIUM (process): F-LE007-01/02 remediation is UNCOMMITTED
The A2 remediation diffs exist only as working-tree changes on top of HEAD
`09e0edd` (`git status`: `M engineering/optical_engineering/budget.py`,
`M .../models/chromatic_dispersion.py`, `M .../reach.py`). Acceptance of THIS
review covers the verified working-tree state (hashes recorded in Check 7 and
in `LE-007-remediation-evidence.md`). If the deliverable is exported from git
HEAD alone, the two CLOSED defects would regress. **Recommendation:** commit
the remediation (and the evidence updates) before merge. Not an A5 action —
I own no implementation path.

### F-2 — LOW: `scripts/labctl` baseline drift (documented, ratified)
Additive-only (+47/−0) TASK-LE-005 `linkcalc` group; pre-LE-005 hash
`ebd5954d…` preserved in history; current hash matches the LE-005 evidence
record. Baseline register intentionally left unedited with the exception
recorded in `baseline.md` §2. No action needed.

### F-3 — INFO: `negative_length:` prefix on zero (not negative) dispersion
inputs in the pure core. This is the FROZEN shared lower-bound convention
(`units.py:66`), asserted by the frozen golden test
(`test_golden_semantics.py:105-107` documents the rationale), with
`non_physical_value:` correctly used at scenario boundaries post-remediation.
Naming oddity only; behavior correct per CONTRACTS §8.

### F-4 — INFO: last-digit float noise within fixture tolerance
e.g. hand 42.16216216216217 vs fixture 42.16216216216216 (rel ~2e-15). The
fixture's own rel=1e-9 policy absorbs it; no tolerance was widened to obtain
green (Check 2).

### F-5 — INFO: 2 Docker-probe skips are environment reasons
Images absent on this host; capability evidence is MANIFEST-driven
(`SIMULATOR-CAPABILITY.md:21-24`). Not counted as passed by run_all's own
policy; skips are documented, not hidden.

### F-6 — INFO: 135.9 dB "half-route gain" is a flagged course CLAIM
Ratified by A0 ruling R-LE004-1 (architecture-decisions.md §3): the engine
echoes it as declared, derives nothing from it, marks the proposed amplifier
set never sufficient (Check 6d). DERIVATION.md §4a documents that exact
reproductions require implausible conventions (double-counted splices or
changed connector counts). Not an engine defect.

---

## Final verdict

**GATE G9: ACCEPT.** All 10 mandatory checks PASS; both additional adversarial
probes PASS. No open CRITICAL/HIGH defect in formulas, units, provenance, or
simulator conversion. One MEDIUM process risk (F-1: uncommitted remediation)
recorded for the merge step. This review does not certify the implementation
author's work — it records independently derived evidence only.

**Signed:** A5 (independent verification agent), 2026-12-28 UTC.
**Evidence files created by this review (A5-owned, new):**
- `engineering/tests/verification/independent_rederivation.py` (Check 1)
- `engineering/tests/verification/import_independence_blocked.py` (Check 5)
- `engineering/tests/verification/check6_ambiguity.py` (Check 6)
- `engineering/tests/verification/check_unsupported_mappings.py` (probe A)
- `engineering/tests/verification/check_wavelength_rules.py` (probe B)
- `engineering/evidence/implementation/LE-009-review.md` (this file)
