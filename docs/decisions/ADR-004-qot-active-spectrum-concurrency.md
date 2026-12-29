# ADR-004: QoT `active_spectrum` multi-service concurrency

- Status: **Option (a) CHOSEN (user decision, 2026-12-29), IMPLEMENTED, and
  INDEPENDENTLY VERIFIED (§5 satisfied)** — per-link/per-route
  `active_spectrum` scoping landed in `orchestrator/store.py`
  (`active_spectrum_for_links`) + `orchestrator/admission.py` (`_select`), with
  regression tests `orchestrator/tests/test_active_spectrum_scoping.py`.
  Independent verification (TASK-LE-IV-ADR004,
  `evidence/phase10-r2/independent-verification/REPORT.md`) re-derived the
  scoping semantics and the F-1R.8 outcome matrix from first principles and
  confirmed **no golden QoT value is affected**: the sealed vacuous-1R grid's
  snapshot hashes all represent the phantom E1-b1 service (its reservations
  were non-live during the grid), and the worker overwrites the phantom at the
  identical frequency key, so sealed physics values stand (MEDIUM-1 caveat
  below). **E3-R2 re-attempt is APPROVED** (operational conditions only:
  operator lock; preserve pilot HALT evidence; cite sealed cells with the
  MEDIUM-1 caveat). (Was: Draft raised by A0, blocking the Campaign 1-R2 /
  E3-R2 re-run; required QoT-subsystem sign-off before any contract change.)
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

## 6. Decision record + implementation (2026-12-29)

**Decision.** The user selected **option (a)** (scope `active_spectrum`
per-link / per-route) over (b) and (c)/(d). Rationale: crosstalk is a per-link
phenomenon — two services on disjoint fibres do not interfere — so a candidate's
`active_spectrum` should carry only the active services sharing that candidate's
links. Physically faithful; needs no GNPy worker change.

**Implemented.** `orchestrator/store.py` gains `Store.active_spectrum_for_links
(links)` (active/degraded services whose reservations overlap `links`; identical
field set + `tx_power_dbm=0.0` default to `active_services_snapshot`; a co-link
service is kept, a disjoint one excluded). `orchestrator/admission.py` `_select`
computes `cand_spectrum = store.active_spectrum_for_links(cand.links)` per
candidate and passes it to `build_request` + the evaluation snapshot hash; the
now-unused global `consistent_snapshot` read in `_run_steps` step 2 is removed.
**The QoT contract / worker are UNCHANGED** — the worker already recomputes the
snapshot hash over whatever `active_spectrum` it receives (ADR-002 §14.2
consistency preserved). Regression tests:
`orchestrator/tests/test_active_spectrum_scoping.py` (3).

**Residual limitations (documented, not hidden).**
1. A candidate traversing BOTH of two disjoint same-frequency routes (e.g. the
   3-span R1-R2-R3-R4 when R2- and R3-route services are both active at slot 1)
   still sees two same-frequency entries; the worker's frequency-keyed model
   cannot represent them, so THAT candidate's `build_request` raises the
   duplicate check. It does NOT block the request — the 2-span candidates
   evaluate cleanly and the request is provisioned. Residual limit of the
   worker's flat-spectrum model (option (b) territory), out of scope for (a).
2. `orchestrator/restoration.py` (~:240) still builds its QoT request from the
   GLOBAL `consistent_snapshot` spectrum. Restoration (§7.6) is not exercised by
   E3, so this does not affect E3-R2; flagged as a follow-up if restoration is
   ever run under real spectrum concurrency.
3. `orchestrator/cli.py` `cmd_probe` passes an EMPTY spectrum — unaffected.
4. **MEDIUM-1 (independent verification, TASK-LE-IV-ADR004):** the sealed
   vacuous-1R grid's recorded snapshot hashes all represent the phantom E1-b1
   service (event ledger + `reset-state.json` + unique-index + 21,076 same-slot
   E3 reservations prove its reservations were non-live during the grid). The
   worker overwrites the phantom at the identical frequency key
   (`qot/worker.py:393-394`), extraction uses `freqs.index(freq)` (`:438`), and
   `candidate_idx` is raw-only (`:549-556`) ⇒ **sealed physics values are
   unaffected**; only the provenance hash would differ under option (a). Any
   future citation of those hashes must carry this caveat plus the F-1R.7
   vacuity caveat. Sealed evidence untouched.

**Post-review fixes (same verification round):** LOW-1 — `active_spectrum_for_links`
now fails fast (`ValueError`) on an empty link set instead of silently returning
the duplicate-prone global snapshot (dead in practice; all CandidatePaths have
>=2 links; regression test added). LOW-2 — `_select` comment corrected (the
scoped spectrum is re-read per mode iteration; value identical). Both covered by
`orchestrator/tests/test_active_spectrum_scoping.py` (4 tests).

**Still pending (§5).** Independent re-derivation of the affected golden QoT
values (independent-verification) before E3-R2 is re-attempted. The E3-R2 re-run
additionally requires clearing the orphaned services left by the first (failed)
pilot in the shared orchestrator DB.