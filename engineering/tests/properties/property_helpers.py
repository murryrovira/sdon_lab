"""Shared helpers for A5's property/sensitivity and reproducibility suites.

All scenarios are derived from REAL landed YAML documents via in-memory dict
mutation + ``validate_scenario`` or from temporary COPIES of the real profile
catalogue under ``tmp_path``. No landed YAML, profile, schema or implementation
module is ever modified by these tests.

Expected values in the suites are derived from first principles (plan §5/§8,
CONTRACTS §5) using explicit arithmetic written in the tests themselves — never
copied from calculator return values.
"""

from __future__ import annotations

import copy
import shutil
from dataclasses import replace
from pathlib import Path
from typing import Any, Callable

import yaml

_TESTS_DIR = Path(__file__).resolve().parent.parent  # engineering/tests
_ENGINEERING_DIR = _TESTS_DIR.parent  # engineering
SCENARIOS_DIR = _ENGINEERING_DIR / "scenarios"
PROFILES_DIR = _ENGINEERING_DIR / "profiles"
MATRIX_PATH = _ENGINEERING_DIR / "evidence" / "implementation" / "simulator-capability-matrix.json"

CALCULATORS = (
    ("budget", "calculate_power_budget", "budget.py"),
    ("dispersion", "calculate_dispersion", "models/chromatic_dispersion.py"),
    ("pmd", "calculate_pmd", "models/pmd.py"),
    ("reach", "calculate_reach", "reach.py"),
    ("compensate", "calculate_compensation", "compensation.py"),
    ("repeaters", "calculate_repeater_plan", "repeaters.py"),
)


def load_raw(relpath: str) -> dict:
    """Deep copy of one landed scenario YAML as a plain document dict."""
    with (SCENARIOS_DIR / relpath).open("r", encoding="utf-8") as stream:
        return copy.deepcopy(yaml.safe_load(stream))


def scene(
    relpath: str,
    mutate: Callable[[dict], None] | None = None,
    *,
    catalog_root: Path | None = None,
) -> Any:
    """Validate a real scenario (optionally mutated in memory) through A1's API."""
    from optical_engineering.scenario import validate_scenario

    document = load_raw(relpath)
    if mutate is not None:
        mutate(document)
    return validate_scenario(document, catalog_root=catalog_root)


def copy_catalog(tmp_path: Path, name: str = "catalog") -> Path:
    """Copy the real engineering/profiles tree into tmp_path; return its root."""
    root = tmp_path / name
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(PROFILES_DIR, root)
    return root


def patch_yaml(root: Path, relpath: str, mutate: Callable[[dict], None]) -> Path:
    """Edit ONE YAML file inside a temporary catalogue copy; return its path."""
    path = root / relpath
    with path.open("r", encoding="utf-8") as stream:
        document = yaml.safe_load(stream)
    mutate(document)
    path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
    return path


def set_spectral_point(doc: dict, property_name: str, wavelength_nm: float, value: float) -> None:
    """Replace one exact spectral point value in a fiber profile document."""
    for point in doc["spectral_properties"][property_name]:
        if float(point["wavelength_nm"]) == float(wavelength_nm):
            point["value"] = value
            return
    raise AssertionError(
        f"no {property_name} point at {wavelength_nm} nm in {doc.get('profile_id')!r}"
    )


def with_operating_point(scenario_obj: Any, **kwargs: Any) -> Any:
    """In-memory operating_point variant (dataclasses.replace)."""
    return replace(
        scenario_obj, operating_point={**scenario_obj.operating_point, **kwargs}
    )


def with_reserves(scenario_obj: Any, **kwargs: Any) -> Any:
    """In-memory reserves variant (dataclasses.replace)."""
    return replace(scenario_obj, reserves={**scenario_obj.reserves, **kwargs})


def with_connectors(scenario_obj: Any, **kwargs: Any) -> Any:
    return replace(scenario_obj, connectors={**scenario_obj.connectors, **kwargs})


def with_splices(scenario_obj: Any, **kwargs: Any) -> Any:
    return replace(scenario_obj, splices={**scenario_obj.splices, **kwargs})


def with_fec(scenario_obj: Any, value_db: float, treatment: str) -> Any:
    return replace(
        scenario_obj, fec={"value_db": float(value_db), "treatment": treatment}
    )


def with_pmd(scenario_obj: Any, **kwargs: Any) -> Any:
    return replace(scenario_obj, pmd={**scenario_obj.pmd, **kwargs})


def with_edge_lengths(scenario_obj: Any, lengths_km: list[float | None]) -> Any:
    assert len(lengths_km) == len(scenario_obj.edges)
    return replace(
        scenario_obj,
        edges=tuple(replace(edge, length_km=length)
                    for edge, length in zip(scenario_obj.edges, lengths_km)),
    )


def constraint_by_name(reach_result: Any, name: str) -> Any:
    for item in reach_result.constraints:
        if item.name == name:
            return item
    raise AssertionError(f"no constraint named {name!r}")
