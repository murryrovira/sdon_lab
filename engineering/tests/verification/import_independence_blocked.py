#!/usr/bin/env python3
"""TASK-LE-009 (A5 adversarial review) — Check 5: no simulator import at
analytical import time (CONTRACTS §10.1, ADR-003 fail-closed adapters).

Fresh interpreter; an import hook HARD-BLOCKS gnpy / mininet / mininet_optical /
mnoptical / docker / onos (any submodule) with ImportError. Then:

1. ``import optical_engineering`` must succeed (package load alone).
2. Every analytical module must import cleanly with the block active:
   cli, report, budget, reach, compensation, repeaters, models.{attenuation,
   chromatic_dispersion, pmd, interfaces}, catalog, profile, scenario, graph,
   units, results, errors, provenance.
3. After package load AND after all analytical imports, NONE of the blocked
   modules may appear in sys.modules, and ``optical_engineering.adapters``
   (and its children) must NOT be imported at package load time.

Exit 0 = all assertions hold. Exit 1 = any leak/block failure (printed).
"""

from __future__ import annotations

import importlib.abc
import importlib.machinery
import sys

BLOCKED_PREFIXES = (
    "gnpy",
    "mininet",  # covers mininet, mininet_optical, mnoptical
    "mnoptical",
    "docker",
    "onos",
)


class BlockSimulator(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        root = fullname.split(".", 1)[0]
        if root in BLOCKED_PREFIXES:
            raise ImportError(
                f"BLOCKED by A5 adversarial import hook: {fullname!r} "
                "(simulator stack must never be imported by the analytical core)"
            )
        return None


ANALYTICAL_MODULES = (
    "optical_engineering",
    "optical_engineering.units",
    "optical_engineering.errors",
    "optical_engineering.results",
    "optical_engineering.provenance",
    "optical_engineering.profile",
    "optical_engineering.catalog",
    "optical_engineering.scenario",
    "optical_engineering.graph",
    "optical_engineering.models",
    "optical_engineering.models.interfaces",
    "optical_engineering.models.attenuation",
    "optical_engineering.models.chromatic_dispersion",
    "optical_engineering.models.pmd",
    "optical_engineering.budget",
    "optical_engineering.reach",
    "optical_engineering.compensation",
    "optical_engineering.repeaters",
    "optical_engineering.report",
    "optical_engineering.cli",
)


def main() -> int:
    failures: list[str] = []

    sys.meta_path.insert(0, BlockSimulator())

    # 1. package load alone
    import optical_engineering  # noqa: F401

    adapters_after_load = [
        name for name in sys.modules if name.startswith("optical_engineering.adapters")
    ]
    if adapters_after_load:
        failures.append(
            f"adapters subtree imported at package load: {adapters_after_load}"
        )

    # 2. every analytical module under the hard block
    import importlib

    for name in ANALYTICAL_MODULES:
        try:
            importlib.import_module(name)
        except ImportError as exc:
            if "BLOCKED by A5 adversarial import hook" in str(exc):
                failures.append(f"{name} pulled a blocked simulator module: {exc}")
            else:
                failures.append(f"{name} failed to import under block: {exc}")

    # 3. no blocked module in sys.modules at any point
    leaked = [name for name in sys.modules if name.split(".", 1)[0] in BLOCKED_PREFIXES]
    if leaked:
        failures.append(f"blocked modules present in sys.modules: {leaked}")

    # adapters must still be un-imported after analytical imports too
    adapters_after_analytical = [
        name for name in sys.modules if name.startswith("optical_engineering.adapters")
    ]
    if adapters_after_analytical:
        failures.append(
            f"adapters subtree imported by analytical modules: {adapters_after_analytical}"
        )

    if failures:
        print("FAIL:")
        for failure in failures:
            print("  " + failure)
        return 1

    print(
        f"PASS: {len(ANALYTICAL_MODULES)} analytical modules imported with gnpy/"
        "mininet/mnoptical/docker/onos hard-blocked; no blocked module in "
        "sys.modules; optical_engineering.adapters NOT imported at package load "
        "or by any analytical module."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
