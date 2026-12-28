#!/usr/bin/env bash
# One-command OFFLINE engineering test runner (TASK-LE-007 / gate G7).
#
# Runs every engineering suite (catalog, unit, golden, properties, scenarios,
# cli, integration/adapters), prints per-suite exit codes and parsed
# pass/fail/skip/xfail/error totals, and NEVER counts skipped or xfailed tests
# as passed. Requires NO Docker daemon, NO simulator images, NO running lab
# stack and NO network access.
#
# Usage (from any directory): engineering/tests/run_all.sh
set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
cd "${REPO_ROOT}" || exit 1

PYTHON_BIN="${PYTHON_BIN:-python3}"
SUITES=(catalog unit golden properties scenarios cli integration/adapters)
WORK_DIR="$(mktemp -d "${TMPDIR:-/tmp}/le-runall.XXXXXX")"
trap 'rm -rf "${WORK_DIR}"' EXIT

UTC_START="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "=== LE-007 offline engineering test campaign ==="
echo "UTC start:        ${UTC_START}"
echo "Repository root:  ${REPO_ROOT}"
echo "Python:           $("${PYTHON_BIN}" --version 2>&1)"
echo "pytest:           $("${PYTHON_BIN}" -m pytest --version 2>&1)"
echo "Docker required:  NO  (adapter Docker probes skip with reason if images absent)"
echo ""

printf "%-26s %-6s %-8s %-8s %-8s %-8s %-8s %s\n" \
  "SUITE" "EXIT" "PASSED" "FAILED" "SKIPPED" "XFAILED" "ERRORS" "RESULT"
printf '%s\n' "----------------------------------------------------------------------------------------------------"

TOTAL_PASSED=0 TOTAL_FAILED=0 TOTAL_SKIPPED=0 TOTAL_XFAILED=0 TOTAL_XPASSED=0 TOTAL_ERRORS=0
OVERALL_EXIT=0

for suite in "${SUITES[@]}"; do
  log="${WORK_DIR}/${suite//\//_}.log"
  "${PYTHON_BIN}" -m pytest "engineering/tests/${suite}" -q -rsxX >"${log}" 2>&1
  rc=$?
  # Parse the final pytest summary line; absent counters default to 0.
  summary="$(grep -E '(passed|failed|skipped|xfailed|xpassed|error|no tests ran)' "${log}" | tail -n 1)"
  count() {
    local val
    val="$(printf '%s\n' "${summary}" | grep -oE "[0-9]+ ${1}s?" | tail -n 1 | awk '{print $1}')"
    printf '%s' "${val:-0}"
  }
  p="$(count passed)" f="$(count failed)" s="$(count skipped)"
  x="$(count xfailed)" xp="$(count xpassed)" e="$(count errors)"
  if [[ "${summary}" == *"no tests ran"* ]]; then p=0; fi
  TOTAL_PASSED=$((TOTAL_PASSED + p))
  TOTAL_FAILED=$((TOTAL_FAILED + f))
  TOTAL_SKIPPED=$((TOTAL_SKIPPED + s))
  TOTAL_XFAILED=$((TOTAL_XFAILED + x))
  TOTAL_XPASSED=$((TOTAL_XPASSED + xp))
  TOTAL_ERRORS=$((TOTAL_ERRORS + e))

  if [[ ${rc} -eq 0 && ${f} -eq 0 && ${e} -eq 0 && ${xp} -eq 0 ]]; then
    result="PASS"
    if [[ ${s} -gt 0 || ${x} -gt 0 ]]; then
      result="PASS (with skips/xfails; see notes)"
    fi
  else
    result="FAIL"
    OVERALL_EXIT=1
  fi
  printf "%-26s %-6s %-8s %-8s %-8s %-8s %-8s %s\n" \
    "${suite}" "${rc}" "${p}" "${f}" "${s}" "${x}" "${e}" "${result}"
done

printf '%s\n' "----------------------------------------------------------------------------------------------------"
printf "%-26s %-6s %-8s %-8s %-8s %-8s %-8s %s\n" \
  "TOTAL" "${OVERALL_EXIT}" "${TOTAL_PASSED}" "${TOTAL_FAILED}" \
  "${TOTAL_SKIPPED}" "${TOTAL_XFAILED}" "${TOTAL_ERRORS}" \
  "$([[ ${OVERALL_EXIT} -eq 0 ]] && echo PASS || echo FAIL)"
echo ""
echo "Notes:"
echo "  * SKIPPED tests are NOT counted as passed. Skip reasons (short test summary info):"
for suite in "${SUITES[@]}"; do
  log="${WORK_DIR}/${suite//\//_}.log"
  if grep -q '^SKIPPED ' "${log}"; then
    echo "    [${suite}]"
    grep '^SKIPPED ' "${log}" | sed 's/^/      /'
  fi
done
echo "  * XFAILED tests carry an explicit strict reason (known open defect); they are NOT passed."
if [[ ${TOTAL_XFAILED} -gt 0 ]]; then
  grep -h '^XFAIL ' "${WORK_DIR}"/*.log | sed 's/^/    /'
fi
echo "  * XPASS (unexpected pass of a strict xfail) is treated as FAIL."
echo ""
echo "UTC end: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "OVERALL EXIT CODE: ${OVERALL_EXIT}"
exit "${OVERALL_EXIT}"
