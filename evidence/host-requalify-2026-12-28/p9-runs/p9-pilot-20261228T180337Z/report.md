# Report — run p9-pilot-20261228T180337Z

**Experiment:** p9-pilot-001 — G9 pilot: re-run of the A5 Phase 8b happy restoration (TASK-A5-002, evidence/phase8b/20261217T031735Z) as a recorded run through the Phase 9 evidence subsystem. Driver: orchestrator/experiments/run_restoration.py (read-only reuse; EVIDENCE_ROOT redirected to runtime/p9-pilot-staging/, output ingested verbatim into raw/a5-driver/).

**Status:** PASSED
**Window:** 2026-12-28T18:03:37Z → 2026-12-28T18:04:41Z
**Operator/agent:** A6 (TASK-A6-002)

## What ran

Preconditions (OVS modules, .env, ONOS, QoT worker, images) → phase8b stack up → A5 driver cases `reset` / `baseline` / `run` (in-process, EVIDENCE_ROOT redirected; transcripts in logs/commands/) → snapshots → ingestion + normalization → Prometheus record/export → versioned derivation (observability/analysis/reanalyze.py) → finalize (sanitize + SHA256SUMS + seal). Teardown: phase8b stack down + canonical adapter restored (transcripts).

## Headline results (from raw/measurement.json — verbatim A5 record)

- restoration outcome: **restored**
- detection: 500.472 ms
- service interruption (probe-verified): 717.174 ms
- total restoration: 38060.484 ms
- criteria: 3/3 passed
- driver case exit codes: {'reset': 0, 'baseline': 0, 'run': 0}

## Evidence map

- `manifest.yaml` — auto-derived (§9.2; no hand-typed values)
- `environment/` — host, versions, image digests, app inventory, Prometheus config record
- `inputs/` — experiment declaration, topology + generated artifacts, equipment, transceiver profiles, fault schedule (F-P8-001 cited), traffic placeholder
- `snapshots/` — ONOS topology/intents before+after, adapter (emulator) state before+after, orchestrator ledger copy (reservations.sqlite)
- `logs/` — container logs (onos, emulator/adapter, compose, qot-worker), orchestrator event export, command transcripts
- `raw/` — canonical events (+ per-source streams), verbatim A5 driver output (a5-driver/), measurement record, requests/qot-results, traffic-probes.csv, metrics export
- `derived/` — request-results.csv + run-summary.json (+ provenance sidecars: script hash + raw input checksums)
- `SHA256SUMS` — verify: `sha256sum -c SHA256SUMS`

## Reanalysis (gate G9)

From this directory ALONE (no shell history):

    python3 observability/analysis/reanalyze.py evidence/runs/p9-pilot-20261228T180337Z --verify-only
    python3 observability/analysis/reanalyze.py evidence/runs/p9-pilot-20261228T180337Z --derive-to /tmp/p9-reanalysis

Field definitions: observability/DATA_DICTIONARY.md. Every reported metric above has its raw record in raw/ (measurement.json for the latencies, a5-driver/ for the driver dumps) and a dictionary definition (§2.5, §3).

Derivation order: the manifest is written BEFORE reanalysis runs, so derived/ reflects the final manifest; finalize() honors the pre-set end_utc, keeping manifest.yaml byte-identical through seal. Each derived artifact's *.provenance.json records the analysis script's path+sha256 and every raw input's filename+sha256 (§9.4) — those input checksums match SHA256SUMS.

## Deviations / failed checks / excluded data

- deviations: ['logs/qot-worker: the QoT worker emits stdout logs, not a jsonl audit file — captured as logs/commands NN-compose-logs-gnpy transcript (§9.1 lists qot-worker.jsonl; honest substitution declared)']
- failed checks: none
- excluded data: none

## Integrity

- SHA256SUMS verification at finalize: see finalize output
- sanitization: see sanitize-report.json (policy: no credential material in evidence, including the documented-public ONOS default)
