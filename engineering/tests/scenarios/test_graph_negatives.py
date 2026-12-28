"""Negative scenario/graph tests and fail-closed simulator-mapping rejections.

Asserts the exact frozen error CLASS and rule-class prefix from CONTRACTS §8
and §9 (no generic Exception checks, no weakening of error taxonomy).
"""

from __future__ import annotations

import json

import pytest

from optical_engineering.adapters.gnpy import GNPyAdapter
from optical_engineering.adapters.interfaces import CapabilityDenied
from optical_engineering.adapters.matrix import build_capability_matrix
from optical_engineering.adapters.mininet_optical import MininetOpticalAdapter
from optical_engineering.errors import (
    RouteError,
    ScenarioSchemaError,
    UnknownProfileReferenceError,
    WavelengthRangeError,
)
from optical_engineering.scenario import load_scenario, validate_scenario

from graph_helpers import MATRIX_PATH, SCENARIOS_DIR, document, scenario

FIBER = "course-g655-1550-exam-b"


def _edge(eid, src, dst, length_km=10.0, fiber=FIBER):
    return {
        "id": eid,
        "from": src,
        "to": dst,
        "fiber_profile_id": fiber,
        "length_km": length_km,
    }


def _chain_edges():
    return [
        {
            "id": "span-1",
            "from": "TX",
            "to": "N1",
            "fiber_profile_id": FIBER,
            "length_km": 10.0,
        },
        {
            "id": "span-2",
            "from": "N1",
            "to": "RX",
            "fiber_profile_id": FIBER,
            "length_km": 10.0,
        },
    ]


def test_dangling_node_rejected():
    def mutate(d):
        d["route"]["nodes"] = [
            {"id": "TX", "kind": "terminal"},
            {"id": "RX", "kind": "terminal"},
        ]
        d["route"]["edges"] = [_edge("span-1", "TX", "GHOST")]

    with pytest.raises(RouteError, match="dangling_node:"):
        scenario("exams/exam-b-10g-g655-1550.yaml", mutate)


def test_duplicate_edge_rejected():
    def mutate(d):
        d["route"]["nodes"] = [
            {"id": "TX", "kind": "terminal"},
            {"id": "RX", "kind": "terminal"},
        ]
        d["route"]["edges"] = [
            _edge("span-1", "TX", "RX", 5.0),
            _edge("span-1", "TX", "RX", 6.0),
        ]

    with pytest.raises(RouteError, match="duplicate_edge:"):
        scenario("exams/exam-b-10g-g655-1550.yaml", mutate)


def test_cycle_where_disallowed_rejected():
    def mutate(d):
        d["route"]["nodes"] = [
            {"id": "TX", "kind": "terminal"},
            {"id": "N1", "kind": "junction"},
            {"id": "N2", "kind": "junction"},
            {"id": "RX", "kind": "terminal"},
        ]
        d["route"]["edges"] = [
            _edge("span-1", "TX", "N1"),
            _edge("span-2", "N1", "N2"),
            _edge("span-3", "N2", "TX"),  # closes a cycle
            _edge("span-4", "N1", "RX"),
        ]

    with pytest.raises(RouteError, match="cycle_not_allowed:"):
        scenario("exams/exam-b-10g-g655-1550.yaml", mutate)


def test_path_endpoint_mismatch_rejected():
    def mutate(d):
        d["route"]["destination"] = "GHOST"

    with pytest.raises(RouteError, match="endpoint_mismatch:"):
        scenario("exams/exam-b-10g-g655-1550.yaml", mutate)


def test_splitter_destination_without_declared_outputs_rejected():
    def mutate(d):
        d["components"]["splitters"] = []

    with pytest.raises(RouteError, match="endpoint_mismatch:"):
        scenario("exams/exam-b-pon-6km.yaml", mutate)


def test_two_alternative_parallel_paths_rejected_by_v1_single_path_rule():
    """v1 requires exactly ONE simple source->destination path (CONTRACTS §4.3)."""

    def mutate(d):
        d["route"]["nodes"] = [
            {"id": "TX", "kind": "terminal"},
            {"id": "RX", "kind": "terminal"},
        ]
        d["route"]["edges"] = [
            _edge("path-a", "TX", "RX", 10.0),
            _edge("path-b", "TX", "RX", 20.0),
        ]

    with pytest.raises(RouteError, match="route_disconnected:"):
        scenario("exams/exam-b-10g-g655-1550.yaml", mutate)


def test_disconnected_route_rejected():
    def mutate(d):
        d["route"]["nodes"] = [
            {"id": "TX", "kind": "terminal"},
            {"id": "N1", "kind": "junction"},
            {"id": "N2", "kind": "junction"},
            {"id": "RX", "kind": "terminal"},
        ]
        d["route"]["edges"] = [_edge("span-1", "TX", "N1"), _edge("span-2", "N2", "RX")]

    with pytest.raises(RouteError, match="route_disconnected:"):
        scenario("exams/exam-b-10g-g655-1550.yaml", mutate)


def test_unknown_fiber_profile_reference_rejected():
    def mutate(d):
        d["route"]["edges"][0]["fiber_profile_id"] = "no-such-fiber"

    with pytest.raises(UnknownProfileReferenceError, match="unknown_fiber_profile:"):
        scenario("exams/exam-b-10g-g655-1550.yaml", mutate)


def test_unknown_component_profile_reference_rejected():
    def mutate(d):
        d["components"]["connectors"]["component_profile_id"] = "no-such-connector"

    with pytest.raises(
        UnknownProfileReferenceError, match="unknown_component_profile:"
    ):
        scenario("exams/exam-b-10g-g655-1550.yaml", mutate)


@pytest.mark.parametrize(
    "bad_length,prefix",
    [
        (-1.0, "impossible_range:"),
        (0.0, "impossible_range:"),
        (True, "bool_as_number:"),
        (float("nan"), "nan_value:"),
        (float("inf"), "nan_value:"),
    ],
)
def test_invalid_edge_length_rejected_with_frozen_unit_prefix(bad_length, prefix):
    def mutate(d):
        d["route"]["edges"][0]["length_km"] = bad_length

    with pytest.raises(ScenarioSchemaError, match=prefix):
        scenario("exams/exam-b-10g-g655-1550.yaml", mutate)


def test_out_of_coverage_wavelength_rejected_at_load():
    def mutate(d):
        d["operating_point"]["wavelength_nm"] = 900.0

    with pytest.raises(WavelengthRangeError, match="wavelength_out_of_coverage:"):
        scenario("exams/exam-b-10g-g655-1550.yaml", mutate)


def test_unsupported_scenario_schema_version_rejected():
    def mutate(d):
        d["scenario_schema_version"] = 2

    with pytest.raises(ScenarioSchemaError, match="unsupported_schema_version:"):
        scenario("exams/exam-b-10g-g655-1550.yaml", mutate)


@pytest.mark.parametrize(
    "key,value,prefix",
    [
        ("calculation_policy", "unrecognized", "invalid_policy:"),
        ("scenario_id", "Invalid_ID", "invalid_id:"),
    ],
)
def test_invalid_scenario_policy_or_id_rejected(key, value, prefix):
    def mutate(d):
        d[key] = value

    with pytest.raises(ScenarioSchemaError, match=prefix):
        scenario("exams/exam-b-10g-g655-1550.yaml", mutate)


# --- Fail-closed GNPy / Mininet-Optical mapping rejections (CONTRACTS §9) --------


def test_all_delivered_scenarios_denied_by_both_adapters():
    """No delivered scenario has a supported simulator mapping; never coerce."""
    paths = sorted(path for path in SCENARIOS_DIR.rglob("*.yaml") if path.is_file())
    assert len(paths) == 12
    adapters = (GNPyAdapter(), MininetOpticalAdapter())
    for path in paths:
        s = load_scenario(path)
        profile_ids = sorted(
            {e.fiber_profile_id for e in s.edges if e.fiber_profile_id}
        )
        for adapter in adapters:
            for pid in profile_ids:
                report = adapter.assess(s, pid)
                assert report.verdict == "unsupported", (
                    path.name,
                    adapter.adapter,
                    pid,
                )
                assert report.suitability == "neither"
                assert report.reasons
                with pytest.raises(CapabilityDenied) as excinfo:
                    adapter.require_mapping(report)
                assert excinfo.value.report == report
                assert "mapping denied" in str(excinfo.value)


def test_o_band_gnpy_denial_has_verbatim_ruling_and_no_simulation_claim():
    s = load_scenario(SCENARIOS_DIR / "exams" / "exam-b-10g-g652b-1310.yaml")
    report = GNPyAdapter().assess(s, "course-g652b-1310")
    assert report.band_supported is False
    assert report.verdict == "unsupported"
    assert "no proven O-band model path in the pinned GNPy 3.0.1 set" in report.reasons
    with pytest.raises(CapabilityDenied):
        GNPyAdapter().require_mapping(report)


# F-LE007-02 remediated 2026-12-28 (A2: non_physical_value: boundary handling in
# chromatic_dispersion.py/reach.py); strict XFAIL removed — assertions unchanged.
@pytest.mark.parametrize("field_name", ["spectral_width_nm", "bit_rate_gbps"])
def test_zero_dispersion_input_must_not_raise_length_prefixed_error(field_name):
    """A validated scenario must not crash calculations with 'negative_length:'."""
    from optical_engineering.catalog import load_catalog
    from optical_engineering.reach import calculate_reach

    def mutate(d):
        d["operating_point"][field_name] = 0.0

    s = scenario("exams/exam-b-10g-g655-1550.yaml", mutate)
    reach = calculate_reach(s, load_catalog())
    assert reach.status == "indeterminate"


def test_capability_matrix_artifact_matches_rebuild_and_has_no_supported_mapping():
    artifact = json.loads(MATRIX_PATH.read_text(encoding="utf-8"))
    rebuilt = build_capability_matrix()
    assert artifact == rebuilt  # deterministic, no timestamps
    reports = artifact["reports"]
    assert len(reports) == 26
    assert all(r["verdict"] == "unsupported" for r in reports)
    assert all(r["suitability"] == "neither" for r in reports)
    assert all(r["reasons"] for r in reports)
    assert "simulation" not in artifact["artifact"]
