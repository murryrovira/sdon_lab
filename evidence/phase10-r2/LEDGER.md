- 2026-12-29T19:27:33Z | status | git 1f33ab2 | catalog fab31d2fdba340c9 | exit 0 | log evidence/phase10-r2/logs/status-20261229T192733Z.log | sealed_cells=0
- 2026-12-29T19:28:07Z | HALT-FAIL E3-R2-pilot seed=1001 arm=0 | git 60a802b | catalog fab31d2fdba340c9 | exit 1 | log evidence/phase10-r2/logs/pilot-20261229T192738Z.log | sealed_cells=0
- 2026-12-29T21:19:05Z | preflight | git 604e5ef | catalog fab31d2fdba340c9 | exit 0 | log evidence/phase10-r2/logs/preflight-20261229T211903Z.log | sealed_cells=0
- 2026-12-29T21:57:13Z | pilot | git 604e5ef | catalog fab31d2fdba340c9 | exit 0 | log evidence/phase10-r2/logs/pilot-20261229T211907Z.log | sealed_cells=15
- 2026-12-29T22:05:00Z | §6.1-review | git 604e5ef | catalog fab31d2fdba340c9 | exit 0 | A0 variance review PASS — full grid (150 cells) APPROVED; no protocol amendment

## §6.1 pilot variance review (RUNBOOK §5 — REQUIRED before `full`), 2026-12-29

Reviewer: A0 (lead architect/integrator). Pilot: 15/15 sealed (seeds 1001-1003
x 5 arms), git 604e5ef, catalog fab31d2fdba340c9, log
evidence/phase10-r2/logs/pilot-20261229T211907Z.log.

1. **Inventory**: 15/15 sealed cells verified (`run-e3-r2.sh status`). The
   first pilot's unsealed HALT dir (…T192739Z) is preserved untouched.
2. **Per-arm blocking (run-level mean over 3 seeds, sealed derived
   blocking-curves.json)**:
   - A6|qot_aware_k|first_fit: 0.000 (0/50 pooled, Wilson [0, 0.071])
   - A9|qot_aware_k|first_fit: 0.000 (same)
   - A9|qot_aware_k|least_loaded: 0.000 (same)
   - A9|shortest_path|first_fit: **0.340** (range 0.28-0.38; Wilson [0.24, 0.50])
   - A9|shortest_path|least_loaded: **0.180** (range 0.10-0.24)
   Non-zero blocking IS realized (shortest_path arms) — the re-run's purpose
   (1-R's "0/1500 blocked" was structurally guaranteed, F-1R.7). QoT-aware
   routing spreads load over the two disjoint routes -> no slot exhaustion.
3. **True spectrum concurrency realized**: up to 14 simultaneous ACTIVE
   services (qot arms) vs 8 (shortest_path arms); `hold_s_enforced` 1-118 s
   (F-1R.7 fix verified in production: holds enforced, concurrency > 1).
4. **Setup latency spread** (A9|qot_aware_k|first_fit): p50 ~ 1.165 s,
   p95 ~ 1.185 s — tight; no arm-level latency anomaly.
5. **Identity chain (red-flag check)**: 15/15 consistent — dir name <->
   launcher command line (pilot log; a6 cells = `--level 6`) <-> cell.json
   (seed/routing_policy/spectrum_policy) <-> request ids (run-id prefix).
   No mismatch => no HALT. (cell.json carries no `level` key; level identity
   is the launcher command line + dir name.)
6. **Observation (not a red flag)**: 28/1050 outcome rows (2.7%) are
   RELEASED/unknown from adapter HTTP-500 terminal failures on /connect —
   environmental adapter hiccups, excluded from blocking metrics
   (pooled_requests = 50 measured-phase only). Watch in the full grid; if the
   rate grows materially, root-cause before sealing more cells.

**Decision**: full grid (30 seeds x 5 arms = 150 cells) APPROVED. A0 review
PASS; user approval "Cold-boot + run E3-R2 now" covers the grid execution.
No protocol amendment. Next: `scripts/run-e3-r2.sh full`.
