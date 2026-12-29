# RESULTS — Campaign 1-R (Phase 10 re-execution)

**Campaign:** Campaign 1-R — fresh full execution of the Phase 10 protocol
(`experiments/campaign/PROTOCOL.md` rev 2, `CATALOG.yaml` v2) in the
re-qualified host environment, 2026-12-28.
**Why re-execution:** December Campaign 1 (`evidence/phase10/`, branch
`a6-campaign-exec`) completed and passed A7 G10 review, but its 188 sealed
run dirs are not present in this checkout (git history: no `evidence/runs`;
the old worktree is gone). Campaign 1-R produces its own evidence tree and
cross-checks every headline against December.
**Branch:** `phase10-campaign-execution`. **Helper:** `scripts/run-phase10.sh`
(**runbook:** `experiments/campaign/RUNBOOK.md`). **Ledger:**
`evidence/phase10-r/LEDGER.md`. **Findings:** `evidence/phase10-r/FINDINGS.md`.

Status: **IN PROGRESS** — E0/E1/E2 sealed; E3 pilot running; E3-full/E4/E6 pending.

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
(December's F-10.2 anomaly absent — recorded as an improvement, root cause
of December's anomaly unknown since its run dirs are gone).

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
behavior on non-RX modes differs from December; root cause of December's
crash is not re-derivable (its run dirs are gone). Recorded, not relabeled.

**Live fixed-mode runs:** QPSK-32GBd ACTIVE, QAM16-32GBd ACTIVE; the 3 RX
modes BLOCKED_QOT — **finding F-1R.4** (ADR-002 mixed-receiver constraint +
release lag between sequential submissions; worker 400 text in the DB
`qot_evaluations` rows; offline-vs-live divergence fully explained by live
spectrum state, not physics).

**Live adaptive run:** selected QPSK-32GBd (first of MODE_ORDER, first
feasible live) — behavior correct; the recorded finding is an analysis
artifact — **finding F-1R.3** (`e2_modes.py` reads `path_id`, the executor
stores `route`; the prediction lookup misses structurally, predicted=null
always; December's "6/6 match" is unverifiable from artifacts and consistent
with a degenerate None==None comparison).

December cross-check: **PARTIAL** — offline table margins agree; live-layer
findings are new (December's live artifacts absent); the raw_snr_tot
deviation did not reproduce.

## E3 — EXP-P10-003 contention & blocking — SEALED PASSED 150/150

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

## E4 — EXP-P10-004 fiber cut & restoration — PENDING

Seeds 1-5. (pending)

## E6 — EXP-P10-006 model consistency & sensitivity — PENDING

(pending)

---

## December Campaign 1 cross-check summary

(to be finalized when all cells sealed)

## Reproducibility statement

(to be finalized: integrity verify + reanalysis spot-checks + the exact
reproduction commands, per RUNBOOK.md §7)