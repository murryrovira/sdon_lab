# MAINTENANCE.md — Maintenance notes: variants, versions, protected files, evidence

## 1. Adding standards / vendor variants

The data-only path is documented step by step in `engineering/PROFILES.md`
(§2 fiber, §3 component, §4 worked example, §5 when code IS required).
Maintenance-specific rules on top of it:

1. **Normative profiles require traceability.** A profile claiming compliance
   with an ITU-T recommendation (or any standard) must carry provenance of
   `source_type: standard` (or `datasheet` for vendor-typical values) WITH
   `revision` + `url` — enforced by `provenance.py` (`missing_source:` /
   `invalid_source_category:` otherwise). Source the actual recommendation
   revision or vendor datasheet; never reconstruct "standard" values from
   memory (plan §12.2, §12.6 stop condition: *a standards value cannot be
   traced to a credible source → stop and ask A0*).
2. **Course values never become normative by association.** `standard.variant:
   G.652B` on `course-g652b-1310` records what the exam *calls* the fiber; the
   values stay `basis: course_input` / `source_type: course_material`. A future
   compliance-grade G.652B profile is a NEW profile file with standard
   provenance — the engine is unaffected (ADR-003 §3).
3. **Conflicting sources stay separate** (A0-11): one profile per source
   document; never merge, never silently correct.
4. **Vendor variants** use `standard.organization: <manufacturer>`,
   `recommendation`/`variant` as stated by the datasheet (nullable when the
   vendor states none), `basis: typical|maximum|minimum|measured` per the
   datasheet's own statistical claim, datasheet provenance with revision + url.
5. **Synthetic/study values** stay clearly labelled
   (`source_type: synthetic` + invented-values `extraction_note`); the shipped
   example (`engineering/examples/worked-profile/`) is the pattern.
6. **Schema changes are A0 territory.** The three v1 schemas and
   `errors.py` / `__init__.py` are frozen contract files. A new optional
   parameter means a compatible schema extension decided via A0 (plan §3.4
   row 2), with older profiles kept validating and docs/tests updated in the
   same change.
7. **New physics is a model module**, behind `models/interfaces.py`
   (`ModelProtocol`), registered in `models/__init__.py`, with `FORMULA_ID` /
   `MODEL_VERSION` / `CONVENTIONS` and independent golden tests — never a
   branch inside an existing formula, never a fiber-identity check
   (CONTRACTS §10.3, A5-enforced by grep).

## 2. ENGINE_VERSION

`ENGINE_VERSION = "1.0.0"` lives in `engineering/optical_engineering/__init__.py`
(A0-owned contract file). **Bump only via A0.** Rules of thumb recorded here so
specialists do not guess:

- Patch/minor bumps for behaviour changes must be announced in the ADR/evidence
  trail; every result embeds `engine_version` + `formula_id` + `model_version`,
  so a silent bump would break reproducibility comparisons.
- Model `MODEL_VERSION` bumps belong to the model's owner (A2 for v1 models)
  and must come with re-derived goldens where values change.
- `timestamp_utc` is the ONLY non-reproducible field in results; reproducibility
  is byte-identical canonical JSON excluding it (plan §9.8, tested in
  `tests/properties/test_reproducibility.py`).

## 3. Protected-file register (no-touch)

Full register with rationale: `engineering/evidence/implementation/baseline.md`
§2; hashes: `baseline-hashes.txt` (captured 2026-12-21T14:11:52Z). Summary:

- `topology/SCHEMA.md`, `topology/reference-diamond.yaml` (byte-pinned
  `f639873f…`), `topology/provenance-baseline.json`,
  `topology/validate_gnpy_load.py`, `topology/converters/**`,
  `topology/generated/**` — canonical SDON topology v1 + pinned GNPy baseline
  checks must not be weakened to admit exam fibers/O-band/APD/PON values
  (plan §12.1).
- `models/gnpy/**` — pinned GNPy 3.0.1 model set + manifest.
- `qot/worker.py`, `qot/contract.py`, `qot/qot_result_schema.json` — QoT
  contract; must not carry textbook budget/APD logic.
- `emulation/diamond_runtime.py`, `adapters/onos/**`, `orchestrator/**`,
  `observability/**`.
- `.tasks/TASK-A*.md`, historical `evidence/**` — history preserved; never
  deleted/edited.
- `docs/decisions/ADR-001*`, `ADR-002*` — existing ADRs preserved (new ADRs
  appended, not edited).
- `scripts/labctl` — behaviour-preserving: the additive `linkcalc` group (LE-005,
  +47 lines, 0 deletions, sha256 `0af55345…` recorded in LE-005 evidence §2 and
  A0 ruling §4) is the ONE authorized exception; existing subcommands byte-behaviour
  unchanged. The baseline hash register keeps its original entry with this
  explicit exception documented — it is not edited.
- `engineering/CONTRACTS.md`, `engineering/ARCHITECTURE.md`,
  `optical_engineering/errors.py`, `optical_engineering/__init__.py` — A0-owned
  contract files; specialists import, never edit. Interface mismatches are
  reported to A0, never patched unilaterally (ADR-003 §4).

Any change to a protected file requires an ADR + A0 approval + before/after
evidence. Verification: `sha256sum -c
engineering/evidence/implementation/baseline-hashes.txt` → 19/20 OK with the
documented `scripts/labctl` exception.

## 4. Evidence discipline

- **Failed runs are preserved, never edited or deleted.** New evidence is
  appended as new files; historical files stay byte-identical (baseline.md §2).
  Example: `LE-007-findings.md` keeps the pre-remediation failing output even
  though `LE-007-remediation-evidence.md` closes the defects.
- Every claim in a report carries: UTC timestamp, repository HEAD, runtime
  versions, exact command, exit code, and the observed output. Skips/blocks are
  reported with their exact environment reason and NEVER counted as passes.
- Golden fixtures are A5-owned and independently derived (plan §8 Phase 4 +
  plan §5 formulas only); no tolerance widening; expected-value changes need
  source citation + rationale + A0 approval.
- Stop conditions (plan §12.6) apply to everyone: protected-behaviour changes,
  untraceable standards values, unit/formula convention disputes, silent
  simulator approximations, weakened tests, new dependencies that hurt
  reproducibility, unreconcilable golden conflicts → stop and request an A0
  decision.
- The evidence index for this subsystem:
  `engineering/evidence/implementation/evidence-index.md`; the acceptance
  mapping: `final-test-matrix.md`; consolidated limitations: `limitations.md`;
  subsystem checksums: `SHA256SUMS`.
