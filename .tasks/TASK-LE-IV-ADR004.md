# TASK-LE-IV-ADR004 — Independent verification of ADR-004 option (a)

- Status: COMPLETED (2026-12-29) — all sections A–E PASS; §5 verdict: E3-R2
  re-attempt APPROVED; findings MEDIUM-1/LOW-1/LOW-2 resolved (see ADR-004 §6)
- Owner: A0 (lead architect/integrator); verifier role is independent (A5-style)
- Date: 2026-12-29
- Subject: commit `4d29629` (ADR-004 option (a): per-link/per-route QoT
  `active_spectrum` scoping; fixes F-1R.8) on branch `phase10-campaign-execution`.
- Prerequisites: F-1R.7 fix (`1f33ab2`), F-1R.8 root-cause record (`2a007e2`),
  orphaned pilot state cleaned via documented `reset_live_state()` (see
  `evidence/phase10-r2/STATUS.md` Resolution section).
- Writable paths (verifier): `evidence/phase10-r2/independent-verification/**`
  ONLY. Repo otherwise READ-ONLY. No implementation edits, no weakened golden
  assertions, no sealed-evidence edits, no DB writes (read-only queries only).
- Authoritative requirements: ADR-004 §1–§6; `evidence/phase10-r/FINDINGS.md`
  F-1R.8; ADR-002 §1.4 + §14.2; `qot/contract.py` duplicate-frequency check;
  `qot/worker.py` spectrum model; `experiments/campaign/PROTOCOL.md` E3.
- Frozen interfaces (must NOT change): `Store.active_spectrum_for_links(links)`,
  `_select` per-candidate `cand_spectrum`, QoT contract (`build_request` /
  `evaluate`), worker HTTP API.
- Required checks: independent derivation of scoping semantics; F-1R.8 scenario
  outcome matrix; adversarial edge cases (co-link different slot, degraded,
  released, empty links); §5 golden re-derivation (are the 150 sealed 1-R E3
  cells affected by option (a)?); test runs (scoping 3, integration 8,
  campaign 53); optional end-to-end vs live worker over HTTP.
- Acceptance: every independently derived expectation matches the
  implementation; any divergence recorded as a finding with severity; §5
  re-derivation concludes whether E3-R2 may be re-attempted.
- Evidence destination: `evidence/phase10-r2/independent-verification/`
  (REPORT.md + verify script + outputs/, mirroring `phase10-r` conventions).
- Handoff: per-claim verdicts, commands + exit codes, findings with severity,
  assumptions, unresolved issues. A0 integrates only after review.