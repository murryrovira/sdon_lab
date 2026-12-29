# ADR-004: QoT `active_spectrum` multi-service concurrency (DRAFT — for review)

- Status: **Draft** (raised by A0; blocks the Campaign 1-R2 / E3-R2 re-run;
  requires QoT-subsystem sign-off before any contract change)
- Date: 2026-12-29
- Author: A0 (lead architect/integrator), from Campaign 1-R2 / E3-R2 pilot
  evidence (FINDINGS.md F-1R.8)
- Scope: how the orchestrator represents MULTIPLE simultaneously-active services
  in the QoT request's `active_spectrum`, and whether the current flat
  frequency-keyed model + duplicate-frequency contract check is acceptable for
  experiments that produce real spectrum concurrency (E3).
- Related: ADR-002 §1.4 (active_spectrum design), `qot/contract.py`,
  `qot/worker.py`, `orchestrator/store.py` (`consistent_snapshot` /
  `active_services_snapshot`), `experiments/campaign/PROTOCOL.md` E3.

## 1. The problem (observed, not hypothetical)

The Campaign 1-R2 / E3-R2 pilot (fixed driver, holds enforced — F-1R.7) HALTed
on its first cell with:

```
SystematicQoTError: active_spectrum[1]: frequency_hz 191350000000000.0 duplicated
```

Evidence (the run's own `qot_evaluations` / `services` / `reservations` rows):

- The reference-diamond has **disjoint routes that reuse the same slot**. Two
  services were simultaneously ACTIVE on disjoint link sets but the SAME
  `center_frequency_hz` (slot 1 = 191.35 THz):
  - `a000`: reservations on `L-R1-R2` + `L-R2-R4`, slot 1, active.
  - `a001`: reservations on `L-R1-R3` + `L-R3-R4`, slot 1, active (briefly).
- The link-level allocator (`first_fit_slot` → `store.is_slot_free_on_links`)
  **correctly** allows this: the two services share NO link, so there is no
  spectrum conflict. This is physically valid spectrum reuse.
- But the QoT request's `active_spectrum` is a **flat list of active services
  keyed only by frequency** (`store.active_services_snapshot` /
  `consistent_snapshot`: one entry per active service, `frequency_hz` = the
  service's center frequency). Two active services at 191.35 THz → two entries
  with the same frequency → the contract's duplicate-frequency check
  (`qot/contract.py:216-226`) rejects the request → every candidate's QoT
  evaluation raises → the TASK-A5-004 hard guard converts the burst into a HALT.

The worker's own model is frequency-keyed (`qot/worker.py:364-373`:
`spectrum: dict[float, Carrier]`, one carrier per frequency), so the contract
check mirrors a **real limitation of the propagated-spectrum model**, not an
arbitrary rule: the worker cannot represent two carriers at one frequency.

## 2. Why this was never exercised before

The duplicate-frequency path requires **≥2 simultaneously-active services
sharing a frequency**. Every prior experiment ran with ≤1 concurrent active
service, or released everything before the next QoT call:

- E1 / E2 / E4 ended with **0 active services** (all released); their QoT calls
  saw ≤1 active channel.
- E3 (December Campaign 1 and Campaign 1-R) was the **vacuous concurrency=1**
  campaign — F-1R.7 showed the driver never enforced holds, so true spectrum
  concurrency was 1 and the active_spectrum never had two same-frequency
  entries.
- No unit/integration test exercises 2 concurrent services in `active_spectrum`
  (grep across `qot/tests/`, `orchestrator/tests/`: none).

The F-1R.7 fix (enforce holds → real concurrency) is the **first** thing to make
two same-frequency services coexist, so it unmasked this pre-existing
limitation. It is **not** a defect in the F-1R.7 driver fix (which correctly
enforces holds and is regression-tested); the driver fix is working as intended.
The limitation is in the QoT subsystem's spectrum model + the E3 experiment's
interaction with the reference-diamond topology.

## 3. Options (each changes the QoT contract or E3's physical meaning)

| # | option | changes | cost-if-wrong |
|---|--------|---------|---------------|
| a | Scope `active_spectrum` **per-link / per-route**: the QoT request for a candidate path carries only the active services whose reservations overlap that path's links. | `store.consistent_snapshot` + `qot_client.build_request` + contract semantics | Most physically faithful (crosstalk is per-link), but changes the snapshot-hash semantics (ADR-002 §14.2) and the worker's propagation domain; needs careful re-derivation of the golden QoT values. |
| b | Model **multi-carrier-per-frequency** in the worker (a list of carriers per frequency, summed NLI). | `qot/worker.py` spectrum model + contract | Matches real DWDM same-frequency reuse across disjoint links, but is a substantial worker change and may exceed what GNPy 3.0.1's propagation model supports (needs a spike). |
| c | **Restrict E3** to a topology/scenario where concurrent services cannot share a frequency (e.g. a single-route scenario, or a grid where the load never forces slot reuse on disjoint routes). | E3 experiment design / CATALOG | Cheapest, but changes what E3 measures (it would no longer exercise the routing×spectrum grid's spectrum-reuse behaviour) — weakens the experiment's stated question. |
| d | **Declare the single-frequency-active assumption explicit** and re-scope E3 to a declared-load regime that stays within it (document the limitation, run E3 only where it holds). | PROTOCOL/CATALOG documentation + E3 scope | Honest and minimal, but concedes E3 cannot measure same-frequency spectrum reuse; acceptable only if E3's question is re-read accordingly. |

## 4. Recommendation (for review — NOT a decision)

**Do not change the QoT contract silently.** The physically-faithful long-term
fix is **(a) per-link/per-route active_spectrum** (crosstalk is a per-link
phenomenon; two services on disjoint links at the same frequency do not
interfere). But (a) changes snapshot-hash semantics and the golden QoT values,
so it needs an independent re-derivation (the `independent-verification`
reviewer) before landing — it cannot be a quick edit.

**(b)** is the most complete but likely exceeds GNPy 3.0.1's propagation model
and needs a spike first. **(c)/(d)** are experiment-scope concessions that
weakens E3's question and should be a last resort.

**Interim disposition (what A0 has done):** the E3-R2 launch is **STOPPED** at
the §6.1 pilot gate. The vacuous 1-R E3 cells stay sealed and untouched; the
unsealed E3-R2 pilot dir is preserved as evidence. The F-1R.7 driver fix +
regression test stand (correct and tested). No E3-R2 cells are produced until
this ADR is resolved. This keeps the record honest: E3-R2 is **BLOCKED**, not
silently skipped or force-run against a contract it violates.

## 5. Acceptance for resolving this ADR

- A chosen option (a/b/c/d) with a written rationale.
- If (a) or (b): a failing test first (2 concurrent same-frequency services on
  disjoint links must produce a valid QoT evaluation, not a contract rejection),
  then the implementation, then an independent re-derivation of the affected
  golden QoT values.
- If (c) or (d): an updated E3 question/scope in CATALOG/PROTOCOL + a finding
  recording the concession.
- Only then may the E3-R2 grid be re-attempted.