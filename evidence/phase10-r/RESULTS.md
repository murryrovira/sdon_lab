# RESULTS — Campaign 1-R (Phase 10 re-execution)

**Campaign:** Campaign 1-R — fresh full execution of the Phase 10 protocol
(`experiments/campaign/PROTOCOL.md` rev 2, `CATALOG.yaml` v2) in the
re-qualified host environment, 2026-12-28.
**Why re-execution:** December Campaign 1 (`evidence/phase10/`, branch
`a6-campaign-exec`) completed and passed A7 G10 review. Its raw run dirs are
not in `evidence/runs/` (gitignored; the old worktree is gone), though the
Phase-11 bundle preserves December's evidence (full dirs for E0/E1/E2,
payload-only for E3/E4/E6 — Corrections C2). Campaign 1-R produces a fresh
evidence tree in the re-qualified host and cross-checks every headline against
December's derived analysis artifacts.
**Branch:** `phase10-campaign-execution`. **Helper:** `scripts/run-phase10.sh`
(**runbook:** `experiments/campaign/RUNBOOK.md`). **Ledger:**
`evidence/phase10-r/LEDGER.md`. **Findings:** `evidence/phase10-r/FINDINGS.md`.

Status: **COMPLETE** — E0/E1/E2/E3/E4/E6 sealed (161 PASSED identities);
independent adversarial verification (A5) run at close-out; E3 fixed-driver
re-run commissioned (Campaign 1-R2 / E3-R2).

> **Corrections & material note (independent verification, 2026-12-29; full
> detail in FINDINGS.md "Corrections" + `independent-verification/REPORT.md`).**
> **(1) E3 is physically vacuous (F-1R.7).** The driver never enforced hold
> times — an absolute-vs-relative monotonic-clock bug (`run_campaign.py:704`
> compares absolute `now` to `:728`'s relative `expiry`) released every service
> ~1 s after ACTIVE, so true spectrum concurrency was 1 and "0/1500 blocked in
> all five arms" is STRUCTURALLY GUARANTEED, not a capacity result. This applies
> to December equally (pre-existing bug). The E3 cells below are preserved
> sealed and untouched, but their blocking/utilization INTERPRETATION is void;
> utilization (0.57-0.73, `peak_slots`>8) is a declared-interval artifact. A
> fixed-driver E3 re-run is commissioned as a distinct follow-on (Campaign
> 1-R2 / E3-R2) — a NEW measurement, not a December reproduction.
> **(4) The E3-R2 re-run is BLOCKED (F-1R.8 / ADR-004).** Its pilot HALTed on
> the first cell: real spectrum concurrency on the reference-diamond's disjoint
> routes yields two active services at the same frequency, which the QoT
> worker's flat frequency-keyed spectrum model + the contract's duplicate-check
> cannot represent (`SystematicQoTError: active_spectrum[1] frequency_hz
> duplicated`). PRE-EXISTING QoT-subsystem limitation unmasked by the F-1R.7 fix
> (never exercised before: every prior experiment ran ≤1 concurrent active
> service). The F-1R.7 driver fix is correct and stands; ADR-004 is raised for
> the QoT decision. No E3-R2 cells are produced until ADR-004 resolves.
> **(2) December's E1/E2 run dirs were NOT absent.** The Phase-11 bundle carries
> them (170 git-tracked files with live results, commit `cf5e4e4`, an ancestor
> of this branch); the "absent/gone/unverifiable" statements elsewhere in this
> file are corrected in FINDINGS.md (C2). December's E2 *analysis* under
> `evidence/phase10/analysis/` is genuinely absent, but the run dirs were
> available. **(3) F-1R.5(a) is RETRACTED** (December's report has no E3 util
> column; 0.612/0.743 were misattributed sp|ll/sp|ff run entries). The
> campaign's numerical cross-checks are unaffected and stand.

---

## E0 — EXP-P10-000 baseline & repeatability — SEALED PASSED ×3

Runs: `p10-e000-s1-20261228T192150Z`, `…s2-…192152Z`, `…s3-…192154Z`.

**Independent reproducibility verification** (this session, read-only field
diff of every `raw/*.json` across the three runs): the ONLY differing fields
are run-identity fields (`request_id`, `seed` label); every physics field is
identical across seeds 1-3. This matches the December headline ("identical
in every physics field across seeds; only setup_latency wall-jitters" —
December F-10.1; in this run even the wall-time fields were excluded from
the diff by design, and the physics core is byte-equal).

December cross-check: **AGREES**.

Observation (A7 note, non-blocking): `raw/metrics/` and `raw/qot-results/`
are empty directories in every E0 run; the QoT result is inlined in
`raw/e0-submit.json` (`qot_result_raw`). Layout-vs-content question for the
next protocol revision, not a correctness issue.

## E1 — EXP-P10-001 impairment-aware routing — SEALED PASSED

Run: `p10-e001-s1-20261228T192201Z`. Layers a / b1 / b2 / d all executed
(BD-1/BD-2 surfaces preflighted present).

**Layer a (offline sweep, levels 0-8 dB, 5 variants × 2 routes):** both
routes feasible at EVERY level; via-r2 q_margin 3.8642 → 3.8371 dB (the
level-8 variant degrades fiber L-R2-R4 only — loss_coef 0.2→0.3 dB/km,
verified in `inputs/model-variants/level-8/delta-record.json`); via-r3
byte-identical across levels (it does not traverse the degraded span).
`crossing_level_db: null` — no feasibility crossing inside the sweep.
December cross-check: **AGREES** (same sweep result).

**Derived prediction table** (`derived/qot-blocking-prediction.json`):
divergence at 8.0 dB — qot_aware_k picks via-r3, shortest_path picks via-r2
(margin crossover: via-r3 3.8426 > via-r2 3.8371 at level 8). December
cross-check: **AGREES** (December predicted the same 8 dB divergence).

**Layer b1 (declared policy override, min_q_margin_db=99.0):** observed
ACTIVE, expected BLOCKED_QOT → **finding F-1R.1** (probe cannot fire: the
first mode QPSK-32GBd has detailed_rx=false → q_margin null → nulls-semantic
skips the threshold; passes on OSNR 21.91 ≥ 11.0). Recorded, never
relabeled. Full analysis: `FINDINGS.md`.

**Layer b2 (variant-worker live, worst level):** via-r3 ACTIVE (match —
December F-10.2's BLOCKED_QOT anomaly did NOT reproduce); via-r2 ACTIVE vs
expected BLOCKED_QOT → **finding F-1R.2** (the expectation table assumed a
crossing the layer-a sweep disproves).

**Layer d (live route=null under both policies):** qot_aware_k selected
R1-R3-R4 (via-r3); shortest_path selected R1-R2-R4 (via-r2) — live selection
matches the derived 8 dB divergence prediction exactly.

December cross-check: **AGREES on layers a + prediction; DIFFERS on b2**
(December's F-10.2 anomaly absent — recorded as an improvement. Correction
C2: December's run dirs are in the Phase-11 bundle, not "gone"; the F-10.2
root cause was simply not re-derived in 1-R).

## E2 — EXP-P10-002 modulation adaptation — SEALED PASSED

Run: `p10-e002-s1-20261228T192219Z`. Offline: 5 modes × 2 routes × 5
levels (E1's variant seam, `raw/mode-evals/`). Live: 5 fixed-mode + 1
adaptive submission at level 0 via-r2.

**Offline mode-feasibility table** (`derived/mode-feasibility-table.csv`):
all 5 modes feasible on both routes at level 0 — QPSK-32GBd (osnr 21.91,
q_margin/BER null: detailed_rx=false), QPSK-32GBd-RX (q_margin 3.86),
QPSK-32GBd-RX-HS (9.14), QAM16-32GBd (osnr 21.91, nulls), QAM16-32GBd-RX
(8.18). December cross-check: **AGREES** on the RX-mode margins (3.86/9.14/
8.18 — byte-identical to December's report); DIFFERS on QPSK-32GBd
(non-RX): December recorded the `raw_snr_tot` AttributeError deviation and
EXCLUDED the row; this run's sweep executor completed the eval (feasible,
null margin/BER) and KEPT the row. The raw_snr_tot deviation did not
reproduce in this run's mode evals (manifest deviations empty) — worker
behavior on non-RX modes differs from December. Correction C2: December's run
dirs are in the Phase-11 bundle (not "gone"); its crash root cause was not
re-derived in 1-R. Recorded, not relabeled.

**Live fixed-mode runs:** QPSK-32GBd ACTIVE, QAM16-32GBd ACTIVE; the 3 RX
modes BLOCKED_QOT — **finding F-1R.4** (ADR-002 mixed-receiver constraint +
release lag between sequential submissions; worker 400 text in the DB
`qot_evaluations` rows; offline-vs-live divergence fully explained by live
spectrum state, not physics).

**Live adaptive run:** selected QPSK-32GBd (first of MODE_ORDER, first
feasible live) — behavior correct; the recorded finding is an analysis
artifact — **finding F-1R.3** (`e2_modes.py` reads `path_id`, the executor
stores `route`; the prediction lookup misses structurally, predicted=null
always; December's "6/6 match" is checkable from the bundle's
`adaptive-check.json` (Corrections C2) and shows the same degenerate
predicted-null / vacuous-match signature).

December cross-check: **PARTIAL** — offline table margins agree; live-layer
findings are new (December's live artifacts absent); the raw_snr_tot
deviation did not reproduce.

## E3 — EXP-P10-003 contention & blocking — SEALED PASSED 150/150

> **⚠ PHYSICALLY VACUOUS — F-1R.7 (independent verification, 2026-12-29).**
> The driver's hold-expiry comparison (`run_campaign.py:704`, absolute `now` vs
> `:728` relative `expiry`) was always true, so hold times were never enforced
> and true spectrum concurrency was 1 in every run. The "0/1500 blocked" below
> is STRUCTURALLY GUARANTEED — not evidence about the 8-slot ceiling or the
> blocking policy — and the utilization below is a declared-interval artifact
> (true occupancy: one service). December's E3 is equally vacuous (same
> pre-existing bug). These 150 cells are preserved sealed and untouched; their
> blocking/utilization interpretation is VOID. A fixed-driver re-run
> (Campaign 1-R2 / E3-R2) was commissioned to recover a valid measurement but
> is **BLOCKED (F-1R.8 / ADR-004)**: its pilot HALTed on a pre-existing QoT
> `active_spectrum` multi-service limitation (real concurrency on the diamond's
> disjoint routes yields two active services at one frequency, which the QoT
> model cannot represent). No E3-R2 cells exist yet; see ADR-004. The
> setup-latency figures remain a real host-timing property but were measured
> under concurrency = 1.

Pilot: seeds 1001-1003 × 5 arms (A=6 reference + A=9 4-cell grid), 15/15
sealed. §6.1 variance review: COMPLETE with zero red flags — every arm 0%
blocking, matching December's CORRECTED baseline; the F-A7-4 artifact
pattern (66-char request ids) is absent (1-R ids ~46 chars, under the 64 cap;
`checked_request_id` preflight active). Review artifact:
`evidence/phase10-r/e3-pilot-review.json`.

Full grid: 30 seeds (1001-1030) × 5 arms = 150 cells, all sealed rc=0
(completed 2026-12-29T12:32:11Z; two machine reboots killed cells mid-run —
killed pre-finalize dirs preserved unsealed, identities re-run fresh; zero
duplicate sealed identities, zero missing seed×arm combinations).

### Blocking (fixed counting rule, workload.classify; mutually exclusive categories)

| arm | measured | accepted | blocked | qot | spectrum | no_route | prov_fail | invalid | unknown |
|---|---|---|---|---|---|---|---|---|---|
| A6 \| qot_aware_k \| first_fit | 1500 | 1500 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| A9 \| qot_aware_k \| first_fit | 1500 | 1500 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| A9 \| qot_aware_k \| least_loaded | 1500 | 1500 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| A9 \| shortest_path \| first_fit | 1500 | 1500 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| A9 \| shortest_path \| least_loaded | 1500 | 1500 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

7500/7500 measured requests carried (5 arms × 30 seeds × 50). Carried load:
A6 = 180.0 Erlangs, each A9 arm = 270.0 Erlangs. Unknown-category findings: 0.
**Every arm 0% blocking reproduces December's CORRECTED baseline exactly**
(December's original "100% QoT-blocked" headline was the 66-char-request-id
harness artifact F-10.7, remediated in commit 6d1a280; the corrected
all-arms-0% is the valid baseline and 1-R matches it).

### Setup latency (submit→active per accepted request; §2.4, W4 serialization included)

Pooled percentiles per curve group (mean over runs of per-run statistics):

| arm | mean | p50 | p95 | p99 |
|---|---|---|---|---|
| A6 \| qot_aware_k \| first_fit | 1.384 | 1.382 | 1.406 | 1.418 |
| A9 \| qot_aware_k \| first_fit | 1.388 | 1.386 | 1.408 | 1.419 |
| A9 \| qot_aware_k \| least_loaded | 1.880 | 1.877 | 1.907 | 1.926 |
| A9 \| shortest_path \| first_fit | 1.376 | 1.374 | 1.398 | 1.412 |
| A9 \| shortest_path \| least_loaded | 1.893 | 1.891 | 1.921 | 1.939 |

Structural pattern: least_loaded arms carry ~+0.5 s setup latency over
first_fit arms — reproduces in both campaigns. Absolute values sit ~+0.18 s
above December on 4/5 arms (host-timing property of the restarted
environment; recorded, not explained away). December's sp×ll outlier
(2.44 s) did NOT reproduce: 1-R sp×ll (1.89 s) matches qk×ll (1.88 s).

### Slot utilization (time-weighted reserved_slots/slots, active→expiry intervals)

Per-run means across 30 seeds: A6|qk|ff 0.571 (range 0.381-0.651),
A9|qk|ff 0.723 (0.460-0.893), A9|qk|ll 0.650 (0.434-0.911),
A9|sp|ff 0.721 (0.460-0.894), A9|sp|ll 0.650 (0.430-0.912).
December cross-check: 4/5 arms within ±0.026; December's sp×ll low-util
outlier (0.565) did not reproduce (1-R 0.650, matching qk×ll) — see
FINDINGS.md F-1R.5.

Artifacts: `evidence/phase10-r/analysis/e3/` — blocking-breakdown.csv,
blocking-curves.json, latency-percentiles.json, utilization.json,
request-results-rollup.csv (+ provenance sidecars; RUNS=150).

## E4 — EXP-P10-004 fiber cut & restoration — SEALED PASSED 5/5

Seeds s1-s5 (run-identity labels; no RNG — 5 independent physical runs, fresh
phase8b stack each). Cut link L-R2-R4 (F-P8-001, WSS cross-connect removal),
single affected service T-R1→T-R4 slot 1 QPSK-32GBd. A5 criteria R-1..R-3.

**Outcome: 5/5 restoration success (success_rate 1.0).** Median total
restoration time **38 056.7 ms** (probe quantization ±100 ms, DD §3.2).

Seed 1's FIRST attempt FAILED (rc=1, dir `p10-e004-s1-20261229T123836Z`,
preserved) — root cause F-1R.6 (a stranded E1 service row re-activated by the
preamble reconcile poisoned the restore QoT snapshot with a duplicate
191.35 THz frequency). Fixed in tooling (commit `f843230`), fix verified live,
seed 1 re-run PASSED (`p10-e004-s1-20261229T125439Z`). The FAILED dir is
never counted (sealed_cells.py counts PASSED only) and never relabeled.

### Interval distribution (median ms; 1-R vs December CORRECTED)

| interval | 1-R median | Dec median | delta |
|---|---|---|---|
| computation | 0.154 | 0.124 | +0.030 |
| detection | 500.341 | 500.389 | −0.048 |
| interruption_probe | 715.589 | 612.485 | +103.1 |
| provisioning | 37 451.635 | 37 450.542 | +1.093 |
| **total** | **38 056.703** | **38 050.989** | **+5.714** |

The dominant term (provisioning, ~37.45 s) reproduces within **1.1 ms**;
detection within 0.05 ms (500 ms probe cadence); total within **5.7 ms** —
deep inside the ±100 ms probe quantization. The only notable difference is
`interruption_probe` (+103 ms ≈ one probe-quantization step): a probe-edge
timing artifact, not a real restoration delay (total and provisioning match).
`path_stretch`: null in both campaigns (the driver does not report it — DD
§2.3; never fabricated).

**December cross-check: EXACT** — 5/5 success and median 38 051 ms both
reproduce (Δ 5.7 ms).

Canonical dirs: `p10-e004-s1-20261229T125439Z` … `s5-20261229T130747Z`
(5 dirs) + the preserved FAILED `p10-e004-s1-20261229T123836Z`.
Analysis: `evidence/phase10-r/analysis/e4/` — restoration-timeline.csv,
restoration-distribution.json, restoration-summary.json (+ provenance
sidecars; SUCCESS RATE 1.0 over 5 runs).

## E6 — EXP-P10-006 model consistency & sensitivity — SEALED PASSED

Run: `p10-e006-s1-20261229T131953Z` (seed 1; single cell per CATALOG).
GNPy pinned 3.0.1 (identity-verified worker) vs Mininet-Optical @7ba048f
(pinned emulator image), via-r2 + via-r3 bidirectional, 5 transceiver modes
(QPSK-32GBd / -RX / -RX-HS, QAM16-32GBd / -RX), 3 spectral loadings
(baseline / 1-active / 3-active), plus the fiber_loss +0.1 dB/km sensitivity
on L-R2-R4.

**Not hollow.** December's E6 had a hollow-PASS failure mode (empty monitors
sealed PASSED, F-10.6). Verified this run produced real cross-model data
before accepting the PASS: mn monitors bit-identical to December (osnr 27.526,
gosnr 26.799), GNPy produced 60 evaluations with the canonical baseline/via-r2/
QPSK-32GBd-RX values bit-identical to December. The 18 s wall time is warm
start + fast deterministic compute; December's ~1.5 h spanned the three fix
iterations of the F-10.6 lineage, not more physics.

### Cross-model residuals (canonical matched pair)

via-r2 / bidirectional / baseline loading / QPSK-32GBd-RX — the one key where
both models produce a comparable value:

| quantity | GNPy | mn | residual |
|---|---|---|---|
| OSNR | 21.905563 dB | 27.526 dB | **−5.620437 dB** |
| gSNR | 21.724318 dB | 26.799 dB | **−5.074682 dB** |

**December cross-check: EXACT.** December's canonical residual
(`evidence/phase11/bundle/derived/g11-e6/cross-model-residuals.csv`, the one
data row) is −5.620437 / −5.074682 — reproduced to the last decimal. December's
report table and its bundle JSON agree for E6 (contrast F-1R.5's E3 table).

### Unmatched keys — identical structure

12 unmatched: 11 gnpy-only (1-active / 3-active loadings, for which mn has no
monitor) + 1 gnpy-excluded (count 48, "non-canonical mode or errored eval —
full set preserved in raw/gnpy/evals.json"). Key-for-key identical to
December's `unmatched-keys.json`. The mn side only monitors the baseline
loading; the loadings and excluded modes are declared, never fabricated.

### Sensitivity (fiber_loss +0.1 dB/km on L-R2-R4)

1-R produced **30 delta pairs**; December produced **27**. All 27 December
pairs are present in 1-R and match **exactly** (0 value differences on
osnr_delta_db / gsnr_delta_db). 1-R adds 3 pairs December lacks — via-r2
QPSK-32GBd (non-RX) at baseline / 1-active / 3-active, valid deltas
(osnr_delta ≈ −1.269 dB, gsnr_delta ≈ −1.247…−1.251 dB). This is a coverage
**superset**, consistent with the E2 non-RX deviation (December excluded the
QPSK-32GBd non-RX row; 1-R completes it). The sensitivity direction is
physical: +0.1 dB/km fibre loss lowers both OSNR and gSNR by ≈1.25–1.27 dB.

**December cross-check: residual EXACT; sensitivity a strict superset** (all
December pairs reproduce; +3 coverage from the non-RX mode 1-R completes).

### Reproducibility within 1-R

The sealed run's own `derived/` artifacts (cross-model-residuals.csv,
sensitivity-deltas.json, unmatched-keys.json) are **byte-identical** to the
rollup in `evidence/phase10-r/analysis/e6/` — the versioned analysis script
reproduces the run's derived output exactly. Provenance sidecars pin every
input sha256 in both locations.

Canonical dir: `p10-e006-s1-20261229T131953Z`. Analysis:
`evidence/phase10-r/analysis/e6/` (3 artifacts + 3 provenance sidecars;
MATCHED PAIRS 1, unmatched 12, RC=0).

---

## December Campaign 1 cross-check summary

Authority: December's derived analysis artifacts (JSON/CSV with provenance
sidecars), NOT hand-written report tables — F-1R.5 established that
December's E3 report table disagrees with December's own analysis JSON.

| exp | December headline | Campaign 1-R | verdict |
|---|---|---|---|
| E0 | physics identical across seeds; only setup_latency wall-jitters (F-10.1) | physics core byte-equal across s1-s3 (read-only field diff) | **AGREES** |
| E1 layer a + 8 dB prediction | both routes feasible every level; divergence at 8.0 dB | identical sweep; identical 8 dB divergence; live selection matches | **AGREES** |
| E1 layer b2 | via-r3 BLOCKED_QOT anomaly (F-10.2) | via-r3 ACTIVE — anomaly absent | **DIFFERS** (improvement; Dec run dirs present in the Phase-11 bundle — Corrections C2; F-10.2 root cause not re-derived in 1-R) |
| E2 offline RX margins | 3.86 / 9.14 / 8.18 dB | byte-identical | **AGREES** |
| E2 QPSK-32GBd (non-RX) | `raw_snr_tot` AttributeError; row excluded | eval completed (feasible, nulls); row kept | **DIFFERS** (deviation did not reproduce) |
| E3 blocking | all 5 arms 0/1500 (CORRECTED baseline) | all 5 arms 0/1500, all categories 0, 7500/7500 carried | **EXACT** |
| E3 latency/util | structural ll>ff gap; sp×ll outliers (2.43 s / 0.565) | gap reproduces (+0.5 s); sp×ll outliers absent (1.89 s / 0.650); uniform +0.18 s host-timing shift (F-1R.5) | **PARTIAL** (structure yes, Dec sp×ll outlier campaign-specific) |
| E4 restoration | 5/5 success; median 38 051 ms | 5/5; median 38 056.7 ms (Δ 5.7 ms) | **EXACT** |
| E6 cross-model | OSNR −5.620 / gSNR −5.075 dB; 27 sensitivity pairs | residual −5.620437 / −5.074682 (exact); 30 pairs ⊇ Dec 27 (all match, +3 non-RX coverage); unmatched identical | **EXACT** (residual + unmatched; sensitivity superset) |

> **E3 caveat (F-1R.7):** the E3-blocking "EXACT" and E3-latency/util rows are
> numerically exact against December's CORRECTED baseline, but BOTH measurements
> are physically vacuous (hold times never enforced; true concurrency 1;
> F-1R.7). "Reproduces December exactly" on E3 means "reproduces a void
> measurement exactly." A fixed-driver re-run (E3-R2) is commissioned.

Findings raised by the cross-check: F-1R.5 — **(a) RETRACTED 2026-12-29**
(December's report has no E3 util column; the 0.612/0.743 values were
misattributed sp|ll/sp|ff run entries — Corrections C1), (b)/(c) stand;
F-1R.6 (E4 seed-1 stranded-service poisoning, fixed in tooling); **F-1R.7 (new,
independent verification): E3 hold-truncation makes the blocking headline
physically vacuous in both campaigns.** Findings raised by execution: F-1R.1-
F-1R.4 (E1/E2 probes, expectation table, analysis dead column, ADR-002 release
lag). All recorded in `FINDINGS.md`; none relabeled a run, none weakened a
golden assertion.

**Net:** every December CORRECTED headline that is a stable physical/algorithmic
property reproduces exactly (E0, E1-a, E2-RX, E3-blocking, E4, E6 residual +
unmatched). The E6 sensitivity is a strict superset (all 27 December pairs match;
+3 from the non-RX mode 1-R completes). The two E1/E2 live-layer DIFFERENCES are
December anomalies that did NOT reproduce (recorded as improvements, not
regressions). The E3 latency/utilization PARTIAL is a host-timing shift plus a
December-specific sp×ll outlier. No headline was contradicted by 1-R.

## Reproducibility statement

**Campaign identity.** Branch `phase10-campaign-execution`; the final campaign
state is the branch HEAD at completion (recoverable via `git log`). Key
commits: `6ad7262` deliverables+E0-E2+pilot, `c7b4039`/`00dbf06` reboot
checkpoints, `4e25230` E3 grid+cross-check, `f843230` F-1R.6 tooling fix,
`3f851d9` E4, then E6 finalization. Authority:
`experiments/campaign/PROTOCOL.md` rev 2 + `CATALOG.yaml` v2 (catalog
sha256 prefix `fab31d2fdba340c9`, recorded in every helper log header).

**One command per run.** Every cell is
`python3 experiments/campaign/run_campaign.py --catalog <ID> --seed <n>
[--level <E> --routing <R> --spectrum <S>]`. The helper
(`scripts/run-phase10.sh`) adds only the recovery preamble, resume
inventory, and driver lock — the protocol contract is unchanged.

**Integrity.** Every sealed run dir carries `SHA256SUMS`; verify with
`sha256sum -c SHA256SUMS` inside the dir or
`python3 -c "from observability.run_store import RunStore; print(RunStore.verify_dir('<dir>'))"`.
Verified this campaign: the 3 reboot-rerun E3 cells (s1030 arms 2-4) return
`(True, [])`; the killed-pre-finalize dirs correctly report missing
SHA256SUMS (unsealed, preserved, never counted).

**Reanalysis from sealed dirs alone.**
`python3 observability/analysis/reanalyze.py <run-dir>` re-derives + verifies
per dir. Campaign rollups: `e3_blocking.py` over the 150 sealed E3 dirs
(RC=0, RUNS=150, unknown-category findings 0) ->
`evidence/phase10-r/analysis/e3/` with provenance sidecars pinning every
input sha256. Spot-check: re-derivation over 2 dirs reproduced per-run values
identically (PASS). E4/E6 rollups use the same versioned scripts
(`e4_restoration.py`, `e6_crossmodel.py`) with sidecars.

**Wholesale reproduction.** Check out branch `phase10-campaign-execution` at
the final campaign commit (branch HEAD), then
`./scripts/run-phase10.sh all` (+ §6.1 pilot review) `&& e3 && e4 && e6`,
then diff the sealed dirs' physics fields against the December headlines in
`evidence/phase10/CAMPAIGN-REPORT.md`. The system is deterministic: exact
equality is expected for physics fields; wall-time fields (setup latency,
restoration intervals) carry host-timing jitter (December F-10.1; 1-R F-1R.5c
records a uniform +0.18 s latency shift vs December on 4/5 E3 arms).

**Environment notes (host-dependent, documented).** Python 3.12.3; OVS kernel
modules do NOT survive machine restarts — the helper preamble reloads them
(`scripts/host/load-ovs-kernel-modules.sh`) and re-boots the compose stack
(ONOS health ~9 min cold). Known upstream-broken at this pin: mnoptical REST
`/rules?node=X` (HTTP 500) — use `labctl emulation dump rules` (adapter
`rules_source: model.switch_table`). Reboots mid-cell leave unsealed dirs —
preserved, never counted, identities re-run with fresh ids (1-R survived 2
machine reboots + 1 in-cell HALT this way; zero evidence lost).

**Analytical vs simulated scope.** All QoT physics is GNPy pinned 3.0.1
(identity-verified worker); the E6 mn side and all live provisioning are
Mininet-Optical/OpenFlow emulation — simulated, not measured hardware.
Course/exam numbers are course-exercise inputs, never normative ITU-T claims.
Unsupported simulation mappings are reported explicitly, never fabricated.