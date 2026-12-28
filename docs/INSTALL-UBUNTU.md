# Installing the SDON lab on Ubuntu — guide

Target: **Ubuntu 24.04 LTS (Noble)**, x86_64. Verified 2026-12-28 on a GitHub
Codespace devcontainer (kernel `6.8.0-1073-azure`, Docker-in-Docker,
`privileged: true`) — the same host family the lab's Phase 0 assessment
recorded (`evidence/environment/codespaces-01/assessment.md`). The steps
below are the full recipe from an empty Ubuntu 24.04 host to a qualified,
running lab.

Companion script: **`scripts/setup-ubuntu-host.sh`** (idempotent; installs
everything except what Docker itself provides). Per-feature operation after
install: [`docs/lab-features-runbook.md`](lab-features-runbook.md); host
deployment history and image pins: [`docs/runbook.md`](runbook.md).

---

## 1. Quick path

```bash
git clone <repo> && cd sdon_lab
bash scripts/setup-ubuntu-host.sh          # or: sudo -E bash scripts/setup-ubuntu-host.sh
# follow the printed next steps:
./scripts/labctl doctor && ./scripts/labctl build && ./scripts/labctl up && ./scripts/labctl validate
```

Flags: `--skip-docker` (Docker already managed by the platform, e.g.
Codespaces/devcontainer), `--extras` (diagnostic tools: ethtool, tcpdump,
psmisc, lsof, sysstat, iperf3).

## 2. What runs where — the Docker-preferred split

| Component | Runs as | Why |
|---|---|---|
| ONOS controller 2.7 | Docker image (digest-pinned in `.env`) | pulled by `labctl up`; zero host install |
| GNPy 3.0.1 QoT worker | Docker image `sdon-lab/gnpy:local` | built by `labctl build`; `gnpy` is import-heavy — never install it on the host |
| Mininet + Mininet-Optical emulator | Docker image `sdon-lab/optical-emulator:local` (privileged, host-net) | built by `labctl build` |
| Prometheus / Grafana | Docker images (digest-pinned) | compose.yaml |
| **Open vSwitch kernel datapath + `ovsdb-server`/`ovs-vswitchd`** | **host-native (apt)** | the emulation/adapter containers **mount the host OVS socket** (`/var/run/openvswitch`) — the A3-proven shared-netns pattern. The kernel module needs host kernel access; it cannot live inside a container. This is the one deliberately non-containerized piece. |
| `python3` + PyYAML (+ pytest for suites) | host-native (apt) | `scripts/labctl` shells out to `python3`; the analytical subsystem needs only stdlib + PyYAML |
| kmod / zstd / binutils | host-native (apt) | tooling for the OVS module load script (§4) |

Nothing else touches the host. No lab-specific software is installed outside
these categories (Phase 0 rule, still honoured).

## 3. Manual steps (audit trail of what the script does)

### 3.1 apt core packages

```bash
sudo apt-get update
sudo apt-get install -y \
  python3 python3-pip python3-yaml python3-pytest \
  jq iproute2 curl git \
  kmod zstd binutils \
  openvswitch-switch linux-modules-$(uname -r)
```

| Package | Needed for |
|---|---|
| `python3`, `python3-yaml` | `labctl` (topology/linkcalc verbs shell out to `python3`); PyYAML parses profiles/scenarios/topology YAML |
| `python3-pytest` | test suites (`engineering/tests/run_all.sh`, `observability/tests.sh`, …) |
| `jq` | `labctl validate`, `adapter status/events` |
| `iproute2` (`ip`, `ss`) | namespace checks, port-conflict checks, veth sweeps |
| `curl`, `git` | preflight probes, image builds |
| `kmod` (`lsmod`/`modprobe`/`insmod`) | module state checks + load |
| `zstd`, `binutils` (`objcopy`) | decompress + BTF-strip kernel modules (§4) |
| `openvswitch-switch` | `ovs-vsctl`/`ovs-ofctl`, `ovsdb-server`, `ovs-vswitchd` |
| `linux-modules-$(uname -r)` | the kernel module **files** — must match the running kernel exactly (vermagic) |

> `linux-modules-$(uname -r)` must exist in your apt archive. On Codespaces /
> azure kernels (`6.8.0-*-azure`) it does. If your kernel is not in the
> archive, see §4.3 (DKMS alternative).

Optional diagnostics (used by the observability/experiment phases):
`sudo apt-get install -y ethtool tcpdump psmisc lsof sysstat iperf3`
(the script's `--extras` flag). `chrony` was installed on the reference host
but its daemon deliberately NOT started (no systemd in a devcontainer; the
platform manages the clock) — skip it unless you are on a physical host.

### 3.2 Docker Engine + Compose v2 (skip if Docker already works)

Official Docker apt repo (preferred — current Engine + Compose plugin):

```bash
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo tee /etc/apt/keyrings/docker.asc >/dev/null
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
  https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo $VERSION_CODENAME) stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
```

Archive-only alternative (no external repo): `sudo apt-get install -y
docker.io docker-compose-v2`. In a devcontainer/Codespace, Docker is usually
provided by the platform — use `--skip-docker` and just verify:
`docker info && docker compose version`.

### 3.3 Docker group + `.env`

```bash
sudo usermod -aG docker "$USER"     # then log out/in or `newgrp docker`
cp .env.example .env                # digest pins; gitignored; no secrets
```

The ONOS credential is the image's documented **public** default `onos:rocks`
— there are no secrets to configure anywhere in this lab.

## 4. Open vSwitch kernel datapath

### 4.1 Why a special load script exists

The lab's emulation needs the **kernel** OVS datapath (Mininet-Optical
bridges). On the azure/Codespaces kernel, the stock modules
(`openvswitch`, `nsh`, `nf_conncount`) are rejected at load with `-EINVAL`
because the kernel's BTF validation fails on their BTF sections
(`BPF: Invalid name_offset`). BTF is debug metadata only — the tested,
idempotent procedure is **`scripts/host/load-ovs-kernel-modules.sh`**: it
decompresses the package's `.ko.zst` modules, strips `.BTF`/`.BTF.ext` with
`objcopy`, `insmod`s the copies in dependency order, starts
`ovsdb-server` + `ovs-vswitchd`, and runs a dataplane readiness probe
(create/delete a throwaway bridge, require `ofport > 0`, with retries — the
first bridge add after a cold load can transiently fail with EINVAL).

On kernels without the BTF quirk the same script still works (stripping BTF
from a module that has none is a no-op), so it is the single load procedure
everywhere. Do not hand-roll `modprobe openvswitch` on azure/Codespaces
kernels.

### 4.2 Persistence

**The module load does NOT survive a VM/devcontainer restart.** After every
restart, before any emulation work:

```bash
bash scripts/host/load-ovs-kernel-modules.sh    # or re-run scripts/setup-ubuntu-host.sh
```

`labctl doctor` checks module state and fails loudly if it is missing.

### 4.3 If `linux-modules-$(uname -r)` is unavailable

Install `openvswitch-dkms` instead (builds the module against your kernel)
and ensure `linux-headers-$(uname -r)` is present; then the load script's
`/lib/modules/$(uname -r)/kernel/net/openvswitch/openvswitch.ko.zst`
precondition is met by the DKMS-built module (plain `modprobe openvswitch`
may then suffice; the load script remains harmless). Verify with:
`sudo ovs-dpctl show` (must list a `system` datapath).

### 4.4 Verify

```bash
lsmod | grep -E '^openvswitch|^nsh|^nf_conncount'
sudo ovs-vsctl show                 # daemon reachable
sudo ovs-dpctl show                 # kernel datapath present
```

## 5. Qualification + bring-up

```bash
./scripts/labctl doctor       # FULL host qualification (several minutes).
                              # Any SKIP counts as NOT_QUALIFIED — only the
                              # full doctor can exit 0. --quick is triage only.
./scripts/labctl build        # builds the two local images SEQUENTIALLY
./scripts/labctl up           # compose up --wait + idempotent OAR install
./scripts/labctl validate     # V1-V5 foundation gate (ONOS REST, OARs,
                              # gnpy worker, emulator, shared-netns proof)
./scripts/labctl status       # inventory + REST probes
```

Expected: `DOCTOR RESULT: PASS`, both images printed by `build`,
`VALIDATE RESULT: PASS`. Full semantics + failure modes:
[`docs/lab-features-runbook.md`](lab-features-runbook.md) §3–4.

## 6. Post-install feature verification

Offline first (no Docker/stack needed — proves the analytical subsystem):

```bash
./scripts/labctl topology validate topology/reference-diamond.yaml
./scripts/labctl linkcalc all \
  engineering/examples/worked-profile/scenarios/demo-vendor-x-20km.yaml \
  --catalog engineering/examples/worked-profile/catalog
bash engineering/tests/run_all.sh     # with images built, the 2 Docker-probe
                                      # skips become runnable probes
```

Then the stack-dependent cycle (each verified in the feature runbook):

```bash
curl -s http://127.0.0.1:8077/health | jq .          # QoT worker identity
./scripts/labctl orchestrate probe                    # real per-mode QoT table
./scripts/labctl emulation up && ./scripts/labctl emulation dump all
./scripts/labctl emulation down                       # verifies zero leftovers
./scripts/labctl adapter up
./scripts/labctl adapter provision T-R1 T-R4 1
./scripts/labctl adapter down
./scripts/labctl orchestrate submit --source T-R1 --destination T-R4 --slot 1
./scripts/labctl orchestrate status
./scripts/labctl orchestrate release --request-id <ID from submit output>
./scripts/labctl orchestrate reconcile
```

Suites (one command each): `labctl adapter test` (Phase 5),
`labctl orchestrate test` (Phase 7), `bash observability/tests.sh`,
`bash experiments/tests.sh`.

## 7. Troubleshooting

| Symptom | Fix |
|---|---|
| `labctl status/validate/up`: `ERROR: .env missing` | `cp .env.example .env` |
| doctor: `FAIL: OVS kernel module` | re-run `scripts/host/load-ovs-kernel-modules.sh` (VM restarted?) |
| `emulation/adapter: host OVS unreachable` | `ovsdb-server` AND `ovs-vswitchd` must both run — `service openvswitch-switch start` has been observed to start only ovsdb-server; use the load script or `sudo /usr/share/openvswitch/scripts/ovs-ctl start` |
| `linux-modules-<ver>` not in apt | §4.3 DKMS path |
| first OVS bridge add fails with EINVAL right after cold module load | known transient; the load script's probe retries and succeeds — wait and retry |
| `docker: permission denied` | docker group added — log out/in or `newgrp docker` |
| doctor `FAIL: port 8181/…` | stack already up, or port squatter — `labctl down` / free it; run doctor only while the stack is down |
| suite skips with "image … not present" | expected before `labctl build`; after build they run |
| pytest version differences | verified 2026-12-28: the lab suites pass identically on noble's apt pytest (7.4.4, Python 3.12.3: 448/0/2) and on pytest 9.2.0 in a venv — either path works |

## 8. References

- `evidence/environment/codespaces-01/assessment.md` — host assessment + approved deviations (BTF workaround, resource limits).
- `scripts/preflight-ubuntu.sh` — the 21-check qualification script reused by `labctl doctor`.
- `scripts/host/load-ovs-kernel-modules.sh` — the tested module-load procedure.
- `docs/runbook.md` — Phase 1/2 deployment history, image pins, port table.
- `docs/lab-features-runbook.md` — every feature's procedures + verification log.
