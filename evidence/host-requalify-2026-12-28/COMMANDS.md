# Host re-qualification + stack-dependent feature test — 2026-12-28

Task: install host dependencies, re-qualify the host, build the lab images,
bring the stack up, and test every stack-dependent feature that was
environment-blocked in the previous verification pass (see
`docs/lab-features-runbook.md` Appendix B). New artifacts authored this
session: `scripts/setup-ubuntu-host.sh` + `docs/INSTALL-UBUNTU.md`.

Host: GitHub Codespace devcontainer, Ubuntu 24.04.5 LTS, kernel
6.8.0-1073-azure, Docker 29.10.2-3, Compose v2.40.3, 4 vCPU / 15.6 GiB.
Repo at commit `b7afeed` (+ working-tree changes from this session).

## Environment drift resolved this session

The previous session's host had lost: host `python3` (no default PATH),
`kmod`, `zstd`, `openvswitch-switch`, `linux-modules-6.8.0-1073-azure`,
and the loaded OVS kernel modules (`/lib/modules` was empty; openvswitch
not in `/proc/modules`). Reinstalled per the Phase 0 recipe recorded in
`evidence/environment/codespaces-01/assessment.md` (deviations 3–4):

```
sudo apt-get update
sudo apt-get install -y kmod zstd openvswitch-switch \
  linux-modules-6.8.0-1073-azure python3 python3-pip python3-yaml python3-pytest
bash scripts/host/load-ovs-kernel-modules.sh
```

Result: BTF-stripped `nf_conncount`/`nsh`/`openvswitch` modules loaded,
OVS daemons started, dataplane readiness probe PASSED
(`openvswitch 217088 0`, `nsh 12288 1 openvswitch`, `nf_conncount 24576 1
openvswitch`; "OK: openvswitch kernel module loaded, OVS daemons
responsive, dataplane probe passed", exit 0).

Historical evidence protection: `evidence/phase5/`, `evidence/phase7/`,
`evidence/phase8b/` were copied to `pre-run-backup/` BEFORE any suite run
(the phase suites wipe + regenerate their evidence dirs by design; the
no-deletion rule is honoured via these backups).

## Command log

| # | Command | Exit | Result |
|---|---|---|---|
| 1 | `apt-get install` core set (kmod, zstd, openvswitch-switch, linux-modules-6.8.0-1073-azure, python3, python3-pip, python3-yaml, python3-pytest) | 0 | installed; python3 3.12.3 on default PATH |
| 2 | `bash scripts/host/load-ovs-kernel-modules.sh` | 0 | modules loaded (BTF-stripped), daemons up, dataplane probe PASS |
| 3 | `bash scripts/setup-ubuntu-host.sh` (idempotency test of the new installer) | 0 | all phases detected existing state; clean pass |
| 4 | `./scripts/labctl doctor` (FULL) | 0 | **DOCTOR RESULT: PASS** — 0 failures, 0 skips: hello-world, namespace+veth, GNPy 3.0.1 isolated install/import, ONOS isolated startup + authenticated REST, Mininet-Optical isolated source install (make depend/install + import) all PASS (17:47:44–17:50:09Z) → 01-doctor-full.txt |
| 5 | `./scripts/labctl build` | 0 | **both images built**: `sdon-lab/optical-emulator:local` (sha256:eb5977592e9b…, 1.89 GB, 194 s) + `sdon-lab/gnpy:local` (sha256:bcf766a27de1…, 768 MB, 65 s), sequential as designed → 02-build.txt |
| 6 | `./scripts/labctl up` | 0 | **all 5 services healthy + running** (onos digest = `.env` pin, optical-emulator `eb5977592e9b`, gnpy `bcf766a27de1`, prometheus + grafana digest-pinned); both lab OARs installed + ACTIVE (driver first, cascade verified) → 03-up.txt |
| 7 | `./scripts/labctl validate` | 0 | **VALIDATE RESULT: PASS** — V1 ONOS REST 200 (171 apps); V2 both OARs ACTIVE (idempotent) + 5-app cascade + V2b 405 negative control; V3 gnpy worker (malformed POST → 400); V4 emulator (mnoptical import, mn 2.3.1b4, ovs-vsctl 3.3.9, host OVSDB via mounted socket); V5a emulator→ONOS REST 200 over shared netns; V5b identical listen-socket sets (24 listeners) → 04-validate.txt |
| 8 | QoT worker `/health` + `POST /evaluate` + `labctl orchestrate probe` | 0 | health: gnpy 3.0.1, model `7b2b6ee2…`, topology diamond-v1 `29a0edd4…`; real evaluate (tmpl-primary-r1-r4): **feasible=true, GSNR 21.72 dB, OSNR 21.91 dB, Q-margin 3.86 dB**; probe: worker_identity_ok=true + all 5 trx modes feasible/policy_ok → 05-qot-health.txt |
| 9 | emulation lifecycle: `up` → `status` → `dump topology/monitors/rules/signal` → `down` | 0 ×6 | **full cycle clean**: REST ready ~10 s; 8 bridges (R1-4, T-R1-4); topology dump = full 13-link diamond; monitors `{}` at baseline (generated artifact creates no amp monitors — runtime note); rules via OVS flows (REST /rules upstream-broken, as documented); signal: 0 block-flows, empty OSNR (no lightpath yet); down: "no bridges/netns/lab-veths/container remain" → 06-emulation.txt |
| 10 | adapter manual cycle: `up` → `status` → `provision T-R1 T-R4 1` → `dump` → `events` → `cancel` → fault type4 ×2 → `down` → `leaks` | 0 (type4 run 1: 1) | **manual cycle clean**: healthy ~10 s; PROVISIONED ~4 s with onos_sync OK + real T-R4 signal (OSNR 27.53 dB, GoSNR 26.80, ASE/NLI present); full audit trail (ADAPTER_START → DEVICE_CONFIGS_PUSHED ×4 → ACCEPTED → PROVISIONING → ONOS_SYNC_OK → PROVISIONED; cancel → PATH_FAILED/ROLLBACK_DONE/PATH_CANCELLED with mirror-sweep rollback ok). Type4 fault: run 1 **FAIL exit 1 — precondition honest-fail** (PF-3 needs an active lightpath for gOSNR during sb_down; PF-1/2/4/5 passed, adapter self-cleared); re-provisioned → run 2 **PASS exit 0** (all 5 criteria incl. PF-3 optical-continuity). Both runs preserved (`faults/`, `faults-run2/`). down: no leftovers; leaks: 0 bridges/netns/lab-veths (only compose stack) → 07-adapter.txt |
| 10b | `labctl adapter test` (Phase 5 suite, 11 sections) | 0 | **PASS 40 / FAIL 0 — RESULT: PASS** (18:01:51Z): preconditions, baseline, app inventory (REST + Karaf CLI), integration (PROVISIONED, emulator + ONOS verified), idempotent re-request, cancel + rollback, timeout blackhole + bounded FAILED + rollback, mid_fail partial rollback, southbound-down clean failure, ONOS container restart → ONOS_RECONCILED (registrations intact, optical path intact), events audit, leak-free teardown, full `labctl down` teardown; `evidence/phase5/` regenerated (historical copy in `pre-run-backup/`) → 07b-phase5-suite.txt |
| 11 | orchestrator manual cycle: `submit T-R1→T-R4 slot 1` → `status` → `release` → `status` → `reconcile` | 0 ×5 | **admission pipeline verified**: submit → `final_state: ACTIVE` via full chain RECEIVED → VALIDATED → CANDIDATES_COMPUTED (K=3, loop_free=4, provisionable=2) → QOT_EVALUATED (ranked R1-R2-R4, R1-R3-R4) → RESOURCE_RESERVED (**committed before ONOS call**) → PROVISIONING (serialized lock) → ACTIVE (adapter PROVISIONED + emulator verified); status: 1 service active / 2 live reservations; release → service `released`, 0 reservations; reconcile → **verdict: coherent** (4/4 ONOS ROADM registrations, no actions, no errors) → 08-orchestrator.txt |
| 11b | `labctl orchestrate test` (Phase 7 suite) | 0 | **PASS 32 / FAIL 0 — RESULT: PASS** (18:03:20Z): grid enforcement, QoT-infeasible policy, happy-path ACTIVE, contention, rollback, restart reconciliation + leak checks (no live/degraded services, no non-terminal requests, no live adapter paths, emulator rules empty, no receiver signal, fault mode none); `evidence/phase7/` regenerated (historical copy in `pre-run-backup/`) → 08b-phase7-suite.txt |
| 12 | Phase 9 pilot (`python3 experiments/p9_pilot.py --root evidence/host-requalify-2026-12-28/p9-runs`) | 0 | **PILOT: PASS — run recorded, sealed, checksum-verified** (run `p9-pilot-20261228T180337Z`, sealed 18:04:41Z, status PASSED): A5 Phase 8b happy restoration re-run as recorded run — restoration outcome **restored**, detection 500.5 ms, probe-verified service interruption 717.2 ms, total restoration 38.06 s, criteria **3/3**; driver cases reset/baseline/run all exit 0; artifacts: manifest.yaml (auto-derived), report.md, SHA256SUMS, .sealed, sanitize-report.json, raw/a5-driver verbatim transcripts → 09-p9-pilot.txt + p9-runs/ |
| 12b | `fault_inject.py all` — host attempt | 1 | **honest FAIL, root-caused**: `ModuleNotFoundError: No module named 'mininet'` — types 1–3 import mininet, which exists only in the emulator image; host python3 cannot run `all`/`probe` (module-level import is lazy so `type4`/`selfcheck` are host-safe). Runbook §11.1 updated with the verified container invocation. |
| 12c | `fault_inject.py all` — container invocation (privileged, host net, OVS socket + ro source mounts, evidence → `faults-all/`) | 0 | **PHASE8 HARNESS RESULT: PASS (4/4 type runs)**: type 1 span-cut (F-P8-001), type 2 EDFA gain impairment (F-P8-002), type 3 node-unavailable (F-P8-003 + F-P8-005) — all criteria green; evidence dirs 00-run / 01-type1-span-cut / 02-type2-edfa-gain / 03-type3-node-unavailable → 09b-fault-all.txt |
| 12d | `fault_inject.py probe` — container invocation (delLink support finding, own net lifetime) | 2 → 0 | first attempt exit 2: `unrecognized arguments: --hold-s 10` (probe takes no hold flag — operator error, not a lab defect); re-run without it: **exit 0**, support finding recorded (`===P8-90-SUPPORT-FINDING-DELLINK-END===`, evidence in `faults-probe/01-type1-span-cut/`) → 09c-fault-probe.txt |
| 12e | `bash orchestrator/tests/phase8b_suite.sh` | 0 | **PHASE 8B SUITE: ALL CHECKS PASSED — 17 passed / 0 failed** (run stamp `20261228T180852Z`, 18:08:52–18:10:27Z): failure-restoration cases + leak checks (no live reservations/services, no PROVISIONED adapter paths, destination monitor silent) + teardown (phase8b adapter down, no lab bridges/veths/container; canonical adapter restored); historical run stamp `20261217T031735Z` preserved alongside (runstamp design, no wiping) → 10-phase8b-suite.txt |
| 13 | `bash engineering/tests/run_all.sh` (Docker probes now runnable) | 0 | **450 passed / 0 failed / 0 skipped / 0 xfailed** — the 2 environment-reason Docker-probe skips from session 1 now EXECUTE (integration/adapters 43→45); identical suite otherwise; exit 0 → 10-engineering-suite.txt |
| 14 | `bash observability/tests.sh`, `bash experiments/tests.sh` | 0 ×2 | **both offline suites PASS**: observability (Phase 9 subsystem, synthetic data — no lab) exit 0; experiments (validator + harness self-checks: 5 protocol instances F-P8-001..005, measurement shape, probe selfcheck 5 synthetic cases, harness selfcheck) exit 0; 38 PASS lines total → 11-obs-exp.txt |

Results are appended to this file as each step completes. Nothing is
marked PASS unless the command actually exited 0 with the expected output.

## Artifact hashes (point-in-time, 2026-12-28 ~18:12Z)

```
7fb40ed2fa1bab7dc68f9fca2aacd58d47bbb6b3ad30a41a094652c7d24e4b6e  scripts/setup-ubuntu-host.sh
c97842e8b2b3b0a3d5c7fe1419dd5af8bc21ecaebab3aab5caad8125d0b37d97  docs/INSTALL-UBUNTU.md
a0a95af4514ea53bac99b7815c937154b702cf661e926858fc053b72ffd050ce  docs/lab-features-runbook.md
b8a8efdd05c3b0ec0702afcf5be32842c7c2856b564c5452237e4cf24f8b08ec  COMMANDS.md
87234e78115cd0ff3a00bd81f18a9691d37313ab5b4caa307b211c5b168c200a  01-doctor-full.txt
7423d5b5154f7dcb862a82e26e993e629e1b97723dd8520ec5f6bc7b1735182c  02-build.txt
ee8283ecb5d0789621d2593960d627744162f26c87e42f5c25e0cba1257fb419  03-up.txt
c4bd40a9504a9ab55b09161547ac46939434564ae601851898a721bb78a8def9  04-validate.txt
c9c9fb26c239190319002c694b899eec429378b532b4f5f25d07333a54d49963  05-qot-health.txt
b5c0cfe03de958964735be8a4be3b6ae7efa2ca97e478baaebe939970d2155f3  06-emulation.txt
ba5ce5820b12210a50fba39b470891b4f9bb72ee84a68f25c8ce152053a854f2  07-adapter.txt
5eb95a7a2a4eed1d7afe068779c4c062de4186237573af0716153d621e58764d  07b-phase5-suite.txt
a05bcaa31c53a1b7cf6bb539ff5507dd5f050bd21b1cb72cde6bec45cac2efcb  08-orchestrator.txt
ae98551c7cd04ecbadca41f522f5633752ebe10a3560bba06e9c07e0d0e82fcd  08b-phase7-suite.txt
d3063549e62080e964ca485a9e6734353216e2dec69897ca7a7f10f802c15da6  09-p9-pilot.txt
564d5f3fe25e1ad5795999a836c66203873a232140fc6e58627a7f78641162fc  09b-fault-all.txt
326d0a416dcbdc68bbb6bfdcc98dece0b4748f7a3dd66b0c66316567a3881d40  09c-fault-probe.txt
0cf29402836615c35d0179688598f9a350dbb7d876171ec7ff85307588f3d8aa  10-engineering-suite.txt
95ceeda6eeef8cc44b27dcf22f28006ae680948d36d4b5bf9814d30b02ae81a2  10-phase8b-suite.txt
45ecc165f4fd77c53b9edc394c670c31b34b760b70c389ce866b7da3a1d19856  11-obs-exp.txt
```

## Final world state (18:11:41Z)

- compose stack: 5 services healthy (onos/emulator/gnpy/prometheus/grafana, digests match pins)
- canonical adapter: UP, NB /api/v1/health 200; owns the 8 diamond bridges (R1-R4, T-R1-T4) + *-wdm* veths — expected live-lab state, not leaks
- emulation container: not running (adapter hosts its own mn net)
- lab left RUNNING for follow-up work; tear down with './scripts/labctl adapter down && ./scripts/labctl down' if not needed
- OVS kernel modules: loaded (do NOT survive VM restart — re-run scripts/host/load-ovs-kernel-modules.sh or scripts/setup-ubuntu-host.sh)
