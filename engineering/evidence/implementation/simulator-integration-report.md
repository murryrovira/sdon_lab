# LE-007 — Simulator integration & capability evidence report

- **UTC captured:** 2026-12-28T16:06:40Z
- **Repository / HEAD:** `/workspaces/sdon_lab` · `09e0eddc292f0887de9292da94e14a83a1279f89`
- **Runtime:** Python 3.12.16, pytest 9.2.0, PyYAML 6.0.5 (`/tmp/opencode/le-venv/bin`)
- **Environment:** Docker daemon running with **ZERO images** (`docker images` → empty list); baseline listed `sdon-lab/gnpy:local` (`0fd483473bbd`) and `sdon-lab/optical-emulator:local` (`98a09763fdf1`). `gnpy` and `mininet_optical` are **not importable** on the host.

## 1. Headline ruling (honest, no simulation claimed)

**No delivered engineering scenario has a supported GNPy 3.0.1 or Mininet-Optical 7ba048f mapping.** Per A4's frozen matrix `engineering/evidence/implementation/simulator-capability-matrix.json`, all **26/26 reports** (`12 scenarios × referenced fiber profiles × 2 adapters`) have `verdict: "unsupported"` and `suitability: "neither"`, each with non-empty `reasons`. `CapabilityAdapter.require_mapping()` therefore raises `CapabilityDenied` for **every** delivered scenario/profile/adapter combination — nothing is coerced to SSMF, C-band or a coherent receiver.

**No simulation was executed.** No GNPy QoT run, no Mininet-Optical emulation, no Docker container and no `qot/tests` collection succeeded in this campaign. Analytical results are a separate evidence class from simulator capability reports (plan §12.5): analytical JSON/Markdown carries no simulator labels, and capability reports carry no analytical result fields.

## 2. Environment-blocked simulator tests (BLOCKED, NOT passed)

| Command | Exit | Status | Exact reason |
|---|---|---|---|
| `python3 -m pytest engineering/tests/integration/adapters -q -rs` | 0 | **43 PASS, 2 SKIPPED (BLOCKED)** | `test_adapter_docker_probe.py:79`: `image sdon-lab/gnpy:local not present on this host — gnpy runtime probe blocked (environment reason; the capability evidence is MANIFEST-driven and does not require the image)`; `:106`: `image sdon-lab/optical-emulator:local not present on this host — emulator probe blocked (environment reason)` |
| `python3 -m pytest qot/tests -q` | 4 | **BLOCKED** | `qot/worker.py:54: from gnpy.core import elements` → `ModuleNotFoundError: No module named 'gnpy'`; QoT suite belongs inside the pinned image, which is absent |
| `python3 -m pytest orchestrator/tests -q` | 1 | **44 PASS, 8 ERRORS (BLOCKED)** | `test_integration.py` setup: `integration precondition FAILED: adapter not reachable at http://127.0.0.1:8090/api/v1 ([Errno 111] Connection refused)` |
| `adapters/onos/phase5_suite.sh`, `orchestrator/tests/phase7_suite.sh` | n/a | **BLOCKED** | Require live compose stack, ONOS adapter and QoT worker; stack cannot start with zero Docker images |

Skipped and blocked checks are **explicitly NOT counted as passing**. `run_all.sh` prints their exact skip reasons and never includes them in the passed total.

## 3. Fail-closed capability checks actually executed (PASS, offline)

```
$ python3 -m pytest engineering/tests/scenarios/test_graph_negatives.py -q -k "adapters or o_band or matrix"
3 passed in 0.80s    EXIT=0   (3-test subset of the 34-test scenarios suite)
```

Exact assertions executed in `engineering/tests/scenarios/test_graph_negatives.py` (LE-007-owned, independent of A4's own 43-test suite):
- For all 12 delivered scenarios × all referenced fiber profiles × both adapters: `assess()` returns `verdict == "unsupported"`, `suitability == "neither"`, non-empty `reasons`; `require_mapping(report)` raises `CapabilityDenied` carrying the denying report; message contains `"mapping denied"`.
- O-band ruling: `exam-b-10g-g652b-1310` / `course-g652b-1310` → `band_supported: false`, reasons include verbatim `"no proven O-band model path in the pinned GNPy 3.0.1 set"`.
- Frozen matrix artifact `engineering/evidence/implementation/simulator-capability-matrix.json` equals `build_capability_matrix()` byte-for-byte (deterministic, timestamp-free), has 26 reports, all `unsupported` / `neither`, all reasons non-empty, and contains no simulation-execution claim.
- A4's own suite (`engineering/tests/integration/adapters`): 43 passed, 2 skipped (environment reasons above), exit 0 — covers O-band ruling, `CapabilityDenied` on forced mapping, C-band never silently supported, evidence hashes vs pinned `models/gnpy/MANIFEST.json`, verdict aggregation, data-driven extensibility, import independence, no identity-literal branches, and pinned baseline hashes.

## 4. Material mismatches driving denial (A4 matrix, data-driven)

1. **Route/topology:** the only delivered simulator run-path artifacts are the reference-diamond ROADM graphs (`topology/generated/gnpy/reference-diamond.network.json`, `topology/generated/mininet-optical/reference-diamond-graph.json`); nodes `R1..R4` vs engineering scenario nodes (`TX`, `RX`, `S1`, ...). No scenario→simulator mapping is delivered.
2. **Attenuation / spectral properties:** pinned GNPy `eqpt_config.json` Fiber varieties expose `dispersion`, `effective_area`, `pmd_coef` only — no attenuation field; Mininet-Optical span model is upstream-fixed SMF (`D = 16.7 ps/(nm·km)`, no per-span attenuation or tunable dispersion). Never substituted for course profiles.
3. **Receiver model:** pinned GNPy transceivers are coherent OSNR/QPSK/QAM16 modes only (no APD/direct-detection receiver); Mininet-Optical terminals expose `operation_power` (launch W) only, with no sensitivity/BER/QoT model.
4. **Splitters & 3R:** no splitter section in GNPy `eqpt_config.json`; no splitter primitive in the delivered emulator artifact; idealized `regenerator-3r-idealized` is an analytical planning abstraction (`resets_impairments: [chromatic_dispersion]`), not a calibrated regenerator. PMD `ps/√km` has no validated mapping to GNPy's single fixed SI `pmd_coef` (`1.265e-15`) and is dropped, never coerced.

## 5. Verification conclusion for G7

- **PASS (offline capability & fail-closed rejection):** 43/43 runnable adapter tests + 3 independent negative/matrix tests; 26/26 `CapabilityDenied`.
- **BLOCKED (true simulator execution / runtime version probe):** 2 Docker-probe skips, `qot/tests` (no `gnpy`), orchestrator integration (no live adapter), stack-dependent suites (zero Docker images).
- **No critical/high open simulator-mapping defect.** Denials are fail-closed, provenance-backed against pinned manifest/artifact hashes, and never claim a simulation ran. A future `supported` verdict requires a separately reviewed model-set extension (plan §6.2), not adapter code.
