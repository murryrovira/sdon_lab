# Campaign 1-R execution ledger — Phase 10 (2026-12-28)

Plan/authority: `experiments/campaign/PROTOCOL.md` (rev 2) + `CATALOG.yaml`
(catalog_version 2). Execution helper: `scripts/run-phase10.sh`. Runbook:
`experiments/campaign/RUNBOOK.md`. Run store: `evidence/runs/` (fresh in this
checkout). Branch: `phase10-campaign-execution`.

## Rulings (skill-required; each with cost-if-wrong)

- Ruling 1: Campaign 1 (Dec 2026, branch `a6-campaign-exec`, worktree
  `/workspaces/sdon_lab-wt/phase9-a6`) is COMPLETE per
  `evidence/phase10/{CAMPAIGN-REPORT,FINDINGS,HANDOFF}.md` (161/161 sealed
  PASSED; E3 corrected by TASK-A6-006/A7; A7 G10 review done). Its raw run dirs
  are not in this checkout's `evidence/runs/` (`git log --all -- evidence/runs`
  empty; the old worktree is gone), BUT December's evidence is preserved in the
  Phase-11 bundle (full E0/E1/E2 dirs + payloads for E3/E4/E6; commit
  `cf5e4e4`). User instruction "start phase 10" in this freshly-re-qualified
  environment = fresh full execution (Campaign 1-R) producing its own evidence
  tree, cross-checked against the December headlines. **[CORRECTION C2,
  2026-12-29: the original ruling's "the raw evidence is missing here" was
  FALSE — the bundle carries it; the re-execution decision itself stands as a
  fresh-execution choice, not a necessity forced by missing data.]**
  — Cost if wrong: ~9-11 h host time duplicating a completed campaign.
- Ruling 2: E3 full-grid approval. The user's "start phase 10 / document all
  results" is read as A0 approval of the full scope (December driver carried
  the same pre-approval: "A0 pre-approved the full grid — no re-ask"). The
  §6.1 pilot-first variance review + F-A7-4 red-flag check still run and are
  recorded BEFORE the full grid; a red flag halts the grid, it does not get
  waved through. — Cost if wrong: none structural; the pilot review gate is
  preserved either way.
- Ruling 3: ledger location. The executing-plans skill wants a git-ignored
  scratch workspace; this repo's culture is durable committed evidence, and
  the user asked for full documentation — so the working ledger lives in
  `evidence/phase10-r/LEDGER.md` (committed) instead of `.superpowers/`.
  — Cost if wrong: scratch noise becomes committed history (harmless,
  additive).
- Ruling 4: execution order = December driver order (E0×3, E1, E2, E3
  pilot+full, E4×5, E6): the December order is the proven one and matches
  stack-swap economics (E4/E6 swap the stack; E3 needs the stable canonical
  stack last-ish). The helper's `all` subcommand enforces it. E3 pilot
  results are reviewed before `e3` full starts.

## Pre-flight scan (shared interfaces)

- All experiments share ONE host stack (OVS bridge names in the shared netns;
  C10: two mn nets cannot coexist). E4 (phase8b stack) and E6 (harness mn
  session) swap the stack and restore the canonical adapter afterwards.
  => STRICTLY SERIAL execution; `run-phase10.sh` holds an flock so two
  concurrent drivers cannot race the stack. No task pairs may run in
  parallel.
- E1/E2 share the in-container sweep executor seam; E2 reuses E1's variant
  artifacts. Serial order E1→E2 is the safe one (December order).
- BD-1 (`least_loaded` in `config.SLOT_POLICIES`) and BD-2
  (`ServiceRequest.route`, ranked `qot_aware_k`) verified PRESENT on main
  before start (grep 2026-12-28): runner preflights will pass.
- Campaign unit tests green this session via `experiments/tests.sh` (which
  includes the campaign step) — 2026-12-28, exit 0.

## Execution log (helper appends one line per subcommand; manual entries here)
- 2026-12-28T19:21:38Z | help | git 8cd868e | catalog fab31d2fdba340c9 | exit 0 | log evidence/phase10-r/logs/help-20261228T192138Z.log | sealed_cells=0
- 2026-12-28T19:21:42Z | preflight | git 8cd868e | catalog fab31d2fdba340c9 | exit 0 | log evidence/phase10-r/logs/preflight-20261228T192141Z.log | sealed_cells=0
- 2026-12-28T19:21:42Z | preflight | git 8cd868e | catalog fab31d2fdba340c9 | exit 0 | log evidence/phase10-r/logs/preflight-20261228T192141Z.log | sealed_cells=0
- 2026-12-28T19:21:56Z | e0 | git 8cd868e | catalog fab31d2fdba340c9 | exit 0 | log evidence/phase10-r/logs/e0-20261228T192149Z.log | sealed_cells=3
- 2026-12-28T19:22:14Z | e1 | git 8cd868e | catalog fab31d2fdba340c9 | exit 0 | log evidence/phase10-r/logs/e1-20261228T192200Z.log | sealed_cells=4
- 2026-12-28T19:22:27Z | e2 | git 8cd868e | catalog fab31d2fdba340c9 | exit 0 | log evidence/phase10-r/logs/e2-20261228T192218Z.log | sealed_cells=5

### E0 (seeds 1-3) — sealed PASSED x3, 19:21:49-19:21:56Z
- Reproducibility verified INDEPENDENTLY (this session, read-only diff of raw/
  json across the 3 runs): only run-identity fields differ (request_id, seed
  label); every physics field identical across seeds — matches December
  headline. Runs: p10-e000-s{1,2,3}-20261228T1921*.
- Note: raw/metrics/ and raw/qot-results/ are empty dirs; QoT result is
  inlined in raw/e0-submit.json (qot_result_raw). Layout question for A7.

### E1 (seed 1) — sealed PASSED, 19:22:01-19:22:13Z (p10-e001-s1-20261228T192201Z)
- Layer a (offline sweep 0-8 dB): both routes feasible at EVERY level;
  via-r2 q_margin 3.8642->3.8371 (variant degrades L-R2-R4 only — loss_coef
  0.2->0.3 dB/km, delta-record verified); via-r3 byte-identical (does not
  traverse the degraded span). No feasibility crossing (crossing_level_db
  null). Matches December.
- Derived prediction table: divergence at 8.0 dB (qot_aware_k->via-r3,
  shortest_path->via-r2) — matches December's predicted divergence.
- Layer b1 DEVIATION (new finding F-1R.1): policy override
  min_q_margin_db=99.0 did NOT block; request ACTIVE. Root cause (from this
  run's qot_evaluations rows): first mode QPSK-32GBd has detailed_rx=false ->
  q_margin_db=null -> nulls-semantic skips the margin threshold -> passes on
  OSNR 21.9 >= 11. The probe as designed cannot fire; a min_osnr_db override
  would (osnr_db is present). Probe-design finding, NOT a lab defect;
  nulls-semantic is declared behavior (orchestrator/qot_client.py §7.2).
- Layer b2: via-r3 ACTIVE (match — December F-10.2 anomaly did NOT
  reproduce); via-r2 ACTIVE vs expected BLOCKED_QOT (deviation recorded —
  the expectation assumed a crossing the sweep disproves; recorded, never
  relabeled, per executor semantics run_campaign.py:1270-1274).
- Layer d: qot_aware_k selected R1-R3-R4 (via-r3), shortest_path selected
  R1-R2-R4 (via-r2) — consistent with the 8 dB margin crossover
  (via-r3 3.8426 > via-r2 3.8371 at level 8). Live selection == derived
  prediction.
- Side effect: b1 ACTIVE service was restored-by-reconcile at 19:22:33 and
  released by the next preamble's reset_live_state (verified live_remaining=0
  before E3-pilot).

### E2 (seed 1) — sealed PASSED, 19:22:19-19:22:27Z (p10-e002-s1-20261228T192219Z)
- Offline table: 5 modes x 2 routes x 5 levels; RX margins 3.86/9.14/8.18
  byte-identical to December. QPSK-32GBd (non-RX) row KEPT this run
  (feasible, nulls) vs December's raw_snr_tot AttributeError exclusion —
  deviation did not reproduce; December artifacts absent, not re-derivable.
- Live: 2 ACTIVE (QPSK-32GBd, QAM16-32GBd), 3 RX BLOCKED_QOT -> F-1R.4
  (ADR-002 mixed-receiver 400 + release lag; mechanism in qot_evaluations
  rows + qot/worker.py:388). Adaptive selected QPSK-32GBd (correct); the
  recorded mismatch is F-1R.3 (e2_modes.py path_id/route key bug ->
  predicted structurally null; Dec "6/6" unverifiable, likely degenerate).
- Analysis written to RESULTS.md E2 section + FINDINGS.md.

### E3 pilot — RUNNING (started 19:22:40Z; ~2 min/cell; 15 cells)
- Review tooling ready: evidence/phase10-r/tools/pilot-variance-review.py
  (identity chain R2, leak R3, warmup R4, status R5, missing R1; F-A7-4).
- December E3 baseline = CORRECTED result (all 5 arms 0% at declared load;
  original 100%-sp-ll headline was the 66-char-id harness artifact F-10.7,
  remediated 6d1a280 — compact arm slug + checked_request_id preflight).
- First sealed sp-ll cell (s1001): 50/50 accepted, 0% blocked — matches
  corrected December; request ids 46 chars (< 64 contract cap).
- Reproducibility tooling verified on sealed dirs (read-only):
  `sha256sum -c SHA256SUMS` OK (E0 s1); `RunStore.verify_dir` -> (True, []);
  `reanalyze.py <E3 cell> --derive-to /tmp` -> REANALYZE: PASS rc=0.
- 2026-12-28T19:54:01Z | e3-pilot | git 8cd868e | catalog fab31d2fdba340c9 | exit 0 | log evidence/phase10-r/logs/e3-pilot-20261228T192232Z.log | sealed_cells=20

### E3 pilot COMPLETE + §6.1 variance review — 2026-12-28T19:54-19:57Z
- 15/15 pilot cells sealed PASSED (p10-e003-s100{1,2,3}-*/), rc=0.
- Review tool: evidence/phase10-r/tools/pilot-variance-review.py ->
  evidence/phase10-r/e3-pilot-review.json: verdict COMPLETE, red_flags NONE.
  R1-R5 checks all pass: identity chain (cell.json vs dir name vs manifest)
  on every cell; leak-checks clean; warmup exclusions 20/cell; statuses PASSED.
- Result: ALL 5 arms block 0% on all 3 seeds (range [0.0, 0.0] per arm;
  150 measured requests/arm; every blocking category 0).
- F-A7-4 red-flag pattern (Dec: arm 100%-blocked while same-route sibling 0%,
  sd=0-at-100%): ABSENT — no arm blocks at all. Zero variance at 0% blocking
  is the expected deterministic result at this load envelope (8 slots, no
  contention arises). Matches December's CORRECTED E3 baseline (all five arms
  0%); the original 100% sp-ll headline remains the F-10.7 harness artifact.
- §6.1 decision (recorded per ruling 2): FULL GRID = 30 seeds x 5 arms per
  CATALOG v2 (no reduction). Rationale: zero-variance pilot is not grounds to
  cut scope — the grid's value is confirming the declared envelope at scale +
  full reproducibility evidence; user instruction "start phase 10 / document
  all results" covers the catalog scope (December precedent: A0 pre-approved
  the full grid). Decision by: A0-session agent (this session), 19:57Z.
- Launch: detached `e3` (setsid nohup, no internal timeout; resume-safe via
  sealed-cell manifest; flock held for the grid's lifetime).

### Open cross-check item (recorded 20:0xZ, awaiting full grid)
- December corrected sp×ll profile: setup latency p50 2.43 s (~2x the qk
  arms' 1.19-1.20 s), utilization mean 0.565. Campaign 1-R pilot: ALL arms
  p50 1.086-1.133 s, sp×ll util 0.732 — the ~2x sp×ll latency signature did
  NOT reproduce. December's sp×ll gen-2 re-run happened immediately after
  the 23:06Z machine restart (cold ONOS/adapter state plausible); 1-R pilot
  ran warm. NOT concluded: the 30-seed grid will decide (if p50 stays ~1.1 s
  across 30 seeds, December's 2.43 s was a post-restart artifact; record as
  such in RESULTS.md cross-check).

### Machine reboot 2026-12-28 (~20:41-20:56Z) — grid killed mid-cell
- Grid died during seed 1007 arm 4 (started 20:41:19Z): dir
  p10-e003-s1007-a9-shortest-path-least-loaded-20261228T204119Z left
  UNSEALED — preserved, never counted (protocol §4), re-runs with a new id.
- State at relaunch: 34/150 E3 identities sealed (15 pilot + 19 grid:
  seeds 1004-1006 complete + 1007 arms 0-2).
- Relaunch 20:57:08Z (PID detached, setsid nohup): preamble cold-starts
  (OVS modules reloaded post-reboot; doctor+up; adapter; reconcile +
  reset_live_state clears stranded rows from the killed cell).
- Reboot checkpoint committed: c7b4039.

### Machine reboot #2 2026-12-29 (~03:31-11:5xZ) — grid killed mid-cell (final stretch)
- Grid ran UNINTERRUPTED 02:21-03:31Z (log continuity verified, no HALT),
  then the machine rebooted during seed 1030 arm 2 (started 03:31:34Z, never
  ended). Killed dir p10-e003-s1030-a9-qot-aware-k-least-loaded-20261229T033134Z
  has NO manifest/.sealed/SHA256SUMS (killed pre-finalize) — preserved
  unsealed, never counted, identity re-runs with a new id.
- State at assessment (11:55Z): E3 147/150 sealed (seeds 1001-1029 complete +
  s1030 arms 0-1); total sealed identities 152 (E0x3 + E1 + E2 + E3x147);
  NO duplicate identities (uniq -d empty).
- Remaining: s1030 arm 2 (re-run) + arms 3, 4 = 3 cells (~7 min post-preamble).
- Resumed as a background shell (completion-notified) instead of detached+
  watcher; run-store durability identical if the session dies.
- 2026-12-29T12:32:11Z | e3 | git 00dbf06 | catalog fab31d2fdba340c9 | exit 0 | log evidence/phase10-r/logs/e3-20261229T115959Z.log | sealed_cells=155

### E3 full grid COMPLETE — 2026-12-29T12:32:11Z, 150/150 sealed, rc=0
- Final 3 cells (s1030 arms 2-4, re-run after reboot #2 killed arm 2 at
  03:31:34Z) all rc=0; grid done 12:32:11Z via resume shell (no HALT anywhere).
- Verification: 150 sealed identities, 0 duplicates (uniq -d), 0 missing
  (full seed x arm completeness loop), exactly 150 sealed dirs (the 2 killed
  pre-finalize dirs remain unsealed/preserved).
- Campaign rollup launched: e3_blocking.py over the 150 sealed dirs ->
  evidence/phase10-r/analysis/e3/ (Wilson-pooled blocking, latency
  percentiles, utilization — December analysis/e3-r2 methodology).
- E4 launched (5 seeds) concurrently — rollup is read-only, no stack conflict.

### E3 cross-check vs December CORRECTED baseline (analysis-JSON authority)
Source of truth for December = its analysis JSONs (evidence/phase10/analysis/e3-r2/),
NOT the CAMPAIGN-REPORT table. **[CORRECTION C1, 2026-12-29: the original note
here claimed the report has a "util column" that disagrees with December's JSON
(0.612/0.743); that is FALSE — December's E3 tables are 5-column blocking
tables with no util column, and 0.612/0.743 are misattributed sp|ll/sp|ff
run entries in utilization.json. F-1R.5(a) retracted.]**
**[F-1R.7 (2026-12-29): BOTH this E3 cross-check and the grid above are
physically VACUOUS — the driver never enforced hold times (absolute-vs-relative
clock bug), true concurrency was 1, so "0/1500 blocked" reproduces
December's equally-void 0/1500 exactly. "EXACT reproduction" here = a void
measurement reproducing another void measurement. See FINDINGS.md F-1R.7.]**
- BLOCKING: EXACT reproduction — 0/1500 every arm, every category, 7500/7500
  measured requests, carried A6=180.0 / A9=270.0 x4. (December headline holds.)
- LATENCY (submit->active, W4 serialization included):
  * structural pattern reproduces: least_loaded arms ~+0.5 s over first_fit
    arms in BOTH campaigns (Dec qk 1.70 vs ff 1.19; 1R qk 1.88 vs ff 1.39).
  * uniform +0.18 s shift on 4/5 arms vs December (1R ff ~1.38 vs Dec ~1.20;
    qk|ll 1.88 vs 1.70) — host-timing property of the restarted environment,
    recorded not explained away (W4 lab property; controller responsiveness).
  * December sp|ll OUTLIERS (lat 2.44 s, util 0.565) DID NOT reproduce:
    1R sp|ll = 1.89 s / 0.650, matching qk|ll (1.88/0.650). December's
    sp-specific excess was campaign-specific, not structural to the arm.
- UTILIZATION (time-weighted, per-run mean): 4/5 arms within +-0.026
  (A6 0.570/0.571; qk|ff 0.734/0.723; qk|ll 0.676/0.650; sp|ff 0.734/0.721);
  sp|ll differs +0.085 (December's low-util outlier absent, see above).
- E3 rollup artifacts: evidence/phase10-r/analysis/e3/ (5 artifacts +
  provenance sidecars; RUNS=150, unknown-category findings=0).

### Reproducibility spot-checks (2026-12-29 ~12:45Z, read-only, no stack use)
- e3_blocking.py re-derivation over 2 sealed dirs (s1030 qk|ll re-run cell +
  s1001 A6 cell): per-run values IDENTICAL to the 150-dir rollup -> PASS.
- RunStore.verify_dir on the 3 reboot-rerun cells (s1030 arms 2-4): True x3
  (SHA256SUMS intact).
- Killed dir s1030-qk-ll-033134Z: verify_dir False "SHA256SUMS missing" —
  correct (pre-finalize kill, preserved unsealed, never counted).
- E3 rollup provenance: 5 sidecars pinning per-input sha256 (sealed-dir-alone
  reproduction, A7).
- 2026-12-29T12:41:51Z | HALT-FAIL E4 seed=1 | git 00dbf06 | catalog fab31d2fdba340c9 | exit 1 | log evidence/phase10-r/logs/e4-20261229T123628Z.log | sealed_cells=155

### E4 seed 1 FAILED (rc=1, HALT) — root-caused F-1R.6, tooling fix applied, re-run pending
- 12:38:36Z START seed 1 -> 12:39:43Z rc=1. FAILED dir preserved:
  p10-e004-s1-20261229T123836Z (manifest status FAILED, SHA256SUMS intact).
- Root cause (FINDINGS.md F-1R.6): stranded E1 service row re-activated by
  preamble reconcile (12:36:30Z) survived reset_live_state (which released
  only reservation-holders); gate counted reservations only -> restore
  snapshot had TWO active services at 191.35 THz -> duplicate frequency_hz
  contract violation -> RESTORE_FAILED. December E4 unaffected (pre-dates
  the reboot-wipe + reconcile-re-activation history).
- Fix (tooling, not experiment behavior): reset_live_state releases stranded
  service rows via documented release CLI + reports services_remaining;
  helper gate HALTs unless reservations==0 AND services==0. Regression test
  TestResetLiveState added; suite 49/49 OK. bash -n OK.
- E4 re-runs from seed 1 (FAILED dir never counted; sealed_cells.py counts
  PASSED only). Re-run records fixed git SHA; failed run's header records
  pre-fix SHA. Both preserved.
- 2026-12-29T12:50:04Z | status | git 4e25230 | catalog fab31d2fdba340c9 | exit 0 | log evidence/phase10-r/logs/status-20261229T124345Z.log | sealed_cells=155
- 2026-12-29T12:52:13Z | status | git 4e25230 | catalog fab31d2fdba340c9 | exit 0 | log evidence/phase10-r/logs/status-20261229T124345Z.log | sealed_cells=155

### Cross-check targets (December authority artifacts, verified present)
- E4: evidence/phase10/analysis/e4/restoration-summary.json — success_rate
  1.0 (5/5), total_ms_median 38050.989; distribution: detection median
  500.389 ms, computation 0.124 ms, interruption_probe 612.485 ms.
- E6: evidence/phase11/bundle/derived/g11-e6/cross-model-residuals.csv —
  baseline/via-r2/bidirectional/QPSK-32GBd-RX: osnr_residual -5.620437 dB,
  gsnr_residual -5.074682 dB (gnpy 21.9056/21.7243; mn 27.526/26.799).
  Report table and JSON AGREE for E6 (contrast F-1R.5 E3 table). December E6
  run dirs absent from evidence/runs (gitignored) but preserved payload-only
  in the Phase-11 bundle incl. canonical p10-e006-s1-20261219T181958Z.
- E4 re-run launched 12:5xZ (PID 50359): fixed reset must release the
  stranded E1 b1 service row (only active/degraded row; 0 live reservations)
  and pass BOTH gates. FAILED seed-1 dir preserved untouched.
- FIX VERIFIED LIVE (12:52Z): active/degraded service rows = 0 after the
  re-run preamble; stranded E1 b1 row released via documented CLI; new
  preamble (e4-20261229T125227Z.log) passed BOTH gates (reservations +
  services); seed 1 re-run starting on clean store.
- 2026-12-29T13:13:21Z | e4 | git f843230 | catalog fab31d2fdba340c9 | exit 0 | log evidence/phase10-r/logs/e4-20261229T125227Z.log | sealed_cells=160

### E4 COMPLETE — 2026-12-29T13:13:21Z, 5/5 PASSED, rc=0
- Seed 1 re-run (post-F-1R.6 fix) PASSED; seeds 2-5 PASSED. 6 e004 dirs:
  5 PASSED (canonical s1-s5) + preserved FAILED s1 (123836Z, F-1R.6).
- Rollup (e4_restoration.py over the 5 PASSED dirs): success_rate 1.0,
  total_ms_median 38056.703. December cross-check EXACT: success 1.0 and
  median 38050.989 both reproduce (delta +5.714 ms, inside +-100 ms probe
  quantization). provisioning (dominant ~37.45 s) delta +1.093 ms; detection
  delta -0.048 ms; interruption_probe delta +103 ms (~1 quantization step,
  edge-timing artifact — total/provisioning match, not a real delay).
  path_stretch null both campaigns (driver does not report; never fabricated).
- Artifacts: evidence/phase10-r/analysis/e4/ (3 + sidecars).
- E6 launched 13:16Z (PID 72265) — model consistency & sensitivity, ~1.5 h.
- 2026-12-29T13:24:43Z | e6 | git f843230 | catalog fab31d2fdba340c9 | exit 0 | log evidence/phase10-r/logs/e6-20261229T131733Z.log | sealed_cells=161
- 2026-12-29T13:35:15Z | preflight | git 473e0f0 | catalog fab31d2fdba340c9 | exit 0 | log evidence/phase10-r/logs/preflight-20261229T133259Z.log | sealed_cells=161
- 2026-12-29T13:37:31Z | preflight | git 473e0f0 | catalog fab31d2fdba340c9 | exit 0 | log evidence/phase10-r/logs/preflight-20261229T133259Z.log | sealed_cells=161

### E6 COMPLETE + cross-check — 2026-12-29T13:24:43Z, sealed PASSED, rc=0
- Run p10-e006-s1-20261229T131953Z. NOT hollow (F-10.6 guard): mn monitors
  bit-identical to Dec (osnr 27.526 / gosnr 26.799); GNPy 60 evals, canonical
  baseline/via-r2/QPSK-32GBd-RX bit-identical to Dec. 18 s wall = warm start +
  deterministic compute (Dec ~1.5 h spanned the F-10.6 fix lineage).
- Cross-model residual (canonical matched pair): OSNR -5.620437 dB, gSNR
  -5.074682 dB — EXACT vs Dec bundle CSV (also 1 data row). Unmatched
  structure identical: 11 gnpy-only + 1 gnpy-excluded (count 48), key-for-key.
- Sensitivity (fiber_loss +0.1dB/km L-R2-R4): 1-R 30 pairs vs Dec 27; all 27
  common pairs match EXACTLY (0 value diffs); +3 1-R-only via-r2 QPSK-32GBd
  (non-RX) pairs, valid deltas (osnr ~ -1.269, gsnr ~ -1.247..-1.251). Coverage
  SUPERSET — consistent with the E2 non-RX deviation (Dec excluded, 1-R
  completes). Sensitivity direction physical (+loss lowers OSNR/gSNR ~1.25 dB).
- Reproducibility within 1-R: run's own derived/ artifacts byte-identical to
  analysis/e6/ rollup (all 3). Provenance sidecars pin input sha256 both.
- Artifacts: evidence/phase10-r/analysis/e6/ (3 + 3 sidecars; MATCHED 1,
  unmatched 12, RC=0).

## FINAL ACCEPTANCE — Campaign 1-R (Phase 10 / gate G10)

> **CORRECTIONS (independent verification A5, 2026-12-29; see FINDINGS.md
> "Corrections"):** (C1) F-1R.5(a) retracted — December's report has no E3 util
> column. (C2) December's E1/E2 run dirs were NOT absent — the Phase-11 bundle
> carries them (commit `cf5e4e4`, ancestor of this branch); the "absent"
> statements elsewhere are corrected there. (C3) preserved-killed count is 2,
> not 3. (C4 / **F-1R.7**) the E3 blocking headline is physically **VACUOUS** in
> both campaigns (hold times never enforced; absolute-vs-relative clock bug;
> true concurrency 1); a fixed-driver E3 re-run (Campaign 1-R2 / E3-R2) is
> commissioned. Every other experiment's numerical results stand.
> **(C5 / F-1R.8, 2026-12-29): the fixed-driver E3-R2 re-run is BLOCKED** — its
> pilot HALTed on the first cell with a pre-existing QoT `active_spectrum`
> limitation (real spectrum concurrency on the reference-diamond's disjoint
> routes produces two active services at the same frequency, which the QoT
> worker's flat frequency-keyed model + contract duplicate-check cannot
> represent). The F-1R.7 driver fix is correct and stands; ADR-004 is raised for
> the QoT-subsystem decision. No E3-R2 cells are produced until ADR-004 resolves.

Scope: fresh full re-execution of the optical campaign in the re-qualified
host (Dec raw run dirs not in `evidence/runs/`; the Phase-11 bundle preserves
them — Corrections C2). Authority: PROTOCOL.md rev 2 + CATALOG.yaml
v2 (catalog sha256 prefix fab31d2fdba340c9, in every helper log header).

| item | status | evidence |
|---|---|---|
| E0 baseline & repeatability (s1-s3) | SEALED PASSED x3; physics byte-equal across seeds | RESULTS.md E0; Dec AGREES |
| E1 impairment-aware routing | SEALED PASSED; layer a + 8 dB reproduce; b2 Dec anomaly absent | RESULTS.md E1; F-1R.1/F-1R.2 |
| E2 QoT / RX margins | SEALED PASSED; RX margins byte-identical; non-RX completes | RESULTS.md E2; F-1R.3/F-1R.4 |
| E3 blocking grid (30 seeds x 5 arms) | SEALED PASSED 150/150; all arms 0/1500 (Dec CORRECTED exact) — **physically VACUOUS (F-1R.7): holds never enforced, concurrency 1, 0-blocked structural**; fixed-driver E3-R2 commissioned | RESULTS.md E3; F-1R.7; FINDINGS C4 |
| E4 fiber cut & restoration | SEALED PASSED 5/5; median 38056.7 ms (Dec 38051.0, delta 5.7 ms) | RESULTS.md E4; F-1R.6 |
| E6 cross-model & sensitivity | SEALED PASSED; residual EXACT; sensitivity superset | RESULTS.md E6 |
| E5 / E7 | OUT of scope per CATALOG | CATALOG.yaml |
| December cross-check | every stable CORRECTED headline reproduces; no headline contradicted (E3 reproduced-but-void, F-1R.7) | RESULTS.md cross-check summary |
| Reproducibility | RUNBOOK + helper + run_campaign; integrity + reanalysis spot-checks PASS | RESULTS.md reproducibility statement |
| Findings register | F-1R.1-F-1R.7 recorded; F-1R.6 fixed (f843230); F-1R.7 (E3 hold-truncation) fix + E3-R2 re-run in progress | FINDINGS.md |
| Protected baselines | topology-v1 / reference-diamond / GNPy pin preserved; DB never wiped | (no changes to those paths) |
| Campaign suite | 49/49 OK (incl. TestResetLiveState F-1R.6 regression); E3-hold regression added with the F-1R.7 fix | experiments/campaign/tests |
| Helper re-test | help + status + preflight all exit 0; single-file logging; services gate | preflight-20261229T133259Z.log |

Sealed-cell total: 161 PASSED identities (E0x3 + E1 + E2 + E3x150 + E4x5 +
E6x1). Preserved non-counted: **2** reboot-killed E3 pre-finalize dirs
(unsealed) [C3: was "3" — the E4 seed-1 dir is sealed-FAILED, not killed] +
1 E4 seed-1 FAILED dir (F-1R.6). Environment survived 2 machine reboots +
1 in-cell HALT with zero evidence loss.

Analytical vs simulated: all QoT physics is GNPy pinned 3.0.1 (identity-verified
worker); E6 mn side + all live provisioning are Mininet-Optical/OpenFlow
emulation — simulated, not measured hardware. Course/exam numbers are
course-exercise inputs, never normative ITU-T claims. Unsupported simulation
mappings reported explicitly, never fabricated.
- 2026-12-29T19:23:29Z | preflight | git 1f33ab2 | catalog fab31d2fdba340c9 | exit 0 | log evidence/phase10-r/logs/preflight-20261229T190650Z.log | sealed_cells=161
- 2026-12-29T19:25:54Z | preflight | git 1f33ab2 | catalog fab31d2fdba340c9 | exit 0 | log evidence/phase10-r/logs/preflight-20261229T190650Z.log | sealed_cells=161
