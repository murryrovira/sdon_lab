#!/usr/bin/env bash
# run-phase10.sh — Phase 10 campaign helper (Campaign 1-R, 2026-12-28).
#
# Per-experiment entry points on top of experiments/campaign/run_campaign.py
# (the protocol's single-command-per-run contract, PROTOCOL.md §7, is
# unchanged — this script only adds: boot-recovery preamble, resume-by-sealed-
# manifest, an flock so two drivers can never race the one host stack, and
# reproducibility capture into evidence/phase10-r/).
#
# USAGE:
#   scripts/run-phase10.sh preflight        # recovery preamble only (no runs)
#   scripts/run-phase10.sh status           # sealed-cell inventory (read-only)
#   scripts/run-phase10.sh e0 [seeds...]    # E0 baseline & repeatability (default: 1 2 3)
#   scripts/run-phase10.sh e1               # E1 impairment-aware routing
#   scripts/run-phase10.sh e2               # E2 modulation adaptation
#   scripts/run-phase10.sh e3-pilot         # E3 pilot: seeds 1001-1003 x 5 arms
#   scripts/run-phase10.sh e3               # E3 full: seeds 1001-1030 x 5 arms (resume-aware)
#   scripts/run-phase10.sh e4 [seeds...]    # E4 fiber cut & restoration (default: 1..5)
#   scripts/run-phase10.sh e6               # E6 model consistency & sensitivity
#   scripts/run-phase10.sh all              # E0-E3-pilot in protocol order, then
#                                           # STOPS: §6.1 variance review is due
#                                           # before 'e3' (full grid), then 'e4', 'e6'
#
# Every run cell seals independently through the run-store (manifest-
# authoritative resume via evidence/phase10/console/sealed_cells.py): safe to
# kill at any moment; killed mid-cell dirs are preserved UNSEALED and re-run
# with a new run id. HALT-ON-FAILURE: an infra failure needs root-cause.
# See experiments/campaign/RUNBOOK.md for the full operating procedure.
set -u
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"

LOGDIR="$REPO/evidence/phase10-r/logs"
LEDGER="$REPO/evidence/phase10-r/LEDGER.md"
LOCK="$REPO/runtime/phase10-driver.lock"
mkdir -p "$LOGDIR" "$(dirname "$LOCK")"

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
# Parse the subcommand BEFORE the log path is computed, so the header and the
# run share ONE log file (was: header -> run-*.log, body -> <cmd>-*.log).
CMD="${1:-help}"; shift || true
LOG="$LOGDIR/${CMD}-${STAMP}.log"

log() { echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*" | tee -a "$LOG"; }

# ------------------------------------------------------------ reproducibility --
# Identity of the code + catalog this process runs against (recorded in every
# log header; per-cell provenance is sealed by the run-store itself).
GIT_SHA="$(git rev-parse HEAD 2>/dev/null || echo unknown)"
CATALOG_SHA="$(sha256sum experiments/campaign/CATALOG.yaml 2>/dev/null | cut -c1-16 || echo unknown)"
log "=== run-phase10.sh ${CMD:-?} $* ==="
log "git=$GIT_SHA catalog_sha256=$CATALOG_SHA host=$(hostname) utc_start=$(date -u +%FT%TZ)"

ledger_done() {  # ledger_done <rc> <desc>
  local sealed
  sealed="$(python3 evidence/phase10/console/sealed_cells.py 2>/dev/null | grep -c . || true)"
  printf -- '- %s | %s | git %s | catalog %s | exit %s | log %s | sealed_cells=%s\n' \
    "$(date -u +%FT%TZ)" "$1" "${GIT_SHA:0:7}" "$CATALOG_SHA" "$2" "${LOG#"$REPO/"}" "$sealed" \
    >> "$LEDGER"
}

# ---------------------------------------------------------------- preamble --
# Boot recovery — adapted from evidence/phase10/console/campaign1-driver.sh
# (December Campaign 1; survived 7 window kills + a ~38 h stop).
wait_healthy() {  # $1 = max seconds; the 5 compose services Up+healthy
  local secs=$1 t=0 n
  while [ "$t" -lt "$secs" ]; do
    # -F "(healthy)": plain "healthy" ALSO matches "(unhealthy)" — that
    # substring bug false-passed this gate with ONOS down (window-3 HALT
    # root cause; 4 healthy + 1 unhealthy counted as 5).
    n=$(docker ps --filter "name=sdon-lab-" --format '{{.Status}}' | grep -cF "(healthy)" || true)
    [ "$n" -ge 5 ] && return 0
    sleep 10
    t=$((t + 10))
  done
  return 1
}

stack_running() {  # all 5 compose service containers running (any health)
  local n
  n=$(docker ps --format '{{.Names}}' \
      | grep -cE "^sdon-lab-(onos|optical-emulator|gnpy|prometheus|grafana)" || true)
  [ "$n" -ge 5 ]
}

onos_healthy() {  # the real gate: authenticated REST answers
  curl -fsS -m 5 -u onos:rocks http://127.0.0.1:8181/onos/v1/applications >/dev/null 2>&1
}

recover_reset_up() {  # documented recovery (labctl DIAG): fresh ONOS volume
  log "recovery: labctl reset + up (killed containers corrupt the karaf/atomix volume; a plain restart does NOT fix — verified 2x)"
  ./scripts/labctl reset >>"$LOG" 2>&1
  # Documented adapter teardown: graceful stop + orphaned bridge/veth sweep.
  # Raw `docker rm` SIGKILLs the adapter — mininet veths leak into the root
  # netns and the next `adapter up` collides (RTNETLINK File exists).
  ./scripts/labctl adapter down >>"$LOG" 2>&1 || true
  ./scripts/labctl up >>"$LOG" 2>&1 || true  # wait_healthy below is the gate
  wait_healthy 300 || { log "HALT: stack unhealthy after reset+up"; exit 1; }
}

adapter_up() {  # idempotent: skip when already healthy
  if curl -fsS -m 5 http://127.0.0.1:8090/api/v1/health >/dev/null 2>&1; then
    log "adapter already healthy — skip up"
    return 0
  fi
  ./scripts/labctl adapter up >>"$LOG" 2>&1 \
    || log "WARN: adapter up failed — run preconditions will catch it"
}

preamble() {
  log "== boot recovery preamble =="
  bash scripts/host/load-ovs-kernel-modules.sh >>"$LOG" 2>&1 \
    || { log "HALT: OVS kernel module load failed"; exit 1; }
  if stack_running && onos_healthy; then
    # Warm start: doctor's port-free checks are the COLD-start gate (they fail
    # against the lab's own running stack by design).
    log "warm start: stack up, ONOS responsive — cold-start doctor + up skipped"
  elif stack_running; then
    # Containers present but ONOS dead (post-kill volume corruption). Skip the
    # doomed `up` (~9 min healthcheck exhaustion) and go straight to recovery.
    log "stack present but ONOS unresponsive — known post-kill volume corruption"
    recover_reset_up
  else
    # Cold start (machine rebooted: containers gone, ports free).
    ./scripts/labctl doctor >>"$LOG" 2>&1 \
      || { log "HALT: labctl doctor failed — host not qualified this window"; exit 1; }
    if ! ./scripts/labctl up >>"$LOG" 2>&1; then
      recover_reset_up
    elif ! wait_healthy 60; then
      recover_reset_up
    fi
  fi
  adapter_up
  # Release stranded ledger state. Two documented paths, in order:
  #  1. cli.py reconcile (§7.6) — the ONLY path for orphan reservations whose
  #     request died mid-flight (`cli release` returns rc=1 "no service row"
  #     on reservation-only rows; December FINDINGS.md F-10.3).
  #  2. reset_live_state (runner's tested release-all + clear failed marks +
  #     verify zero live). HALT unless zero live rows remain — stranded
  #     reservations risk spectrum conflicts inside runs.
  log "reconciling ledger (§7.6 restart reconciliation)"
  python3 orchestrator/cli.py reconcile >>"$LOG" 2>&1 \
    || log "WARN: reconcile reported errors — reset_live_state verifies end state"
  log "releasing stranded ledger state (reset_live_state)"
  local rel live
  rel=$(python3 -c "
import json, sys
sys.path.insert(0, 'experiments/campaign')
import run_campaign as rc
print(json.dumps(rc.reset_live_state()))" 2>>"$LOG") \
    || { log "HALT: reset_live_state failed — cannot verify ledger is clear"; exit 1; }
  live=$(printf '%s' "$rel" | python3 -c "import sys, json; print(json.load(sys.stdin)['live_remaining'])" 2>/dev/null) \
    || { log "HALT: cannot parse reset_live_state output"; exit 1; }
  [ "$live" = "0" ] || { log "HALT: $live stranded reservations remain after release+reconcile — root-cause before runs"; exit 1; }
  svc=$(printf '%s' "$rel" | python3 -c "import sys, json; print(json.load(sys.stdin)['services_remaining'])" 2>/dev/null) \
    || { log "HALT: cannot parse reset_live_state services_remaining"; exit 1; }
  [ "$svc" = "0" ] || { log "HALT: $svc active/degraded service rows remain after reset — stranded-service poisoning risk (F-1R.6); root-cause before runs"; exit 1; }
  log "== preamble done =="
}

# ------------------------------------------------------------------- runs ---
DONE_CELLS=""
refresh_done() {
  DONE_CELLS="$(python3 evidence/phase10/console/sealed_cells.py 2>>"$LOG")" \
    || { log "HALT: sealed-cell scan failed"; exit 1; }
}

run_one() {
  local desc="$1"; shift
  log "START $desc :: run_campaign.py $*"
  python3 experiments/campaign/run_campaign.py "$@" >>"$LOG" 2>&1
  local rc=$?
  log "END   rc=$rc $desc"
  if [ $rc -ne 0 ]; then
    log "HALT: $desc exited rc=$rc — root-cause before continuing (PROTOCOL.md §4/§9)"
    ledger_done "HALT-FAIL $desc" "$rc"
    exit $rc
  fi
  refresh_done
}

run_cell() {  # run_cell <key> <desc> <runner args...>
  local key="$1" desc="$2"; shift 2
  if printf '%s\n' "$DONE_CELLS" | grep -Fxq "$key"; then
    log "SKIP (sealed): $desc"
    return 0
  fi
  run_one "$desc" "$@"
}

# E3 arms (CATALOG v2): A=6 declared reference cell + A=9 full 4-cell grid.
E3_ARM_KEYS=(
  "6 qot_aware_k first_fit"
  "9 qot_aware_k first_fit"
  "9 qot_aware_k least_loaded"
  "9 shortest_path first_fit"
  "9 shortest_path least_loaded"
)
E3_ARM_ARGS=(
  "--level 6"
  "--level 9 --routing qot_aware_k --spectrum first_fit"
  "--level 9 --routing qot_aware_k --spectrum least_loaded"
  "--level 9 --routing shortest_path --spectrum first_fit"
  "--level 9 --routing shortest_path --spectrum least_loaded"
)

exp_e0() { local s; for s in "$@"; do run_cell "e000 $s" "E0 seed=$s" --catalog EXP-P10-000 --seed "$s"; done; }
exp_e1() { run_cell "e001 1" "E1" --catalog EXP-P10-001 --seed 1; }
exp_e2() { run_cell "e002 1" "E2" --catalog EXP-P10-002 --seed 1; }
exp_e4() { local s; for s in "$@"; do run_cell "e004 $s" "E4 seed=$s" --catalog EXP-P10-004 --seed "$s"; done; }
exp_e6() { run_cell "e006 1" "E6" --catalog EXP-P10-006 --seed 1; }

exp_e3_pilot() {
  local s i
  for s in 1001 1002 1003; do
    for i in 0 1 2 3 4; do
      # shellcheck disable=SC2086
      run_cell "e003 $s ${E3_ARM_KEYS[$i]}" "E3-pilot seed=$s arm=$i" \
        --catalog EXP-P10-003 --seed "$s" ${E3_ARM_ARGS[$i]}
    done
  done
}

exp_e3_full() {
  local s i
  for s in $(seq 1001 1030); do
    for i in 0 1 2 3 4; do
      # shellcheck disable=SC2086
      run_cell "e003 $s ${E3_ARM_KEYS[$i]}" "E3-full seed=$s arm=$i" \
        --catalog EXP-P10-003 --seed "$s" ${E3_ARM_ARGS[$i]}
    done
  done
}

do_status() {
  log "== sealed-cell inventory =="
  python3 evidence/phase10/console/sealed_cells.py | tee -a "$LOG" | sort | uniq -c | sort -rn | head
  local n
  n="$(python3 evidence/phase10/console/sealed_cells.py | grep -c . || true)"
  log "sealed cells: $n / 161 expected (E0x3 + E1 + E2 + E3x150 + E4x5 + E6)"
}

# ------------------------------------------------------------------- main ----
# CMD/LOG parsed at the top (header + body share one log file).

# One host stack, one driver at a time (PROTOCOL.md §10 rule 1: no parallel
# experiments — the stack is shared). Non-blocking: the second driver exits
# instead of queueing behind a stale lock holder.
exec 9>"$LOCK"
flock -n 9 || { echo "HALT: another run-phase10 driver holds $LOCK — wait for it (kill it only if you know its cell is unsealed; killed mid-cell dirs are preserved and re-run)"; exit 1; }

case "$CMD" in
  help|-h|--help)
    awk 'NR>1 && /^set -u/{exit} NR>1{sub(/^# ?/,""); print}' "${BASH_SOURCE[0]}"
    ;;
  preflight)
    preamble
    log "PREFLIGHT OK"
    ledger_done "preflight" 0
    ;;
  status)
    do_status
    ledger_done "status" 0
    ;;
  e0)
    preamble; refresh_done
    if [ $# -gt 0 ]; then exp_e0 "$@"; else exp_e0 1 2 3; fi
    ;;
  e1)   preamble; refresh_done; exp_e1 ;;
  e2)   preamble; refresh_done; exp_e2 ;;
  e4)
    preamble; refresh_done
    if [ $# -gt 0 ]; then exp_e4 "$@"; else exp_e4 1 2 3 4 5; fi
    ;;
  e6)   preamble; refresh_done; exp_e6 ;;
  e3-pilot) preamble; refresh_done; exp_e3_pilot ;;
  e3)
    # §6.1 pilot-first: the full grid refuses to start until the pilot seeds
    # (1001-1003 x 5 arms) are sealed. December lesson F-A7-4: review pilot
    # variance + red flags BEFORE the grid — this gate makes that mechanical.
    preamble; refresh_done
    for s in 1001 1002 1003; do
      for i in 0 1 2 3 4; do
        printf '%s\n' "$DONE_CELLS" | grep -Fxq "e003 $s ${E3_ARM_KEYS[$i]}" \
          || { log "HALT: E3 pilot cell missing (seed=$s arm=${E3_ARM_KEYS[$i]}) — run 'e3-pilot' and complete the §6.1 variance review first"; exit 1; }
      done
    done
    exp_e3_full ;;
  all)
    # Protocol order (December driver). STOPS after the E3 pilot by design:
    # §6.1 requires a variance review before the full grid, which is an act,
    # not a flag. After the review: run 'e3', then 'e4', then 'e6'.
    preamble; refresh_done
    exp_e0 1 2 3
    exp_e1
    exp_e2
    exp_e3_pilot
    log ">>> E3 pilot sealed — §6.1 variance review is DUE before the full grid."
    log ">>> After the review: scripts/run-phase10.sh e3 && scripts/run-phase10.sh e4 && scripts/run-phase10.sh e6"
    ;;
  *)
    log "HALT: unknown subcommand '$CMD' — try 'help'"
    exit 2
    ;;
esac

ledger_done "$CMD" 0
log "=== done: $CMD ==="
