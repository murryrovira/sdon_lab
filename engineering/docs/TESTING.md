# TESTING.md — How to run the engineering suites, layout, tolerances, blocked tests

## 1. One-command offline runner

```bash
export PATH="/tmp/opencode/le-venv/bin:$PATH"   # CPython 3.12.16, pytest 9.2.0, PyYAML 6.0.5
cd /workspaces/sdon_lab
./engineering/tests/run_all.sh
```

`run_all.sh` (A5, TASK-LE-007) runs every engineering suite, prints per-suite
exit codes and parsed pass/fail/skip/xfail/error totals, and **never counts
skipped or xfailed tests as passed**; XPASS (unexpected pass of a strict xfail)
is treated as FAIL. Requires **no Docker daemon, no simulator images, no running
lab stack, no network**. It works from any directory (resolves the repo root
from its own location). `PYTHON_BIN` overrides the interpreter.

**Latest recorded run (A6, gate G8 documentation pass):**

```text
UTC start:  2026-12-28T16:23:16Z      UTC end: 2026-12-28T16:23:34Z
catalog 41 · unit 130 · golden 67 · properties 88 · scenarios 37 · cli 42 ·
integration/adapters 43 (+2 skipped)
TOTAL: 448 passed, 0 failed, 2 skipped, 0 xfailed, 0 errors — OVERALL EXIT CODE: 0
```

The two skips are the environment-blocked Docker probes (§4). Historical runs
are preserved unedited in `engineering/evidence/implementation/` (LE-007
campaign recorded 445 passed + 3 strict XFAILs before the F-LE007-01/02
remediation; the remediation evidence records 448 after).

## 2. Suite layout

| Suite dir | Owner | Concern | Count (2026-12-28) |
|---|---|---|---|
| `tests/catalog/` | A1 | schema/profile/scenario validation, loader, resolver, provenance, extensibility keystone, negative fixtures | 41 |
| `tests/unit/` | A2 | pure math: budget, dispersion, PMD, reach, compensation, repeaters, results, units, import independence | 130 |
| `tests/golden/` | A5 | golden course/exam assertions against the independently derived fixture | 67 |
| `tests/properties/` | A5 | deterministic invariant sweeps (plan §9.4, 11 invariants) + reproducibility (plan §9.8) | 88 |
| `tests/scenarios/` | A5 | route/topology graphs, splitter cascades, mixed fibers, negatives, adapter denials | 37 |
| `tests/cli/` | A3 | real `labctl linkcalc` subprocess tests: every subcommand, exit codes, no-forbidden-imports | 42 |
| `tests/integration/adapters/` | A4 | capability adapters: verdicts, `CapabilityDenied`, manifest hashes, import independence (+ 2 environment-blocked Docker probes) | 43 (+2 skip) |

House conventions (CONTRACTS §11): pytest, one suite dir per concern;
`conftest.py` inserts the repo root into `sys.path`; NO network in tests; no
new third-party dependencies (stdlib + PyYAML 6 only — `jsonschema` is NOT
available and must not be required); negative tests assert the frozen error
CLASS + rule-class prefix; golden fixtures are A5-owned under
`tests/fixtures/golden/`, derived independently from plan §8 Phase 4 text +
plan §5 formulas — never copied from implementation output.

Golden fixture tooling: `python3 engineering/tests/fixtures/golden/derive_golden.py`
(stdlib-only re-derivation + fixture self-check; exit 0 = fixture agrees with
the independent re-derivation; recorded PASS in the LE-007 campaign).

## 3. Tolerance policy (frozen, CONTRACTS §11)

- **Pure arithmetic** substitutions on exact decimal inputs: relative
  tolerance **1e-9** (float noise only). Any implementation rounding before
  comparison fails — that is intended (rounding is presentation-only).
- **Values the plan states with "≈" or 1–3 decimals**: the fixture stores the
  full-precision derived value; the plan's rounded figure is recorded as
  `plan_stated` with a rounding-mode note; MATCH is judged in `DERIVATION.md`,
  not by widening the fixture tolerance. Default for ≈-marked course roundings:
  0.05 absolute where stated per case.
- **Exact counts / strings / booleans / statuses / declared echoes**: abs 0.0 /
  exact equality (`golden-test-report.txt` header).
- **No tolerance is ever widened to make a run green** (A5 rule); any
  expected-value change requires source citation, rationale and A0 approval.

## 4. BLOCKED tests — exact environment reasons (never represented as passing)

Recorded in `LE-007-system-test-campaign.md` §4 and
`simulator-integration-report.md` §2; re-confirmed by the 2026-12-28 run above:

1. `tests/integration/adapters/test_adapter_docker_probe.py:79` — SKIPPED:
   `image sdon-lab/gnpy:local not present on this host — gnpy runtime probe
   blocked (environment reason; the capability evidence is MANIFEST-driven and
   does not require the image)`.
2. `tests/integration/adapters/test_adapter_docker_probe.py:106` — SKIPPED:
   `image sdon-lab/optical-emulator:local not present on this host — emulator
   probe blocked (environment reason)`.
3. `qot/tests` — BLOCKED (pytest exit 4):
   `qot/worker.py:54: from gnpy.core import elements` →
   `ModuleNotFoundError: No module named 'gnpy'`. The QoT suite belongs inside
   the pinned image, which is absent. (Not an engineering-suite test.)
4. `orchestrator/tests/test_integration.py` (8 tests) — BLOCKED:
   `integration precondition FAILED: adapter not reachable at
   http://127.0.0.1:8090/api/v1 ([Errno 111] Connection refused)`. 44 unit
   tests in that suite PASS.
5. `adapters/onos/phase5_suite.sh`, `orchestrator/tests/phase7_suite.sh` —
   BLOCKED (pre-existing, baseline Addendum A0-1): require the live compose
   stack/adapter/QoT worker; zero Docker images available.

Environment drift (recorded, not hidden): the host `python3` binary was absent
at session start; A0 installed CPython 3.12.16 via `uv` into
`/tmp/opencode/le-venv` (pytest 9.2.0, PyYAML 6.0.5) outside the repository
(baseline was Python 3.12.3 / pytest 7.4.4 / PyYAML 6.0.1). All suites were
re-verified green under the new interpreter (LE-007). Docker daemon runs with
zero images; `gnpy` / `mininet_optical` / `docker` / `jsonschema` are not
importable.

## 5. Regression gate (protected lab unchanged)

From the repo root (all verified in the LE-007 campaign, re-run as needed):

```bash
./scripts/labctl topology validate topology/reference-diamond.yaml   # PASS, exit 0
python3 -m pytest topology-tests -q                                   # 43 passed
./observability/tests.sh                                              # PHASE9 TESTS: PASS
./experiments/tests.sh                                                # TESTS: PASS
sha256sum -c engineering/evidence/implementation/baseline-hashes.txt  # 19/20 OK; only
   # scripts/labctl differs — the authorized additive LE-005 linkcalc case
```
