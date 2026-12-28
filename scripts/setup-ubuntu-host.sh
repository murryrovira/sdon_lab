#!/usr/bin/env bash
# setup-ubuntu-host.sh — install everything the SDON lab needs on an Ubuntu host.
#
# Docker-preferred design: ONOS, the GNPy worker, the Mininet-Optical emulator
# and the telemetry stack all run as Docker images (pulled/built by labctl and
# compose.yaml — see docs/INSTALL-UBUNTU.md §2). Only what CANNOT be
# containerized is installed natively here:
#   - the Open vSwitch kernel datapath + ovsdb-server/ovs-vswitchd
#     (the emulation/adapter containers mount the host OVS socket by design),
#   - python3 + PyYAML (scripts/labctl shells out to python3),
#   - kmod/zstd/binutils (used by scripts/host/load-ovs-kernel-modules.sh).
#
# Idempotent: safe to re-run; every step detects what is already in place.
#
# Usage:
#   bash scripts/setup-ubuntu-host.sh [--skip-docker] [--extras]
#     --skip-docker   do not install/enable Docker (assume it is managed
#                     elsewhere, e.g. a devcontainer platform feature)
#     --extras        also install diagnostic tools (ethtool, tcpdump, psmisc,
#                     lsof, sysstat, iperf3) used by the observability phases
#
# After this script: run the qualification + bring-up sequence printed at the
# end (doctor -> build -> up -> validate). Full guide: docs/INSTALL-UBUNTU.md.
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

log()  { printf '[%s] %s\n' "$(date -u +%FT%TZ)" "$*"; }
die()  { log "ERROR: $*" >&2; exit 1; }

SKIP_DOCKER=0
EXTRAS=0
for arg in "$@"; do
  case "$arg" in
    --skip-docker) SKIP_DOCKER=1 ;;
    --extras)      EXTRAS=1 ;;
    -h|--help)     sed -n '2,22p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) die "unknown argument: $arg (see --help)" ;;
  esac
done

SUDO=""
if [[ $EUID -ne 0 ]]; then
  command -v sudo >/dev/null 2>&1 || die "not root and sudo unavailable — run with sudo"
  sudo -n true 2>/dev/null || die "passwordless sudo required for unattended setup (preflight assumes the same)"
  SUDO="sudo"
fi

# ------------------------------------------------------------- 0. OS check --
log "== 0. host identity =="
[[ -r /etc/os-release ]] || die "/etc/os-release unreadable — is this Ubuntu?"
. /etc/os-release
log "OS: ${PRETTY_NAME:-unknown} | kernel: $(uname -r) | arch: $(uname -m)"
[[ "${ID:-}" == "ubuntu" ]] || log "WARN: not Ubuntu (${ID:-?}) — package names below may differ; the lab is pinned to Ubuntu 24.04 LTS"
[[ "$(uname -m)" == "x86_64" ]] || log "WARN: reference target is amd64; validate images/deps on this arch"

# ------------------------------------------------------- 1. apt core deps ---
log "== 1. apt core packages =="
KVER="$(uname -r)"
$SUDO apt-get update -qq

CORE_PKGS=(
  # labctl + preflight required commands
  python3 python3-pip python3-yaml python3-pytest
  jq iproute2 curl git
  # OVS kernel-datapath toolchain (load script: zstd decompress, objcopy BTF strip, insmod)
  kmod zstd binutils
  # OVS userspace + kernel module set for the RUNNING kernel
  openvswitch-switch "linux-modules-${KVER}"
)
if (( EXTRAS )); then
  CORE_PKGS+=(ethtool tcpdump psmisc lsof sysstat iperf3)
  log "extras requested: ${CORE_PKGS[*]: -8}"
fi

# The kernel-module package MUST match the running kernel exactly (vermagic).
cand="$($SUDO apt-cache policy "linux-modules-${KVER}" 2>/dev/null | awk '/Candidate/{print $2}')"
if [[ -z "$cand" || "$cand" == "(none)" ]]; then
  die "linux-modules-${KVER} is not available from apt. The OVS kernel datapath needs it (or openvswitch-dkms as an alternative — see docs/INSTALL-UBUNTU.md §4.3). On Codespaces/azure kernels this package exists in the Ubuntu archive."
fi

DEBIAN_FRONTEND=noninteractive $SUDO apt-get install -y -qq "${CORE_PKGS[@]}"
log "core packages installed"

for c in python3 lsmod modprobe insmod ovs-vsctl zstd objcopy jq ip curl git; do
  command -v "$c" >/dev/null 2>&1 || die "required command still missing after install: $c"
done
log "all required commands present: python3 $(python3 --version 2>&1 | awk '{print $2}'), $(ovs-vsctl --version 2>/dev/null | head -n1)"

# ------------------------------------------------------------- 2. Docker ----
if (( SKIP_DOCKER )); then
  log "== 2. Docker: skipped (--skip-docker) =="
elif docker info >/dev/null 2>&1; then
  log "== 2. Docker: already operational — $(docker version --format '{{.Server.Version}}' 2>/dev/null) =="
else
  log "== 2. Docker: installing Engine + Compose plugin (official Docker apt repo) =="
  $SUDO install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
    | $SUDO tee /etc/apt/keyrings/docker.asc >/dev/null
  $SUDO chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
https://download.docker.com/linux/ubuntu ${VERSION_CODENAME:-noble} stable" \
    | $SUDO tee /etc/apt/sources.list.d/docker.list >/dev/null
  $SUDO apt-get update -qq
  DEBIAN_FRONTEND=noninteractive $SUDO apt-get install -y -qq \
    docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  # Start + enable only where systemd is PID-1 infrastructure (never inside a
  # devcontainer, where the platform provides the daemon).
  if [[ -d /run/systemd/system ]] && command -v systemctl >/dev/null 2>&1; then
    $SUDO systemctl enable --now docker
  fi
  docker info >/dev/null 2>&1 || die "Docker installed but daemon unreachable — check 'systemctl status docker' / container runtime config"
  log "Docker installed: $(docker version --format '{{.Server.Version}}')"
fi
docker compose version >/dev/null 2>&1 || log "WARN: 'docker compose' plugin not available — labctl stack verbs need Compose v2"

# docker-group membership so the invoking user can run docker without sudo
DOCKER_USER="${SUDO_USER:-${USER:-}}"
if [[ -n "$DOCKER_USER" ]] && id -nG "$DOCKER_USER" 2>/dev/null | tr ' ' '\n' | grep -qx docker; then
  log "user $DOCKER_USER already in docker group"
elif [[ -n "$DOCKER_USER" ]] && getent group docker >/dev/null; then
  $SUDO usermod -aG docker "$DOCKER_USER"
  log "added $DOCKER_USER to docker group — log out/in (or 'newgrp docker') for it to take effect"
fi

# --------------------------------------------------------------- 3. .env ----
if [[ -f .env ]]; then
  log "== 3. .env present (digest pins) — keeping =="
else
  cp .env.example .env
  log "== 3. created .env from .env.example (gitignored; digest pins; no secrets) =="
fi

# ------------------------------------------------- 4. OVS kernel datapath ----
log "== 4. OVS kernel modules (reusing scripts/host/load-ovs-kernel-modules.sh) =="
# Why this script and not plain modprobe: the azure/Codespaces kernel's BTF
# validation rejects the stock openvswitch/nsh/nf_conncount modules with
# -EINVAL; the load script insmods BTF-stripped copies (objcopy) and then
# starts ovsdb-server + ovs-vswitchd and runs a dataplane readiness probe.
# The load does NOT survive a VM restart — re-run this script after restarts.
bash scripts/host/load-ovs-kernel-modules.sh || die "OVS kernel datapath setup failed — see docs/INSTALL-UBUNTU.md §4 (troubleshooting)"

# ----------------------------------------------------------- 5. summary ----
log "== 5. host setup complete =="
cat <<EOF

Next steps (qualification + bring-up):
  ./scripts/labctl doctor        # FULL qualification (several minutes; any SKIP => NOT_QUALIFIED)
  ./scripts/labctl build         # build sdon-lab/optical-emulator:local + sdon-lab/gnpy:local
  ./scripts/labctl up            # compose up --wait + install the two lab OARs
  ./scripts/labctl validate      # V1-V5 foundation gate
  ./scripts/labctl status        # service inventory + REST probes

Offline features need nothing above:
  ./scripts/labctl linkcalc all engineering/examples/worked-profile/scenarios/demo-vendor-x-20km.yaml --catalog engineering/examples/worked-profile/catalog

Guide: docs/INSTALL-UBUNTU.md | Feature runbook: docs/lab-features-runbook.md
EOF
