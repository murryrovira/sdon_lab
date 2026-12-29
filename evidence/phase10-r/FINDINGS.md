# FINDINGS — Campaign 1-R (Phase 10 re-execution, 2026-12-28)

Register convention: `F-1R.n`, recorded-not-relabeled (PROTOCOL.md §4).
December Campaign 1's register (`evidence/phase10/FINDINGS.md`, F-10.x) is
the cross-check baseline and is NOT modified.

## Corrections — independent adversarial verification (A5, 2026-12-29)

Campaign 1-R's close-out ran an independent adversarial verification
(`evidence/phase10-r/independent-verification/REPORT.md`; 56/56 golden values
re-derived from raw run dirs + December analysis JSONs, never from 1-R rollups).
It confirms the campaign's NUMBERS are honest and exact (E0/E1/E2/E4/E6 physics,
the E3-vs-December arithmetic, the F-1R.6 fix, reproducibility, protected
baselines) but caught three errors in this record and one scientifically
material gap. Original findings below are PRESERVED unmodified
(recorded-not-relabeled); these corrections are additive and authoritative.
Full evidence + commands: the report and its `outputs/`.

- **C1 — F-1R.5(a) RETRACTED (false premise).** December's CAMPAIGN-REPORT has
  NO E3 "util column": both E3 tables (`CAMPAIGN-REPORT.md:107-113`,
  `:167-173`) are 5-column blocking tables (`arm | blocked/requests | run-mean
  | run-sd | Wilson`), and `0.612`/`0.743` appear in NO December markdown.
  Those values are individual-run `e3-r2/utilization.json` entries owned by
  **sp|ll** (`:733`, `s1021-a9-shortest-path-least-loaded`) and **sp|ff**
  (`:585`, `s1017-a9-shortest-path-first-fit`) — not the A6/qk|ll arms
  F-1R.5(a) named. 1-R's per-arm JSON means (A6 0.570, qk|ll 0.676, sp|ll
  0.565) are correct; only the "report" side of the comparison was fabricated.
  F-1R.5(b) and (c) stand.
- **C2 — "December E1/E2 artifacts absent / unverifiable" is FALSE** (F-1R.3
  `:63-65`, `:86`; F-1R.4 `:122`; mirrored in RESULTS.md/LEDGER.md). The
  Phase-11 bundle carries December's E1/E2 run dirs — 170 git-tracked files
  with LIVE results (`raw/mode-evals/`, `raw/qot-sweep/`,
  `derived/adaptive-check.json`) — committed `cf5e4e4` (2026-12-20), an
  ancestor of this branch's first commit `6ad7262`, present for the entire
  campaign; 1-R used the same bundle for E6. December's bundle
  `adaptive-check.json` shows `predicted_first_feasible: null` with `match:
  true` and `findings: []` — the same degenerate signature F-1R.3 describes —
  so the data to check December's "6/6 match" WAS available and the
  "unverifiable" claim was wrong. (December's E2 *analysis* under
  `evidence/phase10/analysis/` is genuinely absent — only e0/e3/e3-r2/e4 — but
  the run dirs were not.) The E1/E2 numerical cross-checks stand; the
  availability claims do not.
- **C3 — preserved-killed count is 2, not 3** (LEDGER final-acceptance table).
  Killed unsealed E3 dirs: `p10-e003-s1007-…20261228T204119Z`,
  `p10-e003-s1030-…20261229T033134Z`. The E4 seed-1 dir is SEALED FAILED, not
  killed; it is counted separately under F-1R.6.
- **C4 — see F-1R.7 (below, new): the E3 blocking headline is physically
  vacuous** for BOTH campaigns — a pre-existing hold-truncation driver bug.
  This is the one scientifically material finding; it does not affect any other
  experiment, any sealed cell, any physics value, or the reproducibility claims.

## F-1R.1 — E1-b1 policy-override probe cannot fire the QoT-margin threshold (2026-12-28, E1 seed 1)

**Observation.** E1 layer b1 submits a request with the declared policy
override `min_q_margin_db: 99.0` (executor comment: "every candidate fails
the QoT policy") and expects `BLOCKED_QOT`. Observed: `ACTIVE`
(`raw/b1-blocked-qot.json`, `match: false` — recorded as a deviation, never
relabeled; run sealed PASSED).

**Root cause (from this run's own evidence, `qot_evaluations` rows
65-67).** The first mode tried is `QPSK-32GBd`, which has
`detailed_rx: false` in the algorithm config (`mode_detailed_rx`), so the
QoT result carries `q_margin_db: null` (and `pre_fec_ber: null`) while
`osnr_db`/`gsnr_db` are present. Policy evaluation is NULLS-SEMANTIC
(`orchestrator/qot_client.py` §7.2: a declared threshold is enforced only
when its metric is present) — a null margin SKIPS the 99.0 threshold instead
of violating it. The request then passes on OSNR (21.91 ≥ 11.0) and
provisions.

**Classification.** Probe-design finding, NOT a lab defect: the override
mechanism itself works (effective policy recorded in the run manifest), but
the probe chose a threshold on a metric the chosen mode never produces.
December's E1 report did not record a b1 deviation, so either December's
b1 fired (behavior drift since December — worth an A7 look) or December's
reporting missed it; this run's evidence chain is unambiguous either way.

**Recommendation (for a future protocol revision, NOT applied here).** To
exercise the margin threshold, the probe must either (a) override
`min_osnr_db` (present for every mode) or (b) force a `detailed_rx: true`
mode. Changing the probe mid-campaign would invalidate comparability with
December, so Campaign 1-R records the finding as-is.

**Side effect (recorded, benign).** The b1 ACTIVE service was later
restored-by-reconcile (correlation `…-rst-85fe62fc`, 19:22:33Z) and released
by the next preamble's `reset_live_state` (verified `live_remaining: 0`
before E3-pilot). No spectrum leaked into subsequent cells.

## F-1R.2 — E1-b2 expected-outcome table contradicts the layer-a sweep (2026-12-28, E1 seed 1)

**Observation.** Layer b2 expects `via-r2 → BLOCKED_QOT` at the most-degraded
level. Observed `ACTIVE`. The layer-a sweep (same variant models) shows
via-r2 feasible at EVERY level 0-8 dB (q_margin 3.837 at level 8 vs policy
threshold 0.0; `derived/feasibility-boundary.json`
`crossing_level_db: null`). The expectation assumed a feasibility crossing
that the declared sweep method proves does not exist inside the sweep range.

**Classification.** Expectation-table error, recorded not relabeled
(executor semantics `run_campaign.py:1270-1274`). December's F-10.2
anomaly (via-r3 BLOCKED_QOT vs expected ACTIVE) did NOT reproduce — via-r3
was ACTIVE as expected.

## F-1R.3 — E2 adaptive cross-check has a dead prediction column (analysis key mismatch; 2026-12-28, E2 seed 1)

**Observation.** `derived/adaptive-check.json`: every run has
`predicted_first_feasible: null`; the adaptive run (selected QPSK-32GBd)
therefore records a finding ("adaptive selection != first-feasible in
MODE_ORDER", predicted null). December's E2 reported "6/6 checks match,
0 findings" — the December run dirs/analysis are NOT in this checkout
(`evidence/phase10/analysis/` has e0/e3/e3-r2/e4 only), so December's
mechanism is unverifiable from artifacts.

**Root cause (code, verifiable in this run).** `e1_sweep_executor.py` stores
the path identity under the key `route` (= `entry["path_id"]` = "via-r2",
e1_sweep_executor.py:106). `analysis/e2_modes.py:78` builds table rows with
`e.get("path_id") or "-".join(e.get("path", []))` — `path_id` is never
present, so every table row falls back to "R1-R2-R4" while live run records
carry path "via-r2" (hardcoded, run_campaign.py:1345/1360). The
`feasible_by_cell` lookup key (path, level) therefore NEVER matches:
predicted is structurally always None. Two consequences:

1. The adaptive-vs-first-feasible check can never match whenever the
   adaptive run selects a real mode — this run's finding is an analysis
   artifact, not a lab behavior deviation. (The live adaptive selection
   QPSK-32GBd IS the first mode of MODE_ORDER and the live pipeline
   selected it as first-feasible — behavior correct.)
2. For the 5 fixed-mode runs, `ok = (not adaptive) or ...` is vacuously
   True — the "match" column carries no information for them. December's
   "6/6 match" is consistent with 5 vacuous trues + a degenerate
   None == None adaptive comparison (if December's adaptive run also came
   back BLOCKED_QOT with selected None), but this CANNOT be confirmed —
   December E2 artifacts are absent.

**Classification.** Analysis bug (dead code path), recorded not fixed
mid-campaign (changing `e2_modes.py` now would break comparability; the
fix — read `route` first — belongs to the next protocol revision). No
impact on E3/E4/E6 (they do not use e2_modes.py).

**Guard note (minor, for A7).** The worker's ADR-002 400 text embeds the
candidate mode name, so consecutive RX-mode requests carry DIFFERENT error
signatures and never accumulate the systematic-error burst streak
(`_track_qot_error_burst` counts identical signatures). Correct outcome
here (the 400s are declared physics constraints, F-1R.4), but the
mode-in-message is a burst-guard bypass path worth a future contract note.

## F-1R.4 — E2 live RX-mode submissions blocked by ADR-002 mixed-receiver constraint + release lag (2026-12-28, E2 seed 1)

**Observation.** The 3 fixed-mode RX submissions (QPSK-32GBd-RX,
QPSK-32GBd-RX-HS, QAM16-32GBd-RX) all returned BLOCKED_QOT live at level 0,
while the offline mode-feasibility table (same run, variant worker, no live
carriers) marks all three feasible (q_margin 3.86/9.14/8.18 dB). The DB
`qot_evaluations` rows show the mechanism: worker HTTP 400 —
"active carrier 191350000000000.0 has no detailed_rx while candidate mode
… does: GNPy 3.0.1 cannot compute mixed receiver models in one spectrum
(see ADR-002). Give all carriers detailed_rx or none."

**Root cause.** The E2 executor submits the 5 fixed-mode runs sequentially
with `hold_s=60`, releasing each ACTIVE service before the next submit
(run_campaign.py:1349-1350) but WITHOUT waiting for the adapter/worker to
tear down the lightpath. The first run (QPSK-32GBd, non-detailed_rx) leaves
carrier 191.35 THz active at the moment the RX runs' QoT evaluation reaches
the worker → ADR-002 forbids mixed receiver models in one spectrum → 400 →
BLOCKED_QOT. The offline-vs-live divergence is therefore fully explained by
live spectrum state, not physics: the constraint is declared (qot/worker.py:388,
ADR-002) and the worker's behavior is correct.

**Classification.** Executor sequencing finding (release-lag), recorded.
December's E2 live RX results are unverifiable (artifacts absent); December
reported no such blocking, but its report also never enumerated the
fixed-mode live outcomes (the "match" column is vacuous for them, F-1R.3).

**Recommendation (next protocol revision).** Between sequential fixed-mode
submissions that change receiver class, the executor should wait for carrier
teardown (adapter health / worker carrier-set empty) before the next
submit, or group submissions by receiver class. NOT applied mid-campaign
(comparability).

## F-1R.5 — E3 cross-check: December report table disagrees with December's own JSON; December sp×ll outliers did not reproduce (2026-12-29, E3 full grid)

Three observations from the E3 150-cell cross-check (authority: the analysis
JSONs with provenance sidecars, not hand-written report tables):

(a) **[RETRACTED 2026-12-29 — correction C1 above: December's report has NO
E3 util column, and 0.612/0.743 are misattributed sp|ll/sp|ff entries in
`utilization.json`, not report values. Original text preserved for the record.]**

Original text (preserved): **December's CAMPAIGN-REPORT E3-correction table is malformed and
inconsistent with December's own analysis artifacts.** The table rows carry 6
cells under a 7-column header, and its util column disagrees with
`evidence/phase10/analysis/e3-r2/utilization.json` computed from December's
own runs: report A6 util 0.612 vs JSON 0.570; report qk|ll 0.743 vs JSON
0.676; report sp|ll util 0.565 matches JSON (0.565). The JSONs are the
derived, provenance-bearing artifacts; the report table is a hand summary.
The report is sealed historical evidence and is NOT edited; recorded here.

(b) **December's sp×ll outliers did not reproduce.** December sp|ll showed
latency p50 2.434 s and util 0.565 (both outliers vs the other arms); 1-R
sp|ll shows 1.891 s / 0.650, matching qk|ll (1.877 s / 0.650). December's
pair was internally consistent (slow setup → low time-weighted occupancy),
so it was a real December property — but it was campaign-specific (transient
host state during the multi-day December campaign with 7 kill events), not
structural to the sp×ll arm. The structural least_loaded-over-first_fit
latency gap (~+0.5 s) reproduces in BOTH campaigns (Dec qk 1.70 vs ff 1.19;
1R qk 1.88 vs ff 1.39), which is the reproducible claim.

(c) **Uniform +0.18 s latency shift on 4/5 arms** (1-R first_fit arms ~1.38 s
vs December ~1.20 s; qk|ll 1.88 vs 1.70). Setup latency includes
serialization queueing (W4 lab property), so this is consistent with a
host-timing difference in the restarted environment. Recorded as a finding,
not explained away; it does not affect the blocking headline (exact
reproduction) or the structural latency pattern (b).

**Recommendation (next protocol revision).** Treat analysis JSONs (with
provenance sidecars) as the sole reporting authority; report tables must be
generated from them, not hand-transcribed. NOT applied mid-campaign.

## F-1R.6 — reset_live_state clean-slate gate missed stranded SERVICE rows; E4 seed 1 restore poisoned by duplicate-frequency snapshot (2026-12-29, E4 seed 1)

**Observed:** E4 seed 1 FAILED (preserved, dir
`p10-e004-s1-20261229T123836Z`): restore QoT evaluation rejected with
`QoT request contract violation: ['active_spectrum[1]: frequency_hz
191350000000000.0 duplicated']`; provisioning never started; service stayed
down (379/400 probes lost); state machine hit illegal transition
RELEASED -> RESTORE_FAILED. December's E4 passed 5/5 — this is new in 1-R.

**Root cause chain (fully evidenced):**
1. Dec 28 19:22Z — E1 run stranded service `p10-e001-s1-...-b1` (adapter
   PROVISIONED, emulator verify failed — the known benign reconcile WARN).
2. Machine reboots (Dec 28 ~20:41Z, Dec 29 ~03:31Z) wiped emulator/OVS state;
   the adapter-side ledger still held the path.
3. Dec 29 12:36:30Z — E4 preamble `reconcile` found the stranded service and
   "restored" it: re-verified emulator (signal + rules on R1/R2/R4) and
   REFRESHED the services row (`provisioned_utc` -> 12:36:30Z, state back to
   `active`). Observable in the live DB.
4. `reset_live_state` released only requests derived from LIVE RESERVATIONS
   (`list_live_reservations`); the stranded service had NO live reservations
   (its reservation rows were gone), so its SERVICES row survived the reset
   as `active`. The helper gate (`live_remaining == 0`) passed — it counts
   reservations only.
5. E4's own service was admitted at slot 1 = 191.35 THz (12:38:44Z). At
   restore (12:38:53Z), `consistent_snapshot()` builds active_spectrum from
   `services WHERE state IN ('active','degraded')` — TWO rows at 191.35 THz
   (stranded E1 b1 + E4's own svc) -> duplicate `frequency_hz` -> qot.contract
   violation -> RESTORE_FAILED.

**Why December did not hit it:** December's E4 (Dec 18) ran before any
stranded-service re-activation existed; the reconcile re-activation path +
reboot-wiped emulator state is specific to 1-R's multi-reboot history.

**Fix (tooling, applied same session; NOT an experiment-behavior change):**
`reset_live_state` (experiments/campaign/run_campaign.py) now also releases
stranded active/degraded SERVICE rows through the documented release CLI
(`release_request` — the only consistent release path; it also cancels a stale
adapter path) and reports `services_remaining`; the helper gate
(scripts/run-phase10.sh) HALTs unless BOTH `live_remaining == 0` AND
`services_remaining == 0`. Regression test:
`test_campaign.TestResetLiveState` (tmp-sqlite fixture, no lab/docker).
Campaign suite 49/49 OK. The reconcile-vs-reset interaction is noted, not
changed: reconcile's restore of a genuinely-provisioned stranded service is
correct recovery for ITS purpose; the clean-slate reset must not let such
rows survive, and now does not.

**Campaign handling:** FAILED seed-1 dir preserved (never relabeled, never
counted — sealed_cells.py counts PASSED only); E4 re-runs from seed 1 with a
fresh run id. The re-run records the fixed git SHA in its log header; the
failed run's header records the pre-fix SHA. Both preserved.

## F-1R.7 — E3 hold time was never enforced; the "0 blocked" headline is physically vacuous (pre-existing driver bug; 2026-12-29, found by independent verification)

**Observation (independent verification; confirmed in code + sealed data).**
The E3 driver's "driver-enforced release of expired holdings"
(`run_campaign.py:701-715`) releases a holding when `now >= svc["expiry"]`
(`:704`), where `now = now_mono()` is an ABSOLUTE monotonic timestamp (system
uptime, ~10^4 s) but `svc["expiry"]` is stored at `:728` as
`active_wall + hold_s`, with `active_wall = now_mono() - t0` RELATIVE (seconds
since run start, ~10^1 s). The comparison is therefore ALWAYS true: every
ACTIVE service is released on the next loop iteration (~0.2-1.1 s after ACTIVE)
despite its declared hold (1-67 s per arm). True spectrum concurrency is 1 in
every run; no contention ever occurs.

**Evidence.** Every release row carries a negative `expiry_s`: 1-R
10500/10500, December 11624/11624 (`independent-verification/outputs/
e3_recount.txt`); sample row `expiry_s = -19771.7688`, `release_s = 5.0868`,
`release_latency_s = 19776.8556` (the huge "latency" is the sign-error
artifact). Events-DB sweep (RESOURCE_RESERVED→RELEASED): max concurrency = 1
in all sampled runs. Consequence: `0/1500 blocked` in all five arms is
STRUCTURALLY GUARANTEED — it is not evidence about the 8-slot ceiling or the
blocking policy. The reported utilization (mean 0.57-0.73, `peak_slots` up to
10 > 8) integrates the DECLARED `(active_s, expiry_s)` intervals
(`analysis/e3_blocking.py:104,127-153`), so it overstates true occupancy and is
a declared-interval artifact, not physics.

**Provenance.** PRE-EXISTING driver bug — the identical code path is in the
December baseline. 1-R faithfully reproduced December's E3 (numerically exact);
neither campaign flagged it. This invalidates the E3 *interpretation* for BOTH
campaigns; it is NOT a 1-R integrity failure (no sealed cell, physics value, or
reproducibility claim is affected). December's corrected "all arms 0%" baseline
is equally vacuous.

**Disposition (A0-approved, 2026-12-29).**
1. Disclose + annotate the E3 cells/results as physically vacuous (RESULTS.md
   E3 + cross-check; LEDGER.md).
2. Fix the driver: store `expiry` on the same absolute base as `now`
   (`t0 + active_wall + hold_s`), extracted into `hold_expiry_abs()` /
   `release_expired()` (the code `e3_traffic_run` actually calls) with a
   non-tautological regression test `TestE3HoldEnforcement` that fails if
   either half reverts to a relative base.
3. Re-run the E3 grid (30 seeds × 5 arms) with the fixed driver as a distinct,
   clearly-labelled follow-on (Campaign 1-R2 / E3-R2) to recover a valid
   measurement. The vacuous 1-R E3 cells stay sealed and untouched. The re-run
   is a NEW measurement (holds enforced → true concurrency → the 8-slot ceiling
   is actually exercised), not a reproduction of December.

## F-1R.8 — the fixed-driver E3 re-run is blocked by a pre-existing QoT active_spectrum limitation (2026-12-29, E3-R2 pilot seed 1001)

**Observation.** The E3-R2 pilot (fixed driver, holds enforced) HALTed on its
FIRST cell (`p10-e003-s1001-a6-qot-aware-k-first-fit-20261229T192739Z`,
unsealed, preserved) with `SystematicQoTError`:
`active_spectrum[1]: frequency_hz 191350000000000.0 duplicated` — 3 consecutive
requests each failed EVERY candidate with the identical signature, tripping the
TASK-A5-004 hard guard (correctly: a contract failure must not masquerade as a
physics/policy BLOCKED_QOT).

**Root cause (evidence: the run's own `qot_evaluations` + `services` +
`reservations` rows in `runtime/orchestrator/orchestrator.db`).** With holds
NOW enforced (F-1R.7 fix working — `release-log.csv` shows positive `expiry_s`
and `release_latency_s ≈ +0.3 s`, i.e. releases happen AFTER expiry), multiple
services are simultaneously ACTIVE. The reference-diamond has DISJOINT routes
that reuse the same slot: e.g. a000 on `L-R1-R2`/`L-R2-R4` slot 1 and a001 on
`L-R1-R3`/`L-R3-R4` slot 1 are both active at once, both `center_frequency_hz =
191.35 THz` (slot 1). The link-level allocator (`first_fit_slot` →
`is_slot_free_on_links`) correctly allows this (disjoint links, no conflict).
BUT the QoT request's `active_spectrum` is a FLAT list of active services keyed
only by frequency (`store.consistent_snapshot` / `active_services_snapshot`:
one entry per active service, `frequency_hz` = the service's center
frequency). Two active services on the same frequency → the QoT contract's
duplicate-frequency check (`qot/contract.py:224`) fires → every candidate's QoT
evaluation raises → `SystematicQoTError`. The worker itself builds a
frequency-keyed `spectrum: dict[float, Carrier]` (`qot/worker.py:364-373`) that
cannot represent two carriers at one frequency, so the contract check mirrors a
real model limitation, not an arbitrary rule.

**Why this was never seen before.** The duplicate-frequency path requires ≥2
SIMULTANEOUSLY-active services sharing a frequency. Every prior experiment ran
with ≤1 concurrent active service or released everything before the next QoT
call: E1/E2/E4 ended with 0 active services; E3 was the vacuous concurrency=1
campaign (F-1R.7). No test exercises 2 concurrent services in `active_spectrum`
(grep: none). The F-1R.7 fix is the FIRST thing to make real spectrum
concurrency occur, so it unmasked this pre-existing limitation. It is NOT a bug
in the F-1R.7 driver fix (which correctly enforces holds); the driver fix is
working as intended.

**Architectural significance.** E3 as specified (real spectrum concurrency on
the reference-diamond) is INCOMPATIBLE with the current QoT worker's flat
frequency-keyed spectrum model + the contract's duplicate-frequency check: the
diamond's disjoint routes legitimately reuse slots, producing duplicate
frequencies in the active_spectrum that the model cannot represent. Resolving
this requires a QoT-subsystem decision (ADR), NOT a silent contract edit:
options include (a) scope active_spectrum per-link/per-route, (b) model
multi-carrier-per-frequency in the worker, (c) restrict E3 to a topology/scenario
where concurrent services cannot share a frequency, or (d) declare the
single-frequency-active assumption explicit and re-scope E3. Each changes the
QoT contract or the experiment's physical meaning — all require review.

**Disposition.** E3-R2 launch STOPPED at the pilot gate (per §6.1 pilot-first,
the gate did its job). The vacuous 1-R E3 cells stay sealed; the unsealed
E3-R2 pilot dir is preserved. Recorded as F-1R.8; an ADR is raised for the QoT
active_spectrum multi-service decision before any further E3-R2 attempt. The
F-1R.7 driver fix + regression test stand (they are correct and tested); only
the E3-R2 *execution* is blocked pending the ADR.

## (placeholder — E4/E6 findings appended as they arise)