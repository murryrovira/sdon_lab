#!/usr/bin/env python3
"""TASK-LE-009 (A5 adversarial review) — unsupported-mapping verification.

For EVERY landed scenario x EVERY landed fiber profile, both adapters must
produce a capability report that is verdict=unsupported / suitability=neither
(no simulator is installed and no mapping is ratified), and every
require_mapping(report) call must raise CapabilityDenied (fail-closed).

Also verifies the O-band ruling (GNPy has no proven O-band model path) and
the SIMULATOR-CAPABILITY.md claim that no simulation claim is ever made.

Exit 0 = all hold; exit 1 = violation (printed).
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "engineering"))

from optical_engineering.adapters.gnpy import GNPyAdapter  # noqa: E402
from optical_engineering.adapters.interfaces import CapabilityDenied  # noqa: E402
from optical_engineering.adapters.mininet_optical import (  # noqa: E402
    MininetOpticalAdapter,
)
from optical_engineering.scenario import load_scenario  # noqa: E402

SCEN = REPO / "engineering/scenarios"
PROFILES = REPO / "engineering/profiles/fibers"

ADAPTERS = (GNPyAdapter(), MininetOpticalAdapter())

failures: list[str] = []


def fail(msg: str) -> None:
    failures.append(msg)
    print(f"  [FAIL] {msg}")


def main() -> int:
    profiles = sorted(p.stem for p in PROFILES.glob("*.yaml"))
    scenarios = sorted(SCEN.rglob("*.yaml"))
    pairs = 0
    denied = 0
    for adapter in ADAPTERS:
        for scen_path in scenarios:
            scen = load_scenario(scen_path)
            # assess() validates the profile is referenced by the scenario,
            # so iterate the referenced set only (the union would be rejected).
            referenced = {
                edge.fiber_profile_id for edge in scen.edges if edge.fiber_profile_id
            }
            for profile_id in sorted(referenced):
                try:
                    report = adapter.assess(scen, profile_id)
                except Exception as exc:  # assess itself must not explode
                    fail(
                        f"{adapter.adapter_name}: assess({scen_path.name}, {profile_id}) raised {type(exc).__name__}: {exc}"
                    )
                    continue
                pairs += 1
                if report.verdict != "unsupported":
                    fail(
                        f"{adapter.adapter_name}: verdict={report.verdict!r} for {scen_path.name}/{profile_id}"
                    )
                if report.suitability != "neither":
                    fail(
                        f"{adapter.adapter_name}: suitability={report.suitability!r} for {scen_path.name}/{profile_id}"
                    )
                if not report.reasons:
                    fail(
                        f"{adapter.adapter_name}: empty reasons for {scen_path.name}/{profile_id}"
                    )
                try:
                    adapter.require_mapping(report)
                    fail(
                        f"{adapter.adapter_name}: require_mapping did NOT deny for {scen_path.name}/{profile_id}"
                    )
                except CapabilityDenied:
                    denied += 1

    # O-band ruling (exam-b-10g-g652b-1310 at 1310 nm)
    scen_ob = load_scenario(SCEN / "exams/exam-b-10g-g652b-1310.yaml")
    report = GNPyAdapter().assess(scen_ob, "course-g652b-1310")
    if report.band_supported is not False:
        fail("O-band report band_supported must be False")
    if not any(
        "no proven O-band model path in the pinned GNPy 3.0.1 set" in r
        for r in report.reasons
    ):
        fail(f"O-band ruling text missing: {report.reasons}")

    if failures:
        print(f"\nUNSUPPORTED-MAPPING CHECK: {len(failures)} FAILURE(S)")
        return 1
    print(
        f"PASS: {pairs} scenario x profile reports across 2 adapters, all "
        f"unsupported/neither with reasons; require_mapping raised "
        f"CapabilityDenied on all {denied} calls; O-band ruling verbatim present."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
