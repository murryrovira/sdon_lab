# SIMULATOR-CAPABILITY.md — Capability matrix summary (honest status: nothing supported, nothing executed)

Source of record: `engineering/evidence/implementation/simulator-capability-matrix.json`
(A4, TASK-LE-006; schema_version 1; deterministic, timestamp-free; re-verified
byte-for-byte by A5 in `LE-007-system-test-campaign.md` §3). Narrative:
`engineering/evidence/implementation/simulator-integration-report.md` and
`LE-006-simulator-capabilities.md`. This document summarises them; where they
disagree, the evidence files win.

## 1. Headline ruling

**No delivered engineering scenario has a supported GNPy 3.0.1 or
Mininet-Optical 7ba048f mapping.** The frozen matrix contains **26 reports**
(12 scenarios × referenced fiber profiles × 2 adapters):

| | supported | approximate | unsupported |
|---|---|---|---|
| GNPy 3.0.1 | 0 | 0 | **13** |
| Mininet-Optical 7ba048f | 0 | 0 | **13** |

Every report: `verdict: "unsupported"`, `suitability: "neither"`, non-empty
`reasons`. `CapabilityAdapter.require_mapping()` therefore raises
`CapabilityDenied` for **every** delivered scenario/profile/adapter combination
(verified: 26/26, `tests/scenarios/test_graph_negatives.py` + the 43-test
adapter suite). Nothing is coerced to SSMF, C-band or a coherent receiver.

**No simulation was executed.** No GNPy QoT run, no Mininet-Optical emulation,
no Docker container, no `qot/tests` collection succeeded in this campaign: the
Docker daemon runs with **zero images** (baseline listed two `sdon-lab` images),
and `gnpy` / `mininet_optical` are not importable on the host. Analytical
results are a separate evidence class from simulator capability reports
(plan §12.5): analytical JSON/Markdown carries no simulator labels, and
capability reports carry no analytical result fields.

## 2. Pinned targets (what the adapters would map onto)

| adapter | pin | evidence |
|---|---|---|
| GNPy | `3.0.1` (tag `v3.0.1`, commit `fd32bf5…`) | `models/gnpy/MANIFEST.json` (sha256 `a87caded…`), `models/gnpy/eqpt_config.json` (sha256 `7b2b6ee2…`) |
| Mininet-Optical | `7ba048f` (commit `7ba048f4…`, `.env.example` pin) | generated graph `topology/generated/mininet-optical/reference-diamond-graph.json` (sha256 `15c8572a…`), reference topology `topology/reference-diamond.yaml` (sha256 `f639873f…`) |

## 3. Why every mapping is denied (material mismatches, data-driven)

**GNPy (13 reports):**

1. **Band / O-band ruling:** 1300 nm (230.610 THz) and 1310 nm (228.849 THz)
   lie outside every pinned Transceiver window ([191.325–196.100] THz, C-band
   coherent modes). Verbatim reason on the G.652B@1310 report: *"no proven
   O-band model path in the pinned GNPy 3.0.1 set"* — G.652B@1310 stays
   `unsupported` until an O-band path is proven (plan §6.2, §11).
2. **Fiber properties:** pinned `eqpt_config.json` Fiber varieties expose
   `dispersion` / `effective_area` / `pmd_coef` only — **no attenuation
   field**; nearest-variety substitution is refused (e.g. course-g652b-1310
   D = 2.0 vs nearest NZDF D = 5.0, rel diff 0.6000 vs tolerance 0.02).
   SSMF/NZDF/LOF are never substituted for an exam fiber on name similarity.
3. **Route/topology:** the only pinned run path is the reference-diamond
   artifact (nodes R1..R4); scenario nodes (TX, RX, S1, J, …) are not within
   it. A separately generated topology artifact for a new route is permitted
   only via a reviewed model-set extension (plan §6.2).
4. **Receiver:** pinned transceivers are coherent OSNR-based QPSK/QAM16 modes
   only; no APD/direct-detection receiver exists — a coherent QoT result must
   never be described as a direct-detection receiver simulation.
5. **PMD:** profile `ps/√km` has no validated mapping to the pinned set's
   single fixed SI `pmd_coef` (1.265e-15) — **dropped, never coerced**.

**Mininet-Optical (13 reports):**

1. **Fiber:** the emulator's upstream-fixed SMF span model (D = 16.7
   ps/(nm·km), hardcoded, not tunable per span) does not represent any course
   profile; no per-span attenuation field exists.
2. **Band:** the only delivered artifact is the C-band reference diamond
   (1530–1565 nm); 1300/1310 nm scenarios are outside its scope.
3. **Route:** no scenario→emulator mapping exists in the pinned lab; scenario
   nodes are not in the reference-diamond graph.
4. **Receiver/QoT:** emulator terminals model launch power (`operation_power`,
   W) only — no sensitivity/BER/QoT model; the emulator has no QoT engine and
   must never be described as one.
5. **Splitters/3R:** no splitter primitive in the delivered artifact; PON
   splitter budgets stay analytical-only; the idealized `regenerator-3r` is an
   analytical planning abstraction, not a calibrated regenerator.

## 4. What analytical availability means here

Every one of the 12 scenarios remains **fully computable analytically**
(`labctl linkcalc …`, exit 0) regardless of simulator verdicts. Analytical
results never gain simulator labels, and simulator capability reports never
gain analytical result fields (plan §12.5). The G.652B@1310 case is the
standing example: analytical-only until an O-band path is proven.

## 5. What a future `supported` verdict would require

Per plan §6.2 and the adapter contract (CONTRACTS §9, fail-closed):

1. A **separately reviewed model-set extension** — not adapter code: e.g. a
   reviewed GNPy model-set addition with a proven O-band transceiver path, or
   an attenuation-capable fiber variety; a Mininet-Optical span model with
   tunable dispersion/attenuation, or a new reviewed artifact.
2. A generated topology artifact for the actual scenario route (never silent
   substitution of the reference diamond).
3. Receiver fidelity: an APD/direct-detection model for the exam-style
   receivers, or an explicit statement that the QoT result is coherent-only and
   not applicable.
4. Validated parameter mappings (PMD `ps/√km` → whatever unit the pinned model
   uses; splitter/3R semantics), each with its own fidelity note
   (`exact|approximate|dropped|unsupported`).
5. Independent tests proving the mapping (the adapter suite pattern: verdict
   aggregation, `CapabilityDenied` on forced mapping, evidence hashes vs the
   pinned manifest), plus runtime probes inside the pinned images — which
   remain **environment-blocked** here (zero Docker images; the two probe tests
   skip with exact reasons and are never counted as passing).

Until all of that exists, the honest statement is the one above: **analytics
work; simulators are capability-gated and currently deny everything; no
simulation has been run.**
