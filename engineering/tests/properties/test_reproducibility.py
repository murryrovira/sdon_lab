"""Reproducibility / provenance / offline-regeneration tests (plan §9.8).

Checks, from frozen CONTRACTS §5.9 / §8 / §11:
  * byte-identical canonical JSON for repeated computations, excluding ONLY
    the declared timestamp fields (``provenance.timestamp_utc``,
    ``generated_utc``);
  * complete result manifest (scenario hash, profile/component hashes,
    engine version, formula ids/versions, resolved inputs, units);
  * one edited profile value changes its hash and result metadata;
  * stale/missing schema/catalog version fails clearly with frozen errors;
  * a Markdown report can be regenerated from stored input/result JSON without
    re-running GNPy (and carries zero simulator labels);
  * no result uses an unrecorded physical default.
"""

from __future__ import annotations

import json
import sys
from dataclasses import fields
from pathlib import Path

import pytest
import yaml

from optical_engineering import ENGINE_VERSION
from optical_engineering.budget import calculate_power_budget
from optical_engineering.catalog import load_catalog
from optical_engineering.cli import main as cli_main
from optical_engineering.compensation import calculate_compensation
from optical_engineering.errors import (
    ProfileSchemaError,
    ScenarioSchemaError,
)
from optical_engineering.models.chromatic_dispersion import calculate_dispersion
from optical_engineering.models.pmd import calculate_pmd
from optical_engineering.provenance import canonical_json, sha256_file, sha256_text
from optical_engineering.reach import calculate_reach
from optical_engineering.report import render_report
from optical_engineering.results import (
    CompensationResult,
    DispersionResult,
    FecInterpretation,
    PMDResult,
    PowerBudgetResult,
    ReachConstraint,
    ReachResult,
    RepeaterPlan,
    canonical_result_json,
    result_to_dict,
)
from optical_engineering.repeaters import calculate_repeater_plan
from optical_engineering.scenario import load_scenario, validate_scenario

from property_helpers import PROFILES_DIR, SCENARIOS_DIR, copy_catalog, load_raw, patch_yaml, scene, set_spectral_point

ALL_SCENARIOS = sorted(path for path in SCENARIOS_DIR.rglob("*.yaml") if path.is_file())
CALCULATORS = (
    calculate_power_budget,
    calculate_dispersion,
    calculate_pmd,
    calculate_reach,
    calculate_compensation,
    calculate_repeater_plan,
)
SECTION_CLASSES = {
    "budget": PowerBudgetResult,
    "dispersion": DispersionResult,
    "pmd": PMDResult,
    "reach": ReachResult,
    "compensate": CompensationResult,
    "repeaters": RepeaterPlan,
}
TIMESTAMP_FIELDS = frozenset({"timestamp_utc", "generated_utc"})


def strip_timestamps(obj):
    """Remove ONLY the declared non-reproducible timestamp fields."""
    if isinstance(obj, dict):
        return {
            key: strip_timestamps(value)
            for key, value in obj.items()
            if key not in TIMESTAMP_FIELDS
        }
    if isinstance(obj, list):
        return [strip_timestamps(item) for item in obj]
    return obj


# --- §9.8.1 byte-identical canonical JSON modulo timestamps ---------------------


def test_all_12_scenarios_reproduce_byte_identical_canonical_json(catalog):
    assert len(ALL_SCENARIOS) == 12
    for path in ALL_SCENARIOS:
        scenario = load_scenario(path)
        for func in CALCULATORS:
            try:
                first = func(scenario, catalog)
                second = func(scenario, catalog)
            except Exception as exc:  # compensation requires a declared mode
                assert type(exc).__name__ == "CalculationError"
                assert "missing_required_input:" in str(exc)
                continue
            # Direct byte identity on canonical JSON excluding timestamp_utc.
            da, db = json.loads(canonical_result_json(first)), json.loads(
                canonical_result_json(second)
            )
            assert da["provenance"].pop("timestamp_utc")
            assert db["provenance"].pop("timestamp_utc")
            assert canonical_json(da) == canonical_json(db), (path.name, func.__name__)


def test_cli_all_envelope_reproducible_excluding_declared_timestamps(tmp_path, capsys):
    scenario_path = SCENARIOS_DIR / "exams" / "exam-b-pon-6km.yaml"
    outputs = []
    for index in range(2):
        target = tmp_path / f"report-{index}.json"
        assert cli_main(["all", str(scenario_path), "--format", "json", "--output", str(target)]) == 0
        envelope = json.loads(target.read_text(encoding="utf-8"))
        assert envelope["generated_utc"]  # declared non-reproducible field
        outputs.append(strip_timestamps(envelope))
    assert canonical_json(outputs[0]) == canonical_json(outputs[1])


# --- §9.8.2 result manifest includes all scenario/profile hashes ---------------


def test_result_manifest_includes_all_hashes_models_and_resolved_inputs(catalog):
    for path in ALL_SCENARIOS:
        scenario = load_scenario(path)
        raw = load_raw(str(path.relative_to(SCENARIOS_DIR)))
        expected_scenario_hash = sha256_text(canonical_json(raw))
        expected_fiber_ids = sorted(
            {edge.fiber_profile_id for edge in scenario.edges if edge.fiber_profile_id}
        )
        expected_component_ids = sorted(
            {
                cid
                for cid in (
                    scenario.connectors["component_profile_id"],
                    *(e["component_profile_id"] for e in scenario.splitters),
                    *(r["component_profile_id"] for r in scenario.repeaters),
                )
                if cid
            }
        )
        for func in CALCULATORS:
            try:
                result = func(scenario, catalog)
            except Exception as exc:
                assert type(exc).__name__ == "CalculationError"
                assert "missing_required_input:" in str(exc)
                continue
            prov = result_to_dict(result)["provenance"]
            assert prov["engine_version"] == ENGINE_VERSION
            assert prov["scenario_id"] == scenario.scenario_id
            assert prov["scenario_sha256"] == expected_scenario_hash
            assert prov["profile_ids"] == expected_fiber_ids
            assert prov["component_profile_ids"] == expected_component_ids
            for pid in expected_fiber_ids:
                assert prov["profile_sha256"][pid] == sha256_file(
                    PROFILES_DIR / "fibers" / f"{pid}.yaml"
                )
            for cid in expected_component_ids:
                assert prov["component_profile_sha256"][cid] == sha256_file(
                    PROFILES_DIR / "components" / f"{cid}.yaml"
                )
            assert prov["models"] and all(
                set(m) == {"formula_id", "model_version"} for m in prov["models"]
            )
            assert len(prov["resolved_inputs"]) == len(scenario.edges)
            assert "dBm" in prov["units"].values() and "km" in prov["units"].values()
            assert prov["timestamp_utc"].endswith("+00:00") or prov["timestamp_utc"].endswith("Z")


# --- §9.8.3 modifying one profile value changes hash + result metadata ----------


def test_one_profile_value_change_updates_profile_hash_and_result_metadata(tmp_path):
    baseline = load_catalog()
    root = copy_catalog(tmp_path, "edited")
    patch_yaml(
        root,
        "fibers/course-g655-1550.yaml",
        lambda doc: set_spectral_point(doc, "attenuation_db_per_km", 1550.0, 0.36),
    )
    edited = load_catalog(root)
    scenario = scene("course/t23-p4-g655-700km.yaml", catalog_root=root)

    before = calculate_power_budget(scene("course/t23-p4-g655-700km.yaml"), baseline)
    after = calculate_power_budget(scenario, edited)
    key = "course-g655-1550"
    old_hash = before.provenance["profile_sha256"][key]
    new_hash = after.provenance["profile_sha256"][key]
    assert old_hash == baseline.fiber_sha256[key]
    assert new_hash == edited.fiber_sha256[key] == sha256_file(
        root / "fibers" / f"{key}.yaml"
    )
    assert new_hash != old_hash
    assert before.provenance["scenario_sha256"] == after.provenance["scenario_sha256"]
    assert before.provenance["resolved_inputs"][0]["attenuation"]["source_value"] == 0.35
    assert after.provenance["resolved_inputs"][0]["attenuation"]["source_value"] == 0.36
    # 700 km * (0.36 - 0.35) = +7.0 dB fiber loss.
    assert after.fiber_loss_db - before.fiber_loss_db == pytest.approx(7.0, rel=1e-9)


# --- §9.8.4 stale/missing catalog version fails clearly -------------------------


def test_stale_and_missing_fiber_schema_version_fails_clearly(tmp_path):
    for name, version in (("stale", 99), ("missing", None)):
        root = copy_catalog(tmp_path, name)
        patch_yaml(
            root,
            "fibers/course-g655-1550.yaml",
            lambda doc, v=version: (
                doc.__setitem__("fiber_profile_schema_version", v)
                if v is not None
                else doc.pop("fiber_profile_schema_version")
            ),
        )
        with pytest.raises(ProfileSchemaError, match="unsupported_schema_version:"):
            load_catalog(root)


def test_stale_component_schema_version_fails_clearly(tmp_path):
    root = copy_catalog(tmp_path, "stale-component")
    patch_yaml(
        root,
        "components/splitter-1x8-course.yaml",
        lambda doc: doc.__setitem__("component_profile_schema_version", 2),
    )
    with pytest.raises(ProfileSchemaError, match="unsupported_schema_version:"):
        load_catalog(root)


def test_stale_and_missing_scenario_schema_version_fails_clearly():
    for version in (99, None):
        doc = load_raw("exams/exam-b-pon-6km.yaml")
        if version is None:
            doc.pop("scenario_schema_version")
        else:
            doc["scenario_schema_version"] = version
        with pytest.raises(ScenarioSchemaError, match="unsupported_schema_version:"):
            validate_scenario(doc)


def test_missing_catalog_root_fails_clearly_via_api_and_cli(tmp_path, capsys):
    missing = tmp_path / "no-such-catalog"
    with pytest.raises(ProfileSchemaError, match="missing_field:"):
        load_catalog(missing)
    exit_code = cli_main(
        ["validate", str(SCENARIOS_DIR / "exams" / "exam-b-pon-6km.yaml"),
         "--catalog", str(missing)]
    )
    assert exit_code == 2
    assert "missing_field:" in capsys.readouterr().err


# --- §9.8.5 report regenerated from stored input/result JSON without GNPy --------


def _reconstruct_result(section: str, data: dict):
    cls = SECTION_CLASSES[section]
    kwargs = dict(data)
    if kwargs.get("fec_interpretations") is not None:
        kwargs["fec_interpretations"] = tuple(
            FecInterpretation(**item) for item in kwargs["fec_interpretations"]
        )
    if kwargs.get("constraints") is not None:
        kwargs["constraints"] = tuple(
            ReachConstraint(**item) for item in kwargs["constraints"]
        )
    allowed = {f.name for f in fields(cls)}
    assert set(kwargs) == allowed, (section, set(kwargs) ^ allowed)
    return cls(**kwargs)


def test_report_regenerated_from_stored_input_and_result_json(tmp_path):
    scenario_path = SCENARIOS_DIR / "exams" / "exam-b-pon-6km.yaml"
    stored_json = tmp_path / "stored-result.json"
    stored_input = tmp_path / "stored-input.json"
    assert cli_main(
        ["all", str(scenario_path), "--format", "json", "--output", str(stored_json)]
    ) == 0
    stored_input.write_text(
        json.dumps(load_raw("exams/exam-b-pon-6km.yaml"), sort_keys=True),
        encoding="utf-8",
    )

    envelope = json.loads(stored_json.read_text(encoding="utf-8"))
    reconstructed_scenario = validate_scenario(json.loads(stored_input.read_text(encoding="utf-8")))
    entries = [
        (item["section"], _reconstruct_result(item["section"], item["result"]), None)
        if item.get("computed", True)
        else (item["section"], None, item["error"])
        for item in envelope["results"]
    ]
    # render_report is presentation-only: no calculator, no simulator, no GNPy.
    rendered = render_report("all", reconstructed_scenario, entries)
    assert "25.80 dB" in rendered  # display-rounded physical loss (PON golden)
    assert "-25.80 dBm" in rendered  # received power
    assert "30.00 dB" in rendered  # available power budget (A0-10)
    assert "0.20 dB" in rendered and "4.20 dB" in rendered  # FEC dual interpretations
    assert "fec_treatment_ambiguous" in rendered
    assert envelope["scenario_id"] in rendered
    assert reconstructed_scenario.scenario_sha256 in rendered
    for prohibited in ("gnpy", "mininet-optical", "simulation result", "QoT result"):
        assert prohibited not in rendered.lower()


# --- §9.8.6 no result uses an unrecorded default -------------------------------


def test_no_unrecorded_defaults_across_all_scenarios(catalog):
    for path in ALL_SCENARIOS:
        scenario = load_scenario(path)
        budget = calculate_power_budget(scenario, catalog)
        dispersion = calculate_dispersion(scenario, catalog)
        pmd = calculate_pmd(scenario, catalog)
        reach = calculate_reach(scenario, catalog)
        repeaters = calculate_repeater_plan(scenario, catalog)

        # Every result carries the full §5.9 envelope, no unrecorded defaults.
        for result in (budget, dispersion, pmd, reach, repeaters):
            d = result_to_dict(result)
            assert set(d["provenance"]) >= {
                "engine_version", "scenario_id", "scenario_sha256", "profile_ids",
                "profile_sha256", "component_profile_ids", "component_profile_sha256",
                "models", "resolved_inputs", "assumptions", "warnings",
                "timestamp_utc", "units",
            }

        # FEC never silently picks a treatment or applies an invented default.
        if scenario.fec is None or scenario.fec.get("value_db") is None:
            assert budget.fec_effective_db is None
            assert budget.fec_interpretations is None
            if scenario.fec is not None:  # declared FEC block with no value
                assert any("fec.value_db not provided — no FEC term applied" in a
                           for a in budget.assumptions)
        elif scenario.fec.get("treatment") == "ambiguous":
            assert budget.fec_effective_db is None and budget.residual_margin_db is None
            assert {i.treatment for i in budget.fec_interpretations} == {
                "coding_gain", "penalty"
            }
            assert any(w.startswith("fec_treatment_ambiguous:") for w in budget.warnings)
            assert constraint_by_name_or_none(reach, "attenuation").status == "not_evaluated"
        elif scenario.fec.get("treatment") is None:
            assert any(w.startswith("fec_source_unspecified:") for w in budget.warnings)

        # Null physical inputs propagate as null, never as 0.0.
        if scenario.operating_point.get("transmitter_power_dbm") is None:
            assert budget.available_power_budget_db is None
            assert budget.received_power_dbm is None
        if scenario.operating_point.get("spectral_width_nm") is None:
            assert dispersion.sigma_chromatic_ps is None
            assert dispersion.Lmax_dispersion_km is None

        # No dispersion or PMD pass without a declared budget/threshold.
        if scenario.dispersion_budget is None or scenario.dispersion_budget.get(
            "max_pulse_broadening_ps"
        ) is None:
            assert dispersion.status != "feasible"
        if scenario.pmd.get("allowable_delay_ps") is None:
            assert pmd.feasibility == "not_evaluated"
            assert pmd.status != "feasible"
            assert constraint_by_name_or_none(reach, "pmd").status == "not_evaluated"

        # Model conventions and evidence class are recorded explicitly.
        assert any("440 reach coefficient" in a or "course conventions" in a
                   for a in dispersion.assumptions)
        assert reach.assumptions and repeaters.evidence_class == "gain_budget_estimate"


def constraint_by_name_or_none(reach_result, name):
    for item in reach_result.constraints:
        if item.name == name:
            return item
    return None
