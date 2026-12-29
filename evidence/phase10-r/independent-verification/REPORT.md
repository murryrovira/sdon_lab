# Independent Verification Report — Campaign 1-R (Phase 10 / gate G10)

**Verifier role:** A5 (independent adversarial verifier; not the implementation author).
**Subject:** Campaign 1-R claims on branch `phase10-campaign-execution`, HEAD `f0e6967`.
**Date:** 2026-12-29.
**Write scope:** This directory only (`evidence/phase10-r/independent-verification/`). The repo
was otherwise treated READ-ONLY. No calculator / catalogue / CLI / simulator / orchestrator file
was modified. No golden assertion was weakened; no failing output was deleted; no golden value
was altered to obtain green.

---

## 0. Method and independence

Expected values were re-derived **independently** from raw run directories and the December
CORRECTED baseline analysis JSONs — **not** copied from 1-R's rollups, `RESULTS.md`, or
`LEDGER.md`. The consolidated re-derivation is `verify_golden.py` (this directory); its full
output is `outputs/verify_golden_output.txt`. Result: **56 / 56 checks PASS, 0 FAIL, exit 0.**

Command:

```
python3 evidence/phase10-r/independent-verification/verify_golden.py
```

### Conventions (apply to every expected value below)

| Quantity | Unit | Convention / formula | Source of truth |
|---|---|---|---|
| OSNR / GSNR / Q-margin | dB | as emitted by GNPy 3.0.1 / qot model | raw `qot_result_raw` in run dirs |
| Received power | dBm | as emitted | raw `received_power_dbm` |
| Cross-model residual | dB | `residual = gnpy − mn`, rounded to 6 dp | `e6_crossmodel.py:171-177` |
| E4 interval durations | ms | `intervals_ms` from `e4-timeline.json` | raw run dirs; Dec authority `evidence/phase10/analysis/e4/` |
| E3 utilization | fraction | time-weighted `reserved_slots/slots` over **declared** `(active_s, expiry_s)` intervals | `e3_blocking.py:104,127-153` |
| Sealed status | enum | YAML manifest `"status"` field (regex `"(?P<s>):\s*"(PASSED|FAILED)"`) | `manifest.yaml` per run dir |

**Assumption notes:** (i) December "CORRECTED" authority is `evidence/phase10/analysis/e3-r2/`
and `evidence/phase10/analysis/e4/` (post TASK-A6-006), not the superseded gen-1 text.
(ii) The Phase-11 bundle `evidence/phase11/bundle/runs/` is git-tracked payload and is an
**ancestor of `f0e6967`** (verified: `git merge-base --is-ancestor` = YES; first commits
`cf5e4e4` + `5c53c2b`, both dated **2026-12-20**), i.e. it was present in the checkout during
1-R's 2026-12-28 run. (iii) Course/exam numbers are course-exercise values, never normative
ITU-T (scope note §6).

---

## 1. Reproduced golden values (A1 evidence)

All values below were re-derived from raw artifacts; full PASS lines in
`outputs/verify_golden_output.txt`.

### Inventory
- Total run dirs = **164**; sealed = **162**; sealed PASSED = **161**; sealed FAILED = **1**
  (`p10-e004-s1-20261229T123836Z`, the F-1R.6 duplicate-frequency dir, `SHA256SUMS` intact);
  unsealed (killed, preserved) = **2**. `RunStore.verify_dir` on all 162 sealed dirs: **0
  failures** (`outputs/verify_all_dirs.txt`).
- Independent status census (PyYAML `safe_load` on every `manifest.yaml`):
  `{PASSED: 161, FAILED: 1, NO-MANIFEST: 2}`. The two manifest-less dirs are exactly the killed
  E3 dirs `p10-e003-s1007-a9-shortest-path-least-loaded-20261228T204119Z` and
  `p10-e003-s1030-a9-qot-aware-k-least-loaded-20261229T033134Z` — killed before sealing, which
  fixes the preserved-killed count at **2** (see MEDIUM-1).

### E0 (baseline physics) — PASS
- Across all 3 seeds (`s1/s2/s3`): `osnr_db = 21.90556317230515`, `gsnr_db = 21.72431839679117`,
  `pre_fec_ber = 0.010004065133007996`, `q_margin_db = 3.86422521907568`,
  `received_power_dbm = −20.0`, route R1-R2-R4, slot 1, `gnpy_version = 3.0.1`,
  `model_sha256 = 7b2b6ee29b70c9820905becd732440d2a69fd3f0788775e31c6a34c01ff8d217`.
- Physics **byte-identical** across the 3 seeds and **bit-equal** to December E0 on every physics
  field. (Setup latency 1.086 vs 1.112 s differs — host timing, non-physics.)

### E1 (layer-a fiber-loss sweep) — PASS
- via-r2: level-0 `q_margin = 3.86422521907568` → level-8 `3.83714548741692` (bit-identical to
  December). via-r3: **constant** `3.8426090260298778` across all levels (no fiber-loss
  sensitivity on that route). 8 dB crossover confirmed: at +8 dB, via-r2 (3.8371) < via-r3
  (3.8426), so the preferred route flips — matches the CATALOG declared scenario.

### E2 (RX-mode offline margins) — PASS
- First carrier set: `QPSK-32GBd-RX = 3.86422521907568`, `QPSK-32GBd-RX-HS = 9.137767811780067`,
  `QAM16-32GBd-RX = 8.181627417451889` — byte-identical to December. (Second carrier set
  3.8426 / 9.0202 / 8.1161 also matches.)

### E4 (restoration latency) — PASS
- 5 PASSED sealed dirs correctly identified (the FAILED `123836Z` dir excluded).
- Median `total = 38056.703 ms`; December authoritative median `38050.989 ms`; Δ = **+5.714 ms**.
- All four Δ components confirmed against `evidence/phase10/analysis/e4/restoration-distribution.json`:
  detection −0.048, computation +0.030, provisioning +1.093, interruption_probe **+103.104** (ms).
- `path_stretch = null` in all 5 — **honest and consistent** (both campaigns' raw is `null`;
  1-R discloses at `RESULTS.md:204-205`). The schema's 4/3 entry is a documented *example*, not a
  discrepancy.

### E6 (cross-model + sensitivity) — PASS with observation
- Canonical residual (baseline / via-r2 / bidirectional / QPSK-32GBd-RX): `osnr_residual =
  −5.620437 dB`, `gsnr_residual = −5.074682 dB`; recomputed exactly as `gnpy − mn` rounded to 6 dp.
- Sensitivity superset: December **27** delta keys ⊆ 1-R **30** keys; **0** value mismatches on
  common keys (bit-equal). Scenario scope declared at `CATALOG.yaml:311` (fiber loss +0.1 dB/km on
  L-R2-R4, +8 dB over the 80 km span, single-span one-at-a-time).
- **Observation (not a FAIL):** the OSNR response to +8 dB span loss is **−1.27 dB**, smaller than
  a naive 1:1 attenuation response. Identical in both campaigns. E6 carries **no** agreement pass
  criterion, so this is recorded as an observation, not a defect.

---

## 2. Findings (severity-ordered)

### HIGH-1 — E3 holds are NEVER enforced; the 0-blocking result is physically vacuous
**Where:** `experiments/campaign/run_campaign.py:704` compares `now = now_mono()` (absolute
monotonic uptime, ≈ 19970 s) against `svc["expiry"] = active_wall + hold` (a relative timestamp,
≈ 27.8 s, set at `:724`/`:728`). The comparison is therefore **always true**, so every service is
released on the next iteration — "manual release" ≈ 0.17–1.1 s after ACTIVE despite
`hold_s_enforced = 24`.

**Evidence (commands + outcomes):**
- Every release row has negative `expiry_s`: 1-R **10500/10500**, December **11624/11624**
  (`outputs/e3_recount.txt`; reproduced by `verify_golden.py`). Sample row:
  `expiry_s = −19771.7688`, `release_s = 5.0868`, `release_latency_s = 19776.8556` (the huge
  "latency" is an artifact of the sign error).
- **True** concurrency from the events DB (RESOURCE_RESERVED→RELEASED sweep): **max = 1** in all
  sampled runs (`outputs/e3_actual_concurrency.txt`). No contention ever occurred.
- Consequence: `0/1500 blocked` in **all five arms** is **structurally guaranteed**, not evidence
  about the 8-slot ceiling or the blocking policy.

**Utilization is an artifact, not physics:** `outcomes.csv` records the **declared**
`expiry_s = active_s + hold_s_enforced` (e.g. 5.0854 → 29.0854 for hold=24), while the actual
dwell is `duration_s ≈ 1.09 s`. `e3_blocking.py:104,127-153` integrates the **declared**
`(active_s, expiry_s)` intervals, so `mean_utilization` (0.57–0.73) and `peak_utilization` (up to
**1.25**, `peak_slots = 10` > the 8-slot ceiling) overstate true occupancy. Since true concurrency
is 1, `peak_slots = 10` **never reflects physical oversubscription**. This resolves the earlier
"peak_slots > 8 / util > 1.0" concern: those numbers are declared-interval artifacts.

**Provenance:** this is a **PRE-EXISTING** driver bug — the identical code path is present in the
December baseline. 1-R **faithfully reproduced** it; neither campaign flagged it. This is a
validity/scope finding, **not** a 1-R integrity failure, but it invalidates the E3 headline for
**both** campaigns.

**Disposition:** blocks acceptance of the E3 *interpretation*. Requires (a) disclosure, (b) a
driver fix (compare on a single time base), and (c) either a re-run or an explicit "physically
vacuous" annotation on the E3 cells.

---

### HIGH-2 — F-1R.5(a) cites "report" utilization values that do not exist, misattributed to the wrong arms
**Where:** `evidence/phase10-r/FINDINGS.md:137-141` (and `LEDGER.md:195-196`) claim December's
CAMPAIGN-REPORT E3-correction table is "malformed (6 cells under a 7-column header)" and that the
report's util column "disagrees with December's own JSON: report A6 util 0.612 vs JSON 0.570;
report qk|ll 0.743 vs JSON 0.676."

**Evidence (refutation):**
- December's report has **two** E3 tables — original (`evidence/phase10/CAMPAIGN-REPORT.md:107-113`)
  and corrected (`:167-173`) — and **both are 5-column blocking tables with NO util column**
  (`arm | blocked/requests | run-mean | run-sd | Wilson`). The only util value anywhere in the
  report prose is `0.565` (`:180`, sp×ll).
- `grep -rn "0\.612\|0\.743\|0\.6125\|0\.7427" evidence/phase10/*.md evidence/phase11/bundle/*.md`
  → **empty**: these values appear in **no** December markdown report.
- The values exist only as **individual-run** `mean_utilization` entries in
  `evidence/phase10/analysis/e3-r2/utilization.json`, and they belong to the **wrong arms**:
  - `:733` `0.6125188…` = run `s1021-a9-shortest-path-least-loaded` (**sp|ll**, not "A6").
  - `:586` `0.742745482…` = run `s1017-a9-shortest-path-first-fit` (**sp|ff**, not "qk|ll").
- 1-R's JSON-side per-arm means (A6 0.570, qk|ll 0.676, sp|ll 0.565) **are** correct (re-derived:
  0.5697 / 0.6762 / 0.5648). The defect is entirely on the "report" side of the comparison.

**Disposition:** F-1R.5(a) is **unreliable** — its accusation against December rests on
nonexistent, misattributed evidence. A reviewer acting on it could "correct" December's report on
false premises. Blocks acceptance pending retraction/correction. (Note: the *genuine* underlying
E3 problem is HIGH-1, which 1-R did **not** identify.)

---

### HIGH-3 — "December artifacts absent / unverifiable / gone" claims are false statements of fact
**Where:** `FINDINGS.md:63,86,122`; `RESULTS.md:72-73,92,104,108,294`; `LEDGER.md:14,103,108,211,301`
claim December's E1/E2 run artifacts are "absent / gone / unverifiable / NOT in this checkout."

**Evidence (refutation):**
- December's E1/E2 run dirs were committed into the Phase-11 bundle on **2026-12-20**
  (`git log --diff-filter=A` → `cf5e4e4`, dated 2026-12-20 01:41:18 +0000).
- `cf5e4e4` is an **ancestor of `f0e6967`** (`git merge-base --is-ancestor` = YES), so the bundle
  (git-tracked, 5410 files) was in the checkout **8 days before** 1-R's 2026-12-28 execution.
- 1-R **used this same bundle for E6** (canonical `p10-e006-s1-20261219T181958Z`).
- **Internal contradiction:** 1-R's own `LEDGER.md:253` states the payload is "preserved
  payload-only in the Phase-11 bundle" — while `FINDINGS/RESULTS` declare the E1/E2 December data
  unavailable. Both cannot be true.

**Disposition:** these are false statements of fact made available at execution time, contradicted
by 1-R's own ledger. Blocks acceptance pending correction. (The numerical E1/E2 cross-checks that
*did* use the bundle are honest and exact — see §1.)

---

### MEDIUM-1 — LEDGER miscounts the preserved killed directories
**Where:** `evidence/phase10-r/LEDGER.md:321` states preserved-not-counted = "3 reboot-killed E3
dirs + 1 E4 FAILED dir."

**Evidence:** the filesystem holds **2** unsealed killed E3 dirs (both manifest-less, i.e. killed
before sealing: `p10-e003-s1007-…-20261228T204119Z` and `p10-e003-s1030-…-20261229T033134Z`) +
the 1 sealed FAILED E4 dir, which is *sealed*, not killed. Independent census:
`{PASSED: 161, FAILED: 1, NO-MANIFEST: 2}` (`verify_golden.py`; `outputs/verify_all_dirs.txt`).

**Disposition:** minor factual miscount; correct the ledger. Not a blocker.

---

### LOW-1 — E4 interval decomposition is not exhaustive
**Where:** `RESULTS.md:191-197` interval table.

**Evidence:** `detection + computation + provisioning` leaves a residual of **~104–115 ms** against
`total` in all 5 dirs (reproduced; `verify_golden.py` asserts `100 < resid < 120`). This is the
DEGRADED→QoT-ready gap and is unattributed in the report.

**Disposition:** cosmetic completeness gap; the headline median and the four named Δ components are
exact. Not a blocker.

---

### OBS-1 — E6 attenuation response is sub-1:1 (observation only)
The +8 dB span-loss scenario yields −1.27 dB OSNR (and −1.25 dB GSNR), i.e. smaller than a naive
1:1 attenuation response. Identical in both campaigns; E6 has no agreement pass criterion.
Recorded for transparency, not a defect.

---

## 3. A3 — F-1R.6 fix: sound + meaningful regression test — **PASS**

Verified the full chain:
- **Fix:** `run_campaign.py:408-449` `reset_live_state` computes `stranded` = active/degraded
  service rows minus live-reservation request ids (`:428-431`), releases them via `release_request`
  (`:432`), and reports `services_remaining` (`:438-448`).
- **Gate:** `scripts/run-phase10.sh:152-157` HALTs unless **both** `live_remaining == 0` **and**
  `services_remaining == 0`.
- **Root cause chain (consistent):** E1 b1 left a stranded service row → reboots wiped the emulator
  → the Dec-29 12:36:30Z reconcile re-activated it → pre-fix `reset_live_state` released only
  reservation-holders → E4 `consistent_snapshot` (`store.py:626`) saw **two** active services at
  191.35 THz → `qot.contract` duplicate-frequency violation → RESTORE_FAILED. The FAILED manifest
  (`p10-e004-s1-20261229T123836Z`) records multiple `center_frequency_hz = 191350000000000.0`.
- **Regression test is non-tautological:** `TestResetLiveState` (`test_campaign.py:1160-1248`)
  seeds svc-a **with** a reservation and svc-b **stranded without** one, then asserts svc-b appears
  in `svc_released`, `services_remaining == 0`, `released == [svc-a, svc-b]`. This would **fail
  pre-fix**. It runs green (`1 passed`).
- **Commit scope:** `f843230` is **tooling-only** (`run_campaign.py` +28, `test_campaign.py` +91,
  `run-phase10.sh` +11, FINDINGS/LEDGER). It does **not** touch orchestrator physics.
- **Suite:** `python3 -m pytest experiments/campaign/tests/test_campaign.py -q` → **49 passed**,
  confirming the "49/49 OK" claim (`FINDINGS.md:208`).

---

## 4. Protected reference artifacts — intact — **PASS**

| Artifact | sha256 | Last modified | 1-R touched? |
|---|---|---|---|
| `topology/reference-diamond.yaml` | `f639873f8662c982…` | 2026-12-16 (`3559f2b`) | No |
| `topology/generated/gnpy/reference-diamond.network.json` | `29a0edd42363…` | 2026-12-16 (`b3578eb`) | No |
| `topology/provenance-baseline.json` (GNPy pin) | — | 2026-12-16 (`b3578eb`) | No |

- GNPy pin: **v3.0.1**, commit `fd32bf544310ac76172224bf2c2054a7d4e6d87a`.
- `git log --since="2026-12-27" -- topology/` → **empty**: no 1-R-era commit touched the protected
  baselines. The `topology_sha256 = 29a0edd4…` cited in canonical run inputs matches. Topology-v1,
  reference-diamond, and the GNPy 3.0.1 pin are preserved.

---

## 5. Per-criterion verdicts

| Criterion | Verdict | Basis |
|---|---|---|
| **A1** — golden values independently derived | **PASS** | 56/56 checks re-derived from raw run dirs + Dec analysis JSONs (`verify_golden.py`); not copied from 1-R rollups. |
| **A2** — cross-check honesty | **FAIL** (narrative) | Numerical cross-checks are honest and exact (§1), but the cross-check *narrative* contains HIGH-2 (F-1R.5(a) misattributed/nonexistent evidence), HIGH-3 (false "Dec artifacts absent" claims), and MEDIUM-1 (killed-count). |
| **A3** — F-1R.6 fix sound + meaningful regression test | **PASS** | Fix releases stranded rows; gate checks both conditions; test non-tautological and green; commit tooling-only; suite 49/49. |
| **A4** — reproducibility holds | **PASS** (caveat) | 162/162 sealed verify; physics byte-identical across seeds and to Dec; E4/E6 exact; protected baselines intact. **Caveat:** E3 blocking/concurrency results are not meaningful evidence (holds never enforced). |
| **A5** — no fabricated/substituted physics; scope claims accurate | **PASS** (caveat) | No fabricated/substituted physics anywhere; E4 `path_stretch=null` honest; E6 scope declared; E5/E7 OUT per CATALOG accurate. **Caveats:** E3 "0-blocked" is physically vacuous (pre-existing bug, unflagged by both campaigns); F-1R.5(a) evidence misattribution (counted under A2). |

---

## 6. Scope note

The generic T2.3 / exam-variant / attenuation / dispersion / PMD checklist in the dispatch belongs
to the **link-engineering** workstream, not Campaign 1-R (Phase 10). Campaign authority is
`sdon_ai_agent_handoff_plan.md` §Phase 10. This report verifies the 1-R dispatch criteria A1–A5 and
the December-correspondence claims; it does **not** adjudicate link-engineering fixtures. Course
numbers are course-exercise values, never normative ITU-T — no 1-R claim was found that treats them
otherwise.

---

## 7. Acceptance recommendation

**CONDITIONAL — do not accept as-is.** The sealed cells, physics, F-1R.6 fix, and reproducibility
are sound (A1/A3/A4/A5 pass on their own terms; no formula/unit/simulator-conversion defect was
found). Acceptance is blocked by two HIGH findings that require correction first:

1. **Retract/correct F-1R.5(a)** and the false "December artifacts absent/unverifiable" claims
   (HIGH-2, HIGH-3). The numerical cross-checks stand; the narrative claims do not.
2. **Disclose the E3 hold-truncation validity gap** (HIGH-1) and either fix the driver + re-run E3
   or explicitly annotate the E3 cells as physically vacuous (0-blocking is structural, not
   evidence about the 8-slot ceiling).

MEDIUM-1 (killed-count) and LOW-1 (E4 residual) should be corrected but are not blockers.

---

## 8. Limitations

- Did **not** re-run the full campaign; verification relies on the existing sealed artifacts and
  the December baseline. `TestResetLiveState` and the 49-test suite were re-run; the full
  `run-phase10.sh` gate was not re-executed end-to-end.
- The E3 true-concurrency check reads the events DB best-effort over a sample of sealed dirs; the
  negative-`expiry_s` result (10500/10500 and 11624/11624) is exhaustive and is the primary
  evidence for HIGH-1.
- The utilization-overstatement factor is stated mechanistically (declared hold 1–67 s vs actual
  dwell ≈ 1.09 s; `peak_slots = 10` vs true concurrency 1) rather than as a single scalar, because
  `hold_s_enforced` varies per arm.
- E6 has no agreement pass criterion; the sub-1:1 attenuation response is an observation, not a
  scored FAIL.

---

## Appendix — raw outputs (this directory)

| File | Content |
|---|---|
| `verify_golden.py` | Consolidated independent re-derivation (56 checks). |
| `outputs/verify_golden_output.txt` | Full PASS/FAIL output (56 PASS / 0 FAIL). |
| `outputs/verify_all_dirs.txt` | `RunStore.verify_dir` over 162 sealed dirs (0 failures). |
| `outputs/e3_recount.txt` | E3 sealed-dir recount (150 × 70 release rows). |
| `outputs/e3_early_release.txt` | E3 release-timing evidence (negative expiry_s). |
| `outputs/e3_concurrency.txt`, `outputs/e3_actual_concurrency.txt` | True-concurrency sweep. |
| `outputs/e4_recompute.txt` | E4 median + interval Δ recompute. |
| `outputs/e3_util_aggregate.txt` | December per-arm `mean_utilization` re-aggregation. |
