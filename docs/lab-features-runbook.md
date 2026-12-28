# SDON Lab — Complete Feature Runbook

Scope: **every feature of this lab** — host qualification, Docker stack
lifecycle, topology tooling, the optical link-engineering calculator
(`labctl linkcalc`), the emulation runtime, the ONOS translation adapter,
the QoT worker, the orchestrator, fault experiments, observability/evidence
capture, and the test suites. Each section gives prerequisites, exact
commands, expected output, failure modes, and worked examples.

Relationship to other docs:

- `docs/runbook.md` — the authoritative Phase 1/2 host-preparation and
  deployment runbook (history, evidence cross-references, image pins). This
  document **extends** it with a per-feature catalog; it does not replace it.
- `engineering/README.md`, `engineering/CONTRACTS.md`, `engineering/PROFILES.md`,
  `engineering/SCHEMA.md`, `engineering/docs/*` — the optical link-engineering
  subsystem's own docs (referenced from §6, not duplicated here).
- Per-subsystem READMEs: `adapters/onos/README.md`, `observability/README.md`,
  `experiments/README.md`, `models/gnpy/README.md`, `topology/SCHEMA.md`.

Verification status of every command in this file is recorded in
**Appendix A** (run 2026-12-28 against this checkout). Commands that cannot
run in the current environment are marked with their exact blocking
prerequisite — see **Appendix B**. Nothing in this file claims a test passed
that was not run.

---

## 0. How to use this runbook

Status legend used throughout:

| Mark | Meaning |
|---|---|
| `[OK]` | Verified working in the current environment (2026-12-28, see Appendix A). |
| `[STACK]` | Requires the Docker stack built and up (`labctl build` + `labctl up`). Command exists and is correct; it is **blocked in the current environment** because no lab images exist yet. |
| `[HOST]` | Requires host capabilities this devcontainer VM lacks (OVS tooling/kernel modules). Blocked here; works on a qualified Ubuntu host (see §3). |
| `[DESTRUCTIVE]` | Destroys state (volumes, generated state). Read the section before running. |

Conventions:

- All commands are run from the repository root (`/workspaces/sdon_lab` or
  your clone).
- `./scripts/labctl` is the single operator entry point. Everything it does
  is reproducible from the repository alone; no secrets exist (ONOS uses its
  documented public default `onos:rocks`).
- Runtime state lives under `runtime/` (gitignored): preflight reports,
  compose logs, orchestrator SQLite ledger, emulator event stream.
- Evidence convention: redirect output when you need a record, e.g.
  `./scripts/labctl up 2>&1 | tee runtime/logs/up-$(date -u +%Y%m%dT%H%M%SZ).txt`.

## 1. Environment prerequisites

### 1.1 Python

Lab Python code targets CPython 3.12 (the GNPy image pins
`python:3.12-slim`). The analytical subsystem (`labctl linkcalc`) needs only
the standard library + **PyYAML**.

> **Current-environment note:** this Codespace has **no `python3` on the
> default PATH**. A working interpreter with pytest + PyYAML was provisioned
> at `/tmp/opencode/le-venv` (CPython 3.12.16). Prefix Python-dependent
> commands with:
>
> ```bash
> export PATH="/tmp/opencode/le-venv/bin:$PATH"
> ```
>
> On any other host, install Python ≥ 3.10 and `pip install pyyaml` (and
> `pytest` only for running the suites). `scripts/labctl` itself is pure bash
> but shells out to `python3`, so the PATH matters for every labctl verb.

### 1.2 `.env` (deployment pins)

Several labctl verbs (`status`, `validate`, `up`, `down`, `reset`, `logs`;
`doctor` only warns) refuse to run without it:

```bash
cp .env.example .env     # gitignored; digest-pinned images; no secrets
```

`.env` pins: the ONOS image digest, base images for the two locally built
images, Mininet/Mininet-Optical source commits, and Prometheus/Grafana
images. Full explanation: `docs/runbook.md` §Image pins.

### 1.3 Docker

Daemon + Compose v2 required for everything stack-related. Verified in the
current environment: daemon 29.10.2-3, Compose v2.40.3. **Zero lab images
exist yet** — `sdon-lab/optical-emulator:local` and `sdon-lab/gnpy:local`
must be built first (§4.1).

### 1.4 Open vSwitch (host side)

The emulation and adapter run privileged containers that mount the host OVS
socket (`/var/run/openvswitch`). They need:

1. OVS kernel module loaded — `scripts/host/load-ovs-kernel-modules.sh`
   (idempotent; **required after every Codespace VM restart**; `labctl up`
   calls it automatically).
2. `ovsdb-server` **and** `ovs-vswitchd` both running. Quirk: on this image
   `service openvswitch-switch start` has been observed to start only
   `ovsdb-server`; check both before `labctl emulation up`.

> **Current-environment note:** this VM has no `lsmod`/`modprobe`/`ovs-vsctl`
> installed, so anything `[HOST]` is blocked here (doctor reports this
> honestly — §3).

### 1.5 Credentials

None beyond the ONOS image's documented public default `onos:rocks`
(ONOS REST `:8181`, Karaf SSH `:8101`). The GNPy worker has no auth
(loopback-published + internal bridge only). No secret is required or
committed anywhere.

## 2. Feature inventory (master table)

| # | Feature | Entry point | Needs | Status here |
|---|---|---|---|---|
| 1 | Host qualification | `labctl doctor [--quick]` → `scripts/preflight-ubuntu.sh` | Docker; OVS tools for full verdict | `[OK]` full doctor **PASS** (session 2, host re-qualified) — §3 |
| 2 | Image builds | `labctl build` | Docker, network | `[STACK]` **VERIFIED** — both images built (session 2) — §4.1 |
| 3 | Stack up | `labctl up` | `.env`, images, OVS modules | `[STACK]` **VERIFIED** — 5 services healthy, both OARs ACTIVE — §4.2 |
| 4 | Stack status | `labctl status` | `.env` | `[OK]` (reports down-stack state) — §4.3 |
| 5 | Stack down | `labctl down` | `.env`, stack up | `[STACK]` **VERIFIED** (phase-5 teardown section) — §4.4 |
| 6 | Hard reset | `labctl reset` | Docker | `[DESTRUCTIVE]` `[STACK]` — §4.5 |
| 7 | Log capture | `labctl logs` | `.env` | `[STACK]` — §4.6 |
| 8 | Foundation validation | `labctl validate` (V1–V5) | `.env`, stack up | `[STACK]` **VERIFIED** — V1–V5b PASS (12 probes) — §4.7 |
| 9 | Topology validate | `labctl topology validate <file>` | Python + PyYAML | `[OK]` — §5.1 |
| 10 | Topology generate | `labctl topology generate --target …` | Python + PyYAML | `[OK]` tool; artifacts are hash-baselined — §5.2 |
| 11 | Link engineering calc | `labctl linkcalc <verb> <scenario.yaml>` | Python + PyYAML only | `[OK]` — §6 |
| 12 | Emulation runtime | `labctl emulation up/status/dump/down` | image + host OVS | `[STACK]` `[HOST]` **VERIFIED** — full lifecycle incl. 4 dump kinds — §7 |
| 13 | ONOS translation adapter | `labctl adapter up/down/status/provision/…` | image + host OVS + ONOS | `[STACK]` **VERIFIED** — lifecycle + provision/cancel + events + leaks — §8 |
| 14 | QoT worker | container `gnpy` service; `python -m qot.worker_http` | `sdon-lab/gnpy:local` image (gnpy import at module load) | `[STACK]` **VERIFIED** — health + real evaluate + probe — §9 |
| 15 | Orchestrator | `labctl orchestrate submit/release/reconcile/status/probe/test` | adapter + QoT worker for submit/probe; `status` works offline | **VERIFIED** — submit→ACTIVE, release, reconcile coherent, probe, phase-7 suite — §10 |
| 16 | Fault injection harness | `experiments/fault_inject.py all/probe/type4/selfcheck` | `selfcheck`/`type4` on host python; `all`/`probe` need emulator-image container (mininet) | **VERIFIED** — selfcheck, type4 (2 runs), all (4/4), probe (delLink finding) — §11.1 |
| 17 | Evidence capture + schemas | `observability/` (`validate_schemas.py`, `tests.sh`, run_store) | Python | `[OK]` — §11.2 |
| 18 | Engineering test campaign | `engineering/tests/run_all.sh` | Python + pytest (+PyYAML); Docker probes skip with reason | `[OK]` 448/0/2 session 1; **450/0/0 session 2** (Docker probes execute once images exist) — §12.1 |
| 19 | Phase 5 adapter suite | `labctl adapter test` → `adapters/onos/phase5_suite.sh` | full stack | `[STACK]` **VERIFIED** — PASS 40 / FAIL 0 — §12.2 |
| 20 | Phase 7 orchestrator suites | `labctl orchestrate test`; `orchestrator/tests/phase8b_suite.sh` | full stack | **VERIFIED** — phase 7 PASS 32/0; phase8b ALL CHECKS PASSED 17/0 — §12.2 |
| 21 | Observability/Phase 8–9 suites | `observability/tests.sh`, `experiments/tests.sh` | Python | `[OK]` both re-run PASS (session 2) — §12.3 |

> Session-2 note (2026-12-28): after host re-qualification (`scripts/setup-ubuntu-host.sh`,
> `docs/INSTALL-UBUNTU.md`), every `[STACK]` row marked **VERIFIED** was executed
> live against the real stack; full command log in Appendix A2 and
> `evidence/host-requalify-2026-12-28/COMMANDS.md`.

---

## 3. Host qualification — `labctl doctor`

**What it does.** Reuses `scripts/preflight-ubuntu.sh` (never reimplements
it): ~21 checks — OS/arch, required commands, Docker, resource thresholds,
ONOS image pull + isolated startup + authenticated REST, Mininet-Optical
source-install probe, GNPy version. Then adds foundation-specific checks:
port conflicts (8181, 8101, 8080, 8077, 9090, 3000), OVS kernel module,
KVM (explicitly **not** required — never fails on it), Docker socket,
Compose version.

```bash
./scripts/labctl doctor            # FULL: every check; several minutes
./scripts/labctl doctor --quick    # fast triage; skips the source-install probe
```

Reports land in `runtime/preflight/preflight-<timestamp>.txt|.json`.

**Semantics to know:**

- Any SKIP counts as NOT_QUALIFIED — only the FULL doctor can exit 0.
  `--quick` is triage only; never treat a `--quick` PASS as a green light
  for a suitability decision.
- Run doctor **before** `labctl up`: while the stack is up, ports 8181 etc.
  are legitimately occupied and doctor would report conflicts.
- Exit 0 = host qualified; non-zero = resolve the FAIL/SKIP lines and rerun.

**Verified here (2026-12-28):** `doctor --quick` → **exit 1, FAIL**. Honest
breakdown: ONOS image pull + isolated startup + authenticated REST **PASS**
(digest matches the `.env` pin); preflight FAILs = `lsmod`, `modprobe`,
`ovs-vsctl` not installed in this VM; SKIP = Mininet-Optical source install
(`--quick`); foundation FAIL = OVS kernel module not loaded; all six ports
free, Docker + Compose PASS. This VM cannot host the emulation dataplane
without installing OVS userspace — that is an environment limitation, not a
repo defect (§Appendix B).

**Failure modes.**

| Symptom | Cause / fix |
|---|---|
| `FAIL: port 8181 …` while stack running | Expected — run doctor before `up`, or free the port. |
| `NOT_QUALIFIED` with SKIPs | Run the FULL doctor; `--quick` skips are always NOT_QUALIFIED. |
| OVS module FAIL after VM restart | `scripts/host/load-ovs-kernel-modules.sh` (idempotent). |

## 4. Stack lifecycle

### 4.1 `labctl build` — `[STACK]`

Builds the two local images **sequentially** (4-vCPU host — never parallel):

1. `sdon-lab/optical-emulator:local` — Mininet + Mininet-Optical + OVS
   userspace (from `infra/mininet-optical/Dockerfile`, pins from `.env`).
2. `sdon-lab/gnpy:local` — GNPy 3.0.1 worker image (`infra/gnpy/Dockerfile`).

```bash
./scripts/labctl build
```

Prints both image identities post-build. Blocked in the current environment
(no images, and the build needs network + time); the ONOS/Prometheus/Grafana
base images are digest-pulled by `up`, not built.

### 4.2 `labctl up` — `[STACK]`

```bash
./scripts/labctl up
```

Sequence: ensure OVS kernel-module state (`scripts/host/`) → `docker compose
up -d --wait` → idempotently install the two lab OARs and wait for ACTIVE
(`opticalemulator-roadm`, `emulatorConfig-app-1.0-SNAPSHOT`; container
recreation loses them — A3 semantics) → print service inventory + digests.
Bounded waits; non-zero exit if anything is unreachable.

Prerequisites: `.env` (§1.2), images built (§4.1), ports free (§3).

### 4.3 `labctl status` — `[OK]`

```bash
./scripts/labctl status
```

`compose ps` + per-service health + REST probes (ONOS `:8181`, GNPy worker
`:8077`, emulator REST `:8080`) + host OVS bridge summary.

Verified behavior with the stack **down**: every service listed as `absent`,
probes reported `FAIL` (ONOS/gnpy) and `INFO no topology running` (emulator —
expected at foundation level), **exit 1**. With the stack up: all services
healthy, probes 200/400-as-designed, exit 0.

### 4.4 `labctl down` — `[STACK]`

```bash
./scripts/labctl down
```

Uninstalls the lab OARs via REST → `compose down` (**volumes kept**) →
purges the regenerable Karaf cache from the state volume (exact scope:
`<vol>/cache/**` only, `docs/runbook.md` §9 item 8). The next `up` boots
clean and re-installs the OARs.

### 4.5 `labctl reset` — `[DESTRUCTIVE]` `[STACK]`

```bash
./scripts/labctl reset
```

`down -v` (removes volumes) + `mn -c` inside the emulator image + deletes
**only** `lab-*`-prefixed OVS bridges, then verifies genuinely clean state.
Use when state is corrupt; it destroys persisted ONOS/GNPy volume data.

### 4.6 `labctl logs` — `[STACK]`

```bash
./scripts/labctl logs            # all services
./scripts/labctl logs onos       # one service
```

Captures compose logs timestamped into `runtime/logs/`.

### 4.7 `labctl validate` — `[STACK]` (deep foundation gate)

Requires the stack fully up; fails fast otherwise. Runs five probe groups:

- **V1** ONOS REST authenticated (HTTP 200 + app count).
- **V2** both OARs installable via the ONOS 2.7 JSON-body API
  (`POST /onos/v1/applications`, driver OAR first, retries); five-app ACTIVE
  cascade; negative control: the 1.x `/applications/install?url=` endpoint
  must return 405.
- **V3** GNPy worker serving (malformed POST → HTTP 400).
- **V4** emulator image functional in-container: `import mnoptical`, `mn`,
  `ovs-vsctl`, host OVSDB reachable via the mounted socket.
- **V5** shared-netns proof: emulator→ONOS REST over loopback (200) and
  identical listen-socket sets in both containers.

Verified down-stack behavior here: `FAIL: stack not fully up … run 'labctl
up' first`, **exit 1**.

## 5. Topology subsystem

The canonical topology is `topology/reference-diamond.yaml` — the protected
baseline (schema `topology/SCHEMA.md`, topology-v1 contract; sha256
`f639873f…`). **Never loosen validators to admit exam fibers**; the reference
diamond and the pinned GNPy baseline are preservation requirements.

### 5.1 `labctl topology validate` — `[OK]`

```bash
./scripts/labctl topology validate topology/reference-diamond.yaml
```

Checks nine rule classes: `duplicate_id`, `dangling_endpoint`,
`invalid_port_map`, `asymmetric_directional_link`, `unsupported_spectrum`,
`amplifier_placement`, `invalid_units_ranges`, `missing_provenance`,
`unrepresentable_target_name`. Prints sha256 + schema version.

Verified output (exit 0):

```
canonical topology validation: topology/reference-diamond.yaml
  sha256: f639873f8662c982c07ea357632845e7585e09a69015f4e4f972dd4b5a9fdfae
  schema_version: 1  topology_id: diamond-v1
  ...
VALIDATE RESULT: PASS (0 errors)
```

### 5.2 `labctl topology generate` — `[OK]` tool, baselined artifacts

```bash
./scripts/labctl topology generate --target gnpy             # → topology/generated/gnpy/
./scripts/labctl topology generate --target mininet-optical  # → topology/generated/mininet-optical/
./scripts/labctl topology generate --target onos             # → topology/generated/onos/
# options: [--source <file>] [--out-dir <dir>]
```

Validates the source **first** and refuses invalid topologies; output is
deterministic (a regeneration-drift test depends on it). The committed
artifacts under `topology/generated/` are part of the hash-verified baseline
— regenerate only intentionally, and expect drift-test attention if they
change. Consumers: the GNPy worker mounts `topology/generated/gnpy/`
(`reference-diamond.network.json`); the emulation runtime imports
`topology/generated/mininet-optical/reference-diamond-mn.py` (single source
of truth — no parallel hand-maintained topology exists).

## 6. Optical link engineering — `labctl linkcalc`

The standalone analytical subsystem (`engineering/`). **No Docker, no stack,
no `.env`**: stdlib + PyYAML only. It is independent of ONOS, Mininet-Optical
and GNPy at import time. Full docs: `engineering/README.md`,
`engineering/CONTRACTS.md` (frozen domain contracts), `engineering/PROFILES.md`
(data-driven profile authoring), `engineering/SCHEMA.md`, and
`engineering/docs/{FORMULAS,SIMULATOR-CAPABILITY,TESTING,MAINTENANCE}.md`.

### 6.1 Verbs

```bash
./scripts/labctl linkcalc validate   <scenario.yaml>   # schema/route/profile-reference checks ONLY
./scripts/labctl linkcalc budget     <scenario.yaml>   # power budget (ambiguous FEC -> BOTH interpretations)
./scripts/labctl linkcalc dispersion <scenario.yaml>   # chromatic dispersion + reach + inverse bit rate
./scripts/labctl linkcalc pmd        <scenario.yaml>   # PMD delay + feasibility (never pass w/o stated threshold)
./scripts/labctl linkcalc reach      <scenario.yaml>   # all constraints + limiting impairment
./scripts/labctl linkcalc compensate <scenario.yaml>   # SMF/DCF solve (algebraic vs rounded kept distinct)
./scripts/labctl linkcalc repeaters  <scenario.yaml>   # gain-budget plan + shortfall (course claims flagged)
./scripts/labctl linkcalc all        <scenario.yaml>   # every calculation in one ordered envelope
```

Common options: `[--format json|md] [--catalog <root>] [--output <path>]`.

Exit codes (CONTRACTS §8): **2** invalid input (scenario/schema/route/unit/
profile); **0** engineering outcomes — feasible/infeasible/indeterminate is
reported *in the output*, never as an exit code; **1** unexpected internal
error.

### 6.2 Where the data lives

- Scenarios: `engineering/scenarios/course/` (7 course exercises, T23 series)
  and `engineering/scenarios/exams/` (5 exam variants). Course/exam numbers
  are **course exercise values, never normative ITU-T limits**.
- Fiber profiles: `engineering/profiles/fibers/` (G.652, G.653, G.655, SMF,
  DCF, 1310/1550 variants). Component profiles:
  `engineering/profiles/components/` (connectors, splices, splitter, EDFA,
  3R regenerator).
- Adding a new standard/vendor variant = **one validated YAML + tests** —
  zero calculation-code branches. Worked example: §6.4 and
  `engineering/PROFILES.md`.

### 6.3 Semantics you must not misread

- Wavelength-dependent properties resolve from declared coverage with the
  profile's explicit interpolation rule; **never silently extrapolated**,
  never substituted from another fiber/window.
- Missing inputs are reported as `not_evaluated` with a named reason — the
  engine never invents values, never turns a missing threshold into a pass
  (e.g. PMD with no `allowable_delay_ps` is `not_evaluated`, not pass).
- Ambiguous FEC: the power budget reports **both** interpretations; no
  calculation silently picks one.
- Every result carries a provenance/reproducibility envelope (models with
  `formula_id@model_version`, input sha256, rounding policy: display rounding
  never re-derives anything).

### 6.4 Worked examples (all verified 2026-12-28, exit 0)

**(a) Long-haul backbone — infeasible without regeneration:**

```bash
./scripts/labctl linkcalc budget engineering/scenarios/exams/exam-v-g655-700km.yaml
```

→ `Status: infeasible`, reason `constraint_violated: residual margin -286.4
dB is negative` (700 km G.655, 0 dBm launch, no amplification). The
`repeaters` verb turns this into a gain-budget plan with the shortfall;
declared course claims are flagged, never marked sufficient.

**(b) Honest indeterminate — missing inputs are named, never invented:**

```bash
./scripts/labctl linkcalc reach engineering/scenarios/exams/exam-b-pon-6km.yaml
```

→ `Status: indeterminate` with per-reason lines: FEC treatment ambiguous
(attenuation reach not_evaluated), `spectral_width_nm` not provided (pulse
broadening not_evaluated), `bit_rate_gbps` not provided (dispersion reach
not_evaluated), no PMD threshold stated (PMD not_evaluated). This is the
contract behavior: reach = minimum over **distinct evaluated** constraints.

**(c) Data-only profile extension — new vendor fiber, zero code:**

```bash
./scripts/labctl linkcalc all \
  engineering/examples/worked-profile/scenarios/demo-vendor-x-20km.yaml \
  --catalog engineering/examples/worked-profile/catalog
```

→ full six-section envelope; budget `Status: feasible` (20 km synthetic
Vendor-X SMF, 0 dBm/−30 dBm, 1 dB safety margin). The scenario references
profile `vendor-x-smf-1550` defined only as YAML under the worked catalog —
the proof that new profiles need data + tests, not code. See
`engineering/examples/worked-profile/` and `engineering/PROFILES.md`.

**(d) JSON output for pipelines:** add `--format json` to any verb;
`--output <path>` writes the envelope to a file instead of stdout.

## 7. Emulation subsystem — `labctl emulation`

Runs the reference diamond as a real Mininet-Optical dataplane in an ad-hoc
privileged container `sdon-lab-emulation` (`--network host`, OVS socket
mounted). The runtime (`emulation/diamond_runtime.py`) imports the GENERATED
mininet-optical artifact as its single source of truth and adds packet-side
scaffolding (hosts H-R1..H-R4 on the terminal eth ports) + lifecycle/fault/
packet operations. The mnoptical REST agent stays loopback-**in-container**
(`:8080`) — the A3-proven pattern; in docker-in-docker, `network_mode: host`
= the devcontainer netns, which is the only pattern that works here.

Prerequisites: image built (§4.1), host OVS daemons both running (§1.4).
One emulation stack at a time.

### 7.1 Lifecycle

```bash
./scripts/labctl emulation up       # docker run + bounded wait (≤300s) for REST /nodes
./scripts/labctl emulation status   # container + REST /nodes + bridge/netns summary
./scripts/labctl emulation down     # SIGTERM -> clean stop -> mn -c -> sweep -> verify no leftovers
```

`up` refuses to start if the image is missing (`run 'labctl build'`) or host
OVS is unreachable, and refuses to collide with a live stack under another
name. `down` verifies the G4 leak surfaces (bridges/netns/lab-veths/
container) and exits non-zero if anything remains.

### 7.2 State capture

```bash
./scripts/labctl emulation dump topology    # REST /links
./scripts/labctl emulation dump ports       # REST /ports?node=T-R1
./scripts/labctl emulation dump monitors    # REST /monitors
./scripts/labctl emulation dump signal      # T-R4 receiver-block state + monitor values
./scripts/labctl emulation dump rules       # OVS flow tables (R1..R4)
./scripts/labctl emulation dump all         # full JSON envelope from the live stack
```

Note: upstream REST `/rules?node=X` is broken at this pin (HTTP 500,
`restRulesHandler` TypeError — verified 2026-12-16), so forwarding state is
captured from OVS flow tables instead. `dump` requires the stack running.

### 7.3 In-container runtime

Inside the container, `python3 /lab/emulation/diamond_runtime.py` offers
`serve` (what `labctl emulation up` runs), `dump <what>` (one-shot
start→dump→stop), and the lifecycle/fault/packet operations used by the
Phase 4/5 suites. Host-side access is via the shared netns:
`http://127.0.0.1:8080/nodes|links|ports|monitors` once serving.

## 8. ONOS translation adapter — `labctl adapter`

The Phase 5 translation layer (`adapters/onos/lab_adapter.py`): ONOS ↔
emulator. Runs in ad-hoc privileged container `sdon-lab-adapter` (same
proven pattern as emulation; `compose.yaml` untouched). Northbound API on
`127.0.0.1:8090/api/v1/…`; hosts the reference diamond + mnoptical REST
`:8080`; event audit trail at `runtime/emulator/events.jsonl`. Full API +
state-machine docs: `adapters/onos/README.md`.

Prerequisites: image built, host OVS up, and (for ONOS-side flows) the ONOS
stack running (§4.2). One adapter stack at a time.

### 8.1 Lifecycle + inspection

```bash
./scripts/labctl adapter up        # create+start container; bounded wait ≤360s for NB health + emulator REST
./scripts/labctl adapter status    # container + /api/v1/health + path-state summary
./scripts/labctl adapter down      # graceful stop (mn cleanup) -> rm -> verify no lab bridges remain
./scripts/labctl adapter dump      # full state JSON (paths + emulator + ONOS views)
./scripts/labctl adapter events [n]   # audit trail: ts, cid, event, state, reason (default n=50)
./scripts/labctl adapter leaks     # leak surface: bridges / netns / lab veths / containers
```

Verified here: `adapter status` with nothing running → `adapter:
sdon-lab-adapter not running`, **exit 1** (honest, no stack needed to ask).

### 8.2 Path provisioning

```bash
./scripts/labctl adapter provision T-R1 T-R4 1     # src dst [slot]; auto correlation id
./scripts/labctl adapter cancel <correlation_id>   # release + CANCELLED
```

`provision` POSTs `{"correlation_id","source","destination","slot"}` to
`/api/v1/paths`, then bounded-waits (≤120s) for a terminal state
`PROVISIONED|FAILED|CANCELLED` and prints the record. Node ids are the
canonical topology ids (`T-R1..T-R4`, `R1..R4`).

### 8.3 Fault injection (TEST-ONLY) + Karaf console

```bash
./scripts/labctl adapter faults none|sb_down|timeout|mid_fail   # robustness-suite modes
./scripts/labctl adapter cli 'karaf-command'                    # ONOS Karaf SSH :8101 (onos/rocks)
```

The Karaf helper handles the modern-OpenSSH quirk (`HostKeyAlgorithms=+ssh-rsa`)
and the public default password. Fault modes exist solely for the Phase 5
robustness suite — never leave a non-`none` mode set outside a test.

### 8.4 Suite

`./scripts/labctl adapter test` runs `adapters/onos/phase5_suite.sh`
(integration + robustness; evidence to `evidence/phase5/`). `[STACK]`.

## 9. QoT worker (GNPy)

Evaluates optical quality-of-transmission for path requests with the pinned
GNPy **3.0.1** model set (`models/gnpy/`; MANIFEST.json records provenance;
`eqpt_config.json` = 5 sdon-lab-trx modes; `service_templates.json` = R1→R4
primary + alternative-route request templates).

**The worker only runs inside `sdon-lab/gnpy:local`** — `qot/worker.py`
imports `gnpy.*` at module load, so it cannot run on a host without GNPy
(current environment: blocked, §Appendix B). The canonical invocation (from
`compose.yaml`, service `gnpy`, published loopback `127.0.0.1:8077`):

```bash
python -m qot.worker_http --host 0.0.0.0 --port 8077 \
  --eqpt /lab/models/gnpy/eqpt_config.json \
  --topology /lab/topology-generated/reference-diamond.network.json
```

API (contract: `qot/contract.py`, `qot/qot_result_schema.json`):

- `POST /evaluate` — body = QoT request JSON (schema `QOT_REQUEST_SCHEMA`);
  malformed JSON → HTTP 400 (this is the `validate` V3 probe).
- `GET /health` — `{"status", "gnpy_version", "model_sha256", …}`; the
  orchestrator's identity check (§10.3) uses it.

With the stack up (`labctl up`), the worker is already serving; probe it:

```bash
curl -s http://127.0.0.1:8077/health | jq .
```

Analytics stay separate from simulator QoT results: anything the analytical
engine cannot map to a simulator is reported explicitly by the capability
report (`engineering/docs/SIMULATOR-CAPABILITY.md`), never faked.

## 10. Orchestrator — `labctl orchestrate`

The Phase 7 QoT-aware admission pipeline (`orchestrator/`). Runs on the host
with system python3; talks to the adapter + GNPy worker over HTTP; never
mutates compose. Persistent SQLite ledger: `runtime/orchestrator/orchestrator.db`.
All stdout is JSON (machine-readable evidence); human logs go to stderr.

### 10.1 Ledger inspection — `[OK]`

```bash
./scripts/labctl orchestrate status
```

Dumps requests / services / live reservations / recent events / run
manifests. Verified here with an empty ledger: valid JSON envelope with the
`__schema__` run manifest, **exit 0** — works with no stack, no adapter.

### 10.2 Demand lifecycle — `[STACK]`

```bash
./scripts/labctl orchestrate submit --source T-R1 --destination T-R4 --slot 1
# options: [--mode M] [--freq-hz F] [--policy-json JSON] [--k N]
#          [--request-id ID] [--correlation-id ID]
./scripts/labctl orchestrate release --request-id <ID>
./scripts/labctl orchestrate reconcile
```

`submit` runs the §7.2 admission pipeline for one demand: **QoT + spectrum
checks BEFORE any ONOS call**; the service becomes ACTIVE only after the
adapter reports PROVISIONED **and** emulator verification passes. Exit 0 only
on ACTIVE. `release` cancels the adapter path and frees the reservation
(RELEASING → RELEASED). `reconcile` is the §7.6 restart reconciliation: a
fresh process compares DB vs adapter state vs emulator dumps vs ONOS
netcfg registrations (never intents); ghosts restored, orphans cancelled,
stale reservations repaired; verdict `coherent|reconciled|errors`.

### 10.3 Worker identity probe — `[STACK]`

```bash
./scripts/labctl orchestrate probe
```

QoT worker identity check + a REAL per-mode evaluation table on the canonical
route (no mocks). Use after any worker/image change to prove the worker you
are about to admit through is the pinned one.

## 11. Fault experiments + observability/evidence

### 11.1 Fault-injection harness — `experiments/fault_inject.py`

Fault-protocol instances live in `experiments/instances/F-P8-001..005.json`,
validated against `observability/fault_protocol.schema.json` (every field of
the plan's fault-protocol list: fault id/type, target resource, injection
method, trigger, hold duration, clear method, expected affected services,
restoration enabled, announcement mode, expected metrics + pass/fail
criteria).

```bash
python3 experiments/fault_inject.py selfcheck   # no-lab checks: instances + schemas + probe logic
python3 experiments/fault_inject.py type4       # control-channel injection via adapter NB (adapter UP)
```

`selfcheck` is the offline entry point — verified here: **PASS** (5 synthetic
cases + instance/schema checks, exit 0). `type4` runs on **host** python3
(urllib-only) and was verified live here: inject `sb_down` → hold → optical
continuity via T-R4 monitor → self-clear `none` (see Appendix A2; note PF-3
requires an active lightpath — with no path provisioned the run honestly
FAILs on PF-3 alone).

`all` (types 1–3 in one harness-net lifetime) and `probe` (type-1 delLink
support finding) import **mininet**, which exists only inside the emulator
image — running them with host python3 fails with
`ModuleNotFoundError: No module named 'mininet'` (verified 2026-12-28).
The verified invocation is inside a privileged container on the host
network, with the OVS socket and the read-only source dirs mounted (adapter
must be DOWN first — two mn nets cannot coexist; `mn -c` wipes all bridges):

```bash
./scripts/labctl adapter down      # hard sequencing requirement
docker run --rm --privileged --network host \
  -v /var/run/openvswitch:/var/run/openvswitch \
  -v "$PWD/topology:/lab/topology:ro" \
  -v "$PWD/emulation:/lab/emulation:ro" \
  -v "$PWD/observability:/lab/observability:ro" \
  -v "$PWD/experiments:/lab/experiments:ro" \
  -v "$PWD/evidence/phase8:/lab/evidence-phase8" \
  --entrypoint python3 sdon-lab/optical-emulator:local \
  /lab/experiments/fault_inject.py all --evidence-root /lab/evidence-phase8 --hold-s 10
# probe: same command with subcommand `probe` (own net lifetime; delLink
# irreversible). NOTE: `probe` takes NO --hold-s flag (argparse rejects it).
./scripts/labctl adapter up        # restore the live stack afterwards
```

Supporting tools: `experiments/interruption_probe.py` implements
`probe-icmp-echo-v1`, the defined dataplane probe for "service interruption
duration". `experiments/campaign/` holds the Phase 10 campaign protocol
(`CATALOG.yaml` authoritative for ids/levels/seeds/run counts;
`PROTOCOL.md` explains; executors preflight hard and fail if surfaces are
absent). Execution: `scripts/run-phase10.sh` + `experiments/campaign/RUNBOOK.md`
(Campaign 1-R, 2026-12-28; resume-safe, per-experiment subcommands, §6.1
pilot-review gate before the full grid). `experiments/phase11/analysis/`
holds the phase-11 bundle builders.

### 11.2 Observability + evidence capture — `observability/`

Schemas + capture pipeline (Phase 8 schemas, Phase 9 evidence subsystem):
immutable run directories (`run_store.py`), automated manifests
(`manifest.py`), canonical events (`canonical_event.schema.json`),
measurement records (`measurement_schema.json` — the seven `t_*` fields),
sanitization (`sanitize.py`), versioned reanalysis (`analysis/reanalyze.py`),
and a stdlib YAML subset parser (`yamlmini.py`). Field meanings:
`observability/DATA_DICTIONARY.md`.

```bash
python3 observability/validate_schemas.py   # validate every sample against both schemas
bash observability/tests.sh                 # Phase 8/9 suite
```

Both verified here: **PASS** (exit 0). The Phase 9 pilot
(`experiments/p9_pilot.py`, gate G9) re-runs the Phase 8b happy restoration
path end-to-end and captures it as evidence `[STACK]`.

## 12. Test suites

### 12.1 Engineering campaign — `[OK]`

```bash
export PATH="/tmp/opencode/le-venv/bin:$PATH"   # this host only
bash engineering/tests/run_all.sh
```

One command, fully offline. Seven suites: catalog, unit, golden, properties,
scenarios, cli, integration/adapters. Strict accounting rules: SKIPPED is
never counted as passed; XFAILED carries an explicit known-defect reason;
XPASS is treated as FAIL.

Verified 2026-12-28 (17:03:42–17:04:09 UTC): **TOTAL 448 passed, 0 failed,
2 skipped, 0 xfailed, exit 0**. The 2 skips are the adapter Docker probes
(images `sdon-lab/gnpy:local` / `sdon-lab/optical-emulator:local` absent on
this host — environment reason; the capability evidence is MANIFEST-driven
and does not require the images). Full detail: `engineering/docs/TESTING.md`.

### 12.2 Stack suites — `[STACK]`

```bash
./scripts/labctl adapter test          # Phase 5 integration + robustness (evidence/phase5/)
./scripts/labctl orchestrate test      # Phase 7 suite (evidence/phase7/)
bash orchestrator/tests/phase8b_suite.sh   # Phase 8b restoration suite
```

All require the full stack up (§4.2).

### 12.3 Observability/experiments suites — `[OK]`

```bash
bash observability/tests.sh    # Phase 8/9: schemas, run store, reanalysis, sealing
bash experiments/tests.sh      # Phase 8/10/11 harness + campaign + analysis tests
```

Both verified here: **PASS** (exit 0).

## 13. Troubleshooting & cleanup

| Symptom | Diagnosis / fix |
|---|---|
| `ERROR: .env missing` from status/validate/up/down/reset/logs | `cp .env.example .env` (§1.2). |
| `FAIL: port 8181/8101/8080/8077/9090/3000` in doctor | A previous stack is still up, or another process owns the port. `labctl down` / `labctl reset`, or free the port. Run doctor only while the stack is down. |
| `emulation: host OVS unreachable` | Start `ovsdb-server` AND `ovs-vswitchd` (the `service openvswitch-switch start` quirk may start only ovsdb-server); after a VM restart re-run `scripts/host/load-ovs-kernel-modules.sh`. |
| `emulation: image … missing` / `adapter: image … missing` | `labctl build` first (§4.1). |
| Leaked bridges/netns/veths after an abnormal stack death | `./scripts/labctl adapter leaks` to see the surface; `adapter down`/`emulation down` sweep lab-named resources (`R1-4`, `T-R1-4`, `H-R1-4` prefixes) automatically; manual fallback: `sudo mn -c` + `sudo ovs-vsctl --if-exists del-br <bridge>`. |
| ONOS apps missing after container recreation | Expected (A3 semantics): `labctl up` re-installs them idempotently; or `labctl validate` V2. |
| Karaf cache bloat / stale OAR state | `labctl down` purges `<vol>/cache/**` only (exact scope, runbook §9 item 8). For full state loss use `labctl reset` `[DESTRUCTIVE]`. |
| `python3: command not found` (this host) | `export PATH="/tmp/opencode/le-venv/bin:$PATH"` (§1.1). |
| REST `/rules?node=X` returns HTTP 500 | Upstream-broken at this pin (restRulesHandler TypeError). Use `labctl emulation dump rules` (OVS flow tables) instead. |
| linkcalc exit 2 | Invalid input — the message names the schema/route/unit/profile problem; fix the scenario YAML (exit 2 is input validation, not an engineering verdict). |
| linkcalc says `indeterminate` | Read the status reasons: they name each missing input. That is the contract — missing inputs are never invented and never scored as pass. Supply the field or accept indeterminate. |

**Cleanup invariants:** the lab's resource namespace is unambiguous — OVS
bridges `R1..R4` / `T-R1..T-R4`, veths `(R|T-R|H-R)[1-4]-(wdm|eth)`,
containers `sdon-lab-*`. `reset` deletes only `lab-*` bridges and only via
the documented paths. Never prune Docker resources globally; never delete
volumes outside `reset`'s documented scope.

---

## Appendix A — Verification log (2026-12-28, this checkout @ `b7afeed`)

Environment facts established first: no `python3` on default PATH (venv
`/tmp/opencode/le-venv`: CPython 3.12.16, pytest 9.2.0, PyYAML 6.0.5);
Docker daemon 29.10.2-3 + Compose v2.40.3 running; **zero lab images**;
`gnpy`/`mininet_optical` not importable on host; `.env` created from
`.env.example` during this session.

| # | Command | Exit | Result |
|---|---|---|---|
| 1 | `./scripts/labctl help` | 0 | usage printed |
| 2 | `./scripts/labctl status` (no `.env`) | 1 | `ERROR: .env missing` |
| 3 | `cp .env.example .env` | 0 | pins file created (gitignored) |
| 4 | `./scripts/labctl status` (`.env`, stack down) | 1 | services `absent`; ONOS/gnpy probes FAIL; emulator `INFO no topology running`; `HEALTH: OK` foundation line |
| 5 | `./scripts/labctl validate` (`.env`, stack down) | 1 | `FAIL: stack not fully up … run 'labctl up' first` |
| 6 | `./scripts/labctl adapter status` | 1 | `sdon-lab-adapter not running` |
| 7 | `./scripts/labctl topology validate topology/reference-diamond.yaml` | 0 | `VALIDATE RESULT: PASS (0 errors)`; sha256 `f639873f…` |
| 8 | `./scripts/labctl linkcalc budget engineering/scenarios/exams/exam-v-g655-700km.yaml` | 0 | `infeasible` — residual margin −286.4 dB |
| 9 | `./scripts/labctl linkcalc reach engineering/scenarios/exams/exam-b-pon-6km.yaml` | 0 | `indeterminate` — named missing inputs, none invented |
| 10 | `./scripts/labctl linkcalc reach engineering/scenarios/exams/exam-v-g655-700km.yaml` | 0 | `indeterminate` (same honest semantics) |
| 11 | `./scripts/labctl linkcalc all engineering/examples/worked-profile/scenarios/demo-vendor-x-20km.yaml --catalog engineering/examples/worked-profile/catalog` | 0 | six-section envelope; budget `feasible` |
| 12 | `./scripts/labctl orchestrate status` | 0 | empty ledger JSON + `__schema__` manifest |
| 13 | `python3 experiments/fault_inject.py selfcheck` | 0 | `PROBE SELFCHECK: PASS (5 synthetic cases)`; `HARNESS SELFCHECK: PASS` |
| 14 | `bash observability/tests.sh` | 0 | `PHASE9 TESTS: PASS` |
| 15 | `bash experiments/tests.sh` | 0 | `TESTS: PASS` |
| 16 | `python3 observability/validate_schemas.py` | 0 | `VALIDATOR RESULT: PASS (all valid)` |
| 17 | `bash engineering/tests/run_all.sh` | 0 | **448 passed / 0 failed / 2 skipped / 0 xfailed** (17:03:42–17:04:09 UTC) |
| 18 | `./scripts/labctl doctor --quick` | 1 | **FAIL** (17:03:18–17:04:45 UTC): ONOS image pull + isolated startup + authenticated REST **PASS** (digest = `.env` pin); preflight FAILs: `lsmod`/`modprobe`/`ovs-vsctl` not installed; SKIP: Mininet-Optical source install (`--quick`); foundation FAIL: OVS kernel module; ports 8181/8101/8080/8077/9090/3000 free; Docker + Compose PASS |

Also checked: `qot/worker_http.py` cannot run on host (imports `qot.worker`
→ `gnpy.*` at module load) — container-only, as documented in §9.

## Appendix A2 — Session 2: host re-qualification + full stack verification (2026-12-28)

Every `[STACK]` feature from session 1 was installed, built, brought up and
exercised live. Host deps installed per the Phase 0 recipe (kmod, zstd,
openvswitch-switch, linux-modules-6.8.0-1073-azure, python3 3.12.3, PyYAML,
pytest); OVS kernel modules loaded via the documented BTF-stripped script;
new artifacts: `scripts/setup-ubuntu-host.sh` (idempotent installer, exit 0
tested twice) + `docs/INSTALL-UBUNTU.md`. Full command log with timestamps,
exit codes and evidence-file mappings:
`evidence/host-requalify-2026-12-28/COMMANDS.md`. Historical evidence
(`evidence/phase5|phase7|phase8|phase8b/`) was copied to
`evidence/host-requalify-2026-12-28/pre-run-backup/` before any suite could
regenerate it.

| # | Verification | Exit | Result |
|---|---|---|---|
| A2-1 | `labctl doctor` (FULL) | 0 | **DOCTOR RESULT: PASS** — 0 failures/skips/warnings: hello-world, namespace+veth, GNPy 3.0.1 isolated install/import, ONOS isolated startup + authenticated REST (digest = `.env` pin), Mininet-Optical isolated source install + import |
| A2-2 | `labctl build` | 0 | `sdon-lab/optical-emulator:local` (`eb5977592e9b…`, 1.89 GB, 194 s) + `sdon-lab/gnpy:local` (`bcf766a27de1…`, 768 MB, 65 s), sequential |
| A2-3 | `labctl up` | 0 | 5 services healthy + running, digests match pins; both lab OARs installed ACTIVE (driver → emulatorConfig cascade verified) |
| A2-4 | `labctl validate` (V1–V5) | 0 | **VALIDATE RESULT: PASS** — 12 probes: ONOS REST 200 (171 apps); OARs ACTIVE + 5-app cascade + 405 negative control; gnpy worker (malformed POST → 400); emulator (mnoptical import, mn 2.3.1b4, ovs-vsctl 3.3.9, host OVSDB via mounted socket); emulator→ONOS REST over shared netns; identical listen-socket sets (24 listeners) |
| A2-5 | QoT worker: `/health` + real `POST /evaluate` + `orchestrate probe` | 0 | health: gnpy 3.0.1, model `7b2b6ee2…`, diamond-v1 `29a0edd4…`; tmpl-primary-r1-r4 → **feasible=true, GSNR 21.72 dB, OSNR 21.91 dB, Q-margin 3.86 dB**; probe: worker identity OK + all 5 trx modes feasible/policy_ok |
| A2-6 | Emulation lifecycle | 0 ×6 | `up` (REST ready ~10 s) → `status` (8 bridges) → `dump topology` (full 13-link diamond) / `dump monitors` (`{}` at baseline — generated artifact creates no amp monitors, runtime note) / `dump rules` (OVS flows; REST `/rules` upstream-broken at this pin, as documented) / `dump signal` (0 block-flows, empty OSNR — no lightpath yet) → `down` (no bridges/netns/lab-veths/container remain) |
| A2-7 | Adapter manual cycle | 0 | `up` healthy ~10 s; `provision T-R1 T-R4 1` → PROVISIONED ~4 s, onos_sync OK, real T-R4 signal (OSNR 27.53 dB, GoSNR 26.80, ASE/NLI present); full audit trail ADAPTER_START → DEVICE_CONFIGS_PUSHED ×4 → ACCEPTED → PROVISIONING → ONOS_SYNC_OK → PROVISIONED; `cancel` → CANCELLED with rollback; `down` + `leaks`: 0 bridges/netns/lab-veths |
| A2-8 | Fault type 4 (`fault_inject.py type4`) | 1 then 0 | run 1 honest FAIL: PF-3 (optical continuity during `sb_down`) needs an active lightpath — PF-1/2/4/5 passed, adapter self-cleared; re-provisioned → run 2 **PASS** (all 5 criteria). Both runs preserved (`faults/`, `faults-run2/`) |
| A2-9 | Phase 5 suite (`labctl adapter test`) | 0 | **PASS 40 / FAIL 0 — RESULT: PASS**: preconditions, baseline, app inventory (REST + Karaf CLI), integration, idempotent re-request, cancel + rollback, timeout blackhole + bounded FAILED + rollback, mid_fail partial rollback, southbound-down clean failure, ONOS restart → ONOS_RECONCILED (registrations + optical path intact), events audit, leak-free teardown, full `labctl down` |
| A2-10 | Orchestrator manual cycle | 0 ×5 | `submit T-R1→T-R4 slot 1` → **ACTIVE** via RECEIVED → VALIDATED → CANDIDATES_COMPUTED (K=3, loop_free=4, provisionable=2) → QOT_EVALUATED (ranked R1-R2-R4, R1-R3-R4) → RESOURCE_RESERVED (**before** ONOS call) → PROVISIONING → ACTIVE; `release` → released, 0 reservations; `reconcile` → **verdict: coherent** (4/4 ONOS registrations) |
| A2-11 | Phase 7 suite (`labctl orchestrate test`) | 0 | **PASS 32 / FAIL 0 — RESULT: PASS**: grid enforcement, QoT-infeasible policy, happy-path ACTIVE, contention, rollback, restart reconciliation + leak checks; world clean after |
| A2-12 | Phase 9 pilot (`experiments/p9_pilot.py`) | 0 | **PILOT: PASS — run recorded, sealed, checksum-verified** (`p9-pilot-20261228T180337Z`, sealed 18:04:41Z): A5 happy restoration as recorded run — outcome **restored**, detection 500.5 ms, probe-verified interruption 717.2 ms, total restoration 38.06 s, criteria 3/3; driver cases reset/baseline/run exit 0; manifest.yaml auto-derived, report.md, SHA256SUMS, .sealed |
| A2-13 | Fault harness `all` + `probe` | 1 then 0 / 2 then 0 | host attempt for `all` honest FAIL (`ModuleNotFoundError: mininet` — types 1–3 need the emulator image; §11.1 now documents the container invocation); container run: **PHASE8 HARNESS RESULT: PASS (4/4 type runs)** — span-cut, EDFA gain, node-unavailable ×2; `probe`: **exit 0**, delLink support finding recorded (first attempt exit 2 = operator error, `--hold-s` not accepted by `probe`) |
| A2-14 | Phase 8b suite (`phase8b_suite.sh`) | 0 | **ALL CHECKS PASSED — 17/0** (run stamp `20261228T180852Z`): failure-restoration cases, leak checks, teardown with canonical adapter restored; historical run stamp preserved |
| A2-15 | Engineering campaign re-run | 0 | **450 passed / 0 failed / 0 skipped** — session-1's 2 Docker-probe skips now execute (integration/adapters 43→45) |
| A2-16 | Offline suites re-run | 0 ×2 | `observability/tests.sh` + `experiments/tests.sh` both PASS (38 PASS lines; validator + harness self-checks) |

Honest-fail inventory (all root-caused, none a lab defect): A2-8 run 1
(precondition: no active lightpath), A2-13 host attempt (mininet is
container-only), A2-13 `probe --hold-s` (flag not accepted). Each failed run
was preserved, never re-labelled.

## Appendix B — Blocked features and exact prerequisites

Session-1 record kept verbatim below (no deletion), with the session-2
resolution status appended. As of 2026-12-28 (session 2) **every row is
RESOLVED** — see Appendix A2 for the verifying runs.

| Feature | Blocked because | Prerequisite to unblock | Session-2 status |
|---|---|---|---|
| `build`, `up`, `down`, `reset`, `logs`, `validate` (stack-dependent parts) | Zero lab images on this host (`sdon-lab/optical-emulator:local`, `sdon-lab/gnpy:local` absent); ONOS/prom/grafana base images are digest-pulled on `up` | Network egress + `./scripts/labctl build` then `./scripts/labctl up` | **RESOLVED** — A2-2/3/4/9 (build 0, up 0, validate PASS, `labctl down` verified inside phase-5 teardown) |
| `emulation up/status/dump/down`, `adapter up/…` | Images missing **and** host OVS tooling absent (`lsmod`, `modprobe`, `ovs-vsctl` not installed in this VM; kernel module not loaded) | Qualified Ubuntu host (§3 full doctor) or install OVS userspace here; load modules; both OVS daemons running | **RESOLVED** — A2-1 (doctor PASS), A2-6/7 (full lifecycles; `scripts/setup-ubuntu-host.sh` + `docs/INSTALL-UBUNTU.md` now automate the host side) |
| QoT worker on host | `gnpy` module not importable on host | Run inside `sdon-lab/gnpy:local` (compose `gnpy` service) | **RESOLVED as designed** — A2-5 (worker verified in-container; host-import limitation is architectural, unchanged) |
| `orchestrate submit/release/probe/test`, `adapter test`, `orchestrate test`, `phase8b_suite.sh`, `p9_pilot.py`, `fault_inject all/probe/type4`, campaign executors | Need adapter + QoT worker + ONOS live | Full stack up (§4.2) | **RESOLVED** — A2-5/7/8/9/10/11/12/13/14; campaign executors remain a separate dispatch by design |
| Engineering adapter Docker probes (2 skips in run_all) | Images absent | `labctl build` (probes then run; skips are environment-reason, never silent) | **RESOLVED** — A2-15 (450/0/0; both probes execute) |
| Full `doctor` PASS verdict | `--quick` skips always count NOT_QUALIFIED; OVS tooling missing here | Full doctor on a host with OVS installed | **RESOLVED** — A2-1 (DOCTOR RESULT: PASS, 0 failures/skips) |

Remaining known limitations (not blockers, documented behaviour): OVS kernel
modules do not survive a VM/devcontainer restart — re-run
`scripts/host/load-ovs-kernel-modules.sh` (or `scripts/setup-ubuntu-host.sh`)
before emulation work; mnoptical REST `/rules?node=X` returns HTTP 500 at
this pin — use `labctl emulation dump rules` (OVS flow tables) instead;
`fault_inject all/probe` require the emulator-image container invocation
(§11.1), never host python.

---

*End of runbook. Generated 2026-12-28 from source inspection + live
verification against commit `b7afeed`; every `[OK]` claim above has a row in
Appendix A. Session 2 (same day): host re-qualified and every `[STACK]`
feature executed live — Appendix A2 + `evidence/host-requalify-2026-12-28/`.*
