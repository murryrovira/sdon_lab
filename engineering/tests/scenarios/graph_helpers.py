"""Helpers for A5's scenario/graph test suite (plan §9.5).

Every scenario is constructed by mutating an in-memory copy of a REAL landed
YAML and passing it through ``validate_scenario`` (or by copying the real
profile catalog into ``tmp_path``). No protected or landed data file is edited.
Expected numeric values are derived from plan §5/§8 formulas in the tests.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Callable

import yaml

_TESTS_DIR = Path(__file__).resolve().parent.parent  # engineering/tests
_ENGINEERING_DIR = _TESTS_DIR.parent  # engineering
SCENARIOS_DIR = _ENGINEERING_DIR / "scenarios"
PROFILES_DIR = _ENGINEERING_DIR / "profiles"
MATRIX_PATH = _ENGINEERING_DIR / "evidence" / "implementation" / "simulator-capability-matrix.json"


def document(relpath: str, mutate: Callable[[dict], None] | None = None) -> dict:
    with (SCENARIOS_DIR / relpath).open("r", encoding="utf-8") as stream:
        doc = copy.deepcopy(yaml.safe_load(stream))
    if mutate is not None:
        mutate(doc)
    return doc


def scenario(relpath: str, mutate: Callable[[dict], None] | None = None,
             *, catalog_root: Path | None = None):
    from optical_engineering.scenario import validate_scenario

    return validate_scenario(document(relpath, mutate), catalog_root=catalog_root)


def copy_catalog(tmp_path: Path, name: str = "catalog") -> Path:
    import shutil

    root = tmp_path / name
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(PROFILES_DIR, root)
    return root


def patch_yaml(root: Path, relpath: str, mutate: Callable[[dict], None]) -> Path:
    path = root / relpath
    with path.open("r", encoding="utf-8") as stream:
        doc = yaml.safe_load(stream)
    mutate(doc)
    path.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
    return path
