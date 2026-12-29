#!/usr/bin/env bash
# run-e3-r2.sh — Campaign 1-R2 / E3-R2: fixed-driver re-run of the E3 blocking
# grid (F-1R.7). The 1-R E3 cells are physically vacuous (hold times never
# enforced; absolute-vs-relative monotonic clock bug; true concurrency 1; "0/1500
# blocked" structurally guaranteed — FINDINGS.md F-1R.7). This re-runs the SAME
# 30 seeds x 5 arms with the FIXED driver (run_campaign.py hold_expiry_abs /
# release_expired, commit 1f33ab2) so holds are enforced, true spectrum
# concurrency is realised, and the 8-slot ceiling is actually exercised.
#
# This is a NEW MEASUREMENT, not a reproduction of December or 1-R: with holds
# enforced the result may legitimately show non-zero blocking (the whole point).
#
# EVIDENCE SEPARATION: writes to its OWN run-store root (evidence/phase10-r2/runs)
# so Campaign 1-R's evidence/runs/ (150 sealed vacuous E3 cells + everything
# else) stays pristine and untouched. Each cell is ONE run_campaign.py e3
# invocation (PROTOCOL.md §10 single-command-per-run); killed mid-cell dirs are
# preserved unsealed and re-run with a new run id (resume by sealed identity).
#
# Usage:
#   scripts/run-e3-r2.sh preflight   # boot recovery only (no cells)
#   scripts/run-e3-r2.sh pilot       # seeds 1001-1003 x 5 arms (15 cells) + §6.1 review gate
#   scripts/run-e3-r2.sh full        # 30 seeds x 5 arms (150 cells); requires pilot sealed
#   scripts/run-e3-r2.sh status      # sealed-cell inventory for this root
#
# Authority: experiments/campaign/PROTOCOL.md rev 2 + CATALOG.yaml v2.
set -u
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"

ROOT="evidence/phase10-r2/runs"          # SEPARATE run-store (1-R untouched)
LOGDIR="$REPO/evidence/phase10-r2/logs"
LEDGER="$REPO/evidence/phase10-r2/LEDGER.md"
LOCK="$REPO/runtime/phase10-driver.lock" # SAME lock: one host stack, one driver
mkdir -p "$LOGDIR" "$(dirname "$LOCK")" "$ROOT"

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
CMD="${1:-help}"; shift || true
LOG="$LOGDIR/${CMD}-${STAMP}.log"

log() { echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*" | tee -a "$LOG"; }

GIT_SHA="$(git rev-parse HEAD 2>/dev/null || echo unknown)"
CATALOG_SHA="$(sha256sum experiments/campaign/CATALOG.yaml 2>/dev/null | cut -c1-16 || echo unknown)"
log "=== run-e3-r2.sh ${CMD:-?} $* (Campaign 1-R2 / E3-R2, F-1R.7 fixed driver) ==="
log "git=$GIT_SHA catalog_sha256=$CATALOG_SHA root=$ROOT host=$(hostname) utc_start=$(date -u +%FT%TZ)"

ledger_done() {
  local sealed rc
  sealed="$(python3 evidence/phase10/console/sealed_cells.py --root "$ROOT" 2>/dev/null | grep -c . || true)"
  printf -- '- %s | %s | git %s | catalog %s | exit %s | log %s | sealed_cells=%s\n' \
    "$(date -u +%FT%TZ)" "$1" "${GIT_SHA:0:7}" "$CATALOG_SHA" "$2" "${LOG#"$REPO/"}" "$sealed" \
    >> "$LEDGER"
}

# ---- preamble: reuse the 1-R helper's boot recovery (same stack) ----
wait_healthy() {
  local secs=$1 t=0 n
  while [ "$t" -lt "$secs" ]; do
    n=$(docker ps --filter "name=sdon-lab-" --format '{{.Status}}' | grep -cF "(healthy)" || true)
    [ "$n" -ge 5 ] && return 0
    sleep 10; t=$((t + 10))
  done
  return 1
}
stack_running() {
  local n
  n=$(docker ps --format '{{.Names}}' | grep -cE "^sdon-lab-(onos|optical-emulator|gnpy|prometheus|grafana)" || true)
  [ "$n" -ge 5 ]
}
onos_healthy() { curl -fsS -m 5 -u onos:rocks http://127.0.0.1:8181/onos/v1/applications >/dev/null 2>&1; }
recover_reset_up() {
  log "recovery: labctl reset + up"
  ./scripts/labctl reset >>"$LOG" 2>&1
  ./scripts/labctl adapter down >>"$LOG" 2>&1 || true
  ./scripts/labctl up >>"$LOG" 2>&1 || true
  wait_healthy 300 || { log "HALT: stack unhealthy after reset+up"; exit 1; }
}
adapter_up() {
  if curl -fsS -m 5 http://127.0.0.1:8090/api/v1/health >/dev/null 2>&1; then
    log "adapter already healthy — skip up"; return 0
  fi
  ./scripts/labctl adapter up >>"$LOG" 2>&1 || log "WARN: adapter up failed"
}
preamble() {
  log "== boot recovery preamble =="
  bash scripts/host/load-ovs-kernel-modules.sh >>"$LOG" 2>&1 \
    || { log "HALT: OVS kernel module load failed"; exit 1; }
  if stack_running && onos_healthy; then
    log "warm start: stack up, ONOS responsive"
  elif stack_running; then
    log "stack present but ONOS unresponsive — recovery"
    recover_reset_up
  else
    log "cold start"
    ./scripts/labctl doctor >>"$LOG" 2>&1 || { log "HALT: doctor failed"; exit 1; }
    if ! ./scripts/labctl up >>"$LOG" 2>&1; then recover_reset_up
    elif ! wait_healthy 60; then recover_reset_up; fi
  fi
  adapter_up
  log "reconciling ledger (§7.6)"
  python3 orchestrator/cli.py reconcile >>"$LOG" 2>&1 || log "WARN: reconcile errors"
  log "releasing stranded ledger state (reset_live_state)"
  python3 - <<'PY' >>"$LOG" 2>&1 || { log "HALT: reset_live_state failed"; exit 1; }
import sys; sys.path.insert(0, "experiments/campaign")
import run_campaign as rc
rc.reset_live_state()
PY
  log "== preamble done =="
}

# ---- arms (identical to 1-R E3_ARM_ARGS; A6 = level 6 reference) ----
E3_ARM_KEYS=("6 qot_aware_k first_fit" "9 qot_aware_k first_fit" "9 qot_aware_k least_loaded" "9 shortest_path first_fit" "9 shortest_path least_loaded")
E3_ARM_ARGS=("--level 6" "--level 9 --routing qot_aware_k --spectrum first_fit" "--level 9 --routing qot_aware_k --spectrum least_loaded" "--level 9 --routing shortest_path --spectrum first_fit" "--level 9 --routing shortest_path --spectrum least_loaded")

# sealed identity for THIS root (timestamp-independent; resume-safe)
DONE_CELLS=""
refresh_done() {
  DONE_CELLS="$(python3 evidence/phase10/console/sealed_cells.py --root "$ROOT" 2>>"$LOG")" \
    || { log "HALT: sealed-cell scan failed"; exit 1; }
}
run_one() {
  local desc="$1"; shift
  log "START $desc :: run_campaign.py $*"
  python3 experiments/campaign/run_campaign.py "$@" --root "$ROOT" >>"$LOG" 2>&1
  local rc=$?
  log "END   rc=$rc $desc"
  if [ $rc -ne 0 ]; then
    log "HALT: $desc exited rc=$rc — root-cause before continuing (PROTOCOL §4/§9)"
    ledger_done "HALT-FAIL $desc" "$rc"; exit $rc
  fi
  refresh_done
}
run_cell() {
  local key="$1" desc="$2"; shift 2
  if printf '%s\n' "$DONE_CELLS" | grep -Fxq "$key"; then
    log "SKIP (sealed): $desc"; return 0
  fi
  run_one "$desc" "$@"
}

exp_pilot() {
  local s i
  for s in 1001 1002 1003; do
    for i in 0 1 2 3 4; do
      # shellcheck disable=SC2086
      run_cell "e003 $s ${E3_ARM_KEYS[$i]}" "E3-R2-pilot seed=$s arm=$i" \
        --catalog EXP-P10-003 --seed "$s" ${E3_ARM_ARGS[$i]}
    done
  done
}
exp_full() {
  local s i
  for s in $(seq 1001 1030); do
    for i in 0 1 2 3 4; do
      # shellcheck disable=SC2086
      run_cell "e003 $s ${E3_ARM_KEYS[$i]}" "E3-R2-full seed=$s arm=$i" \
        --catalog EXP-P10-003 --seed "$s" ${E3_ARM_ARGS[$i]}
    done
  done
}
do_status() {
  log "== E3-R2 sealed-cell inventory =="
  python3 evidence/phase10/console/sealed_cells.py --root "$ROOT" | tee -a "$LOG" | sort | uniq -c | sort -rn | head
  local n; n="$(python3 evidence/phase10/console/sealed_cells.py --root "$ROOT" | grep -c . || true)"
  log "E3-R2 sealed cells: $n / 150 expected (30 seeds x 5 arms)"
}

exec 9>"$LOCK"
flock -n 9 || { echo "HALT: another run-phase10/e3-r2 driver holds $LOCK"; exit 1; }

case "$CMD" in
  help|-h|--help)
    awk 'NR>1 && /^set -u/{exit} NR>1{sub(/^# ?/,""); print}' "${BASH_SOURCE[0]}" ;;
  preflight) preamble; log "PREFLIGHT OK"; ledger_done "preflight" 0 ;;
  status)   do_status; ledger_done "status" 0 ;;
  pilot)    preamble; refresh_done; exp_pilot; log "E3-R2 pilot complete (15 cells) — §6.1 variance review due before 'full'"; ledger_done "pilot" 0 ;;
  full)
    # §6.1 pilot-first gate: refuse the grid until the 15 pilot cells are sealed.
    preamble; refresh_done
    for s in 1001 1002 1003; do
      for i in 0 1 2 3 4; do
        printf '%s\n' "$DONE_CELLS" | grep -Fxq "e003 $s ${E3_ARM_KEYS[$i]}" \
          || { log "HALT: E3-R2 pilot cell missing (seed=$s arm=${E3_ARM_KEYS[$i]}) — run 'pilot' + §6.1 review first"; exit 1; }
      done
    done
    exp_full; log "E3-R2 full grid complete (150 cells)"; ledger_done "full" 0 ;;
  *) echo "unknown command: $CMD (help|preflight|status|pilot|full)"; exit 2 ;;
esac