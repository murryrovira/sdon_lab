"""Scenario/graph topology tests (plan §9.5) with independently derived numbers.

Covers linear point-to-point; two splitters in series; splitter branches with
different output losses; two alternative paths with different losses; mixed
fiber types in series; multiple wavelength windows; explicit connector/splice
inventory; course reel-rate vs discrete reel-count; EDFA(s) and 3R boundaries.
"""

from __future__ import annotations

import pytest

from optical_engineering.budget import calculate_power_budget
from optical_engineering.catalog import load_catalog
from optical_engineering.compensation import calculate_compensation
from optical_engineering.errors import CalculationError
from optical_engineering.graph import enumerate_paths
from optical_engineering.models.chromatic_dispersion import calculate_dispersion
from optical_engineering.models.pmd import calculate_pmd
from optical_engineering.reach import calculate_reach
from optical_engineering.repeaters import calculate_repeater_plan

from graph_helpers import copy_catalog, document, patch_yaml, scenario

REL = 1e-9


def constraint(reach_result, name):
    for item in reach_result.constraints:
        if item.name == name:
            return item
    raise AssertionError(name)


def chain(
    base_relpath: str,
    node_ids: list[str],
    edges: list[dict],
    *,
    destination: str | None = None,
    repeaters: list[dict] | None = None,
):
    """Apply a simple directed chain to a real landed scenario document."""

    def mutate(doc):
        doc["route"]["source"] = node_ids[0]
        doc["route"]["destination"] = destination or node_ids[-1]
        doc["route"]["nodes"] = [
            {
                "id": nid,
                "kind": "splitter"
                if nid.startswith("S")
                else ("terminal" if index in (0, len(node_ids) - 1) else "junction"),
            }
            for index, nid in enumerate(node_ids)
        ]
        doc["route"]["edges"] = edges
        if repeaters is not None:
            doc["repeaters"] = repeaters

    return mutate


# --- linear point-to-point -------------------------------------------------------


def test_linear_point_to_point_path(catalog):
    """T2.3 P2 50 km G.653: discrete 24 splices, allocated 28.8 dB, margin 6.2 dB."""
    s = scenario("course/t23-p2-g653-50km.yaml")
    paths = enumerate_paths(s)
    assert len(paths) == 1
    assert (paths[0][0].from_node, paths[0][0].to_node) == ("TX", "RX")
    assert s.source == "TX" and s.destination == "RX"

    budget = calculate_power_budget(s, catalog)
    assert budget.splice_policy == "discrete_reel_count"
    assert budget.fiber_loss_db == pytest.approx(50.0 * 0.35, rel=REL)  # 17.5
    assert budget.fiber_aging_db == pytest.approx(50.0 * 0.05, rel=REL)  # 2.5
    assert budget.connector_loss_db == pytest.approx(2 * 0.7, rel=REL)  # 1.4
    assert budget.splice_loss_db == pytest.approx((50 // 2 - 1) * 0.1, rel=REL)  # 2.4
    assert budget.physical_loss_db == pytest.approx(17.5 + 1.4 + 2.4, rel=REL)  # 21.3
    assert budget.total_allocated_db == pytest.approx(28.8, rel=REL)
    assert budget.received_power_dbm == pytest.approx(-3.0 - (21.3 + 2.5), rel=REL)
    assert budget.raw_margin_db == pytest.approx(11.2, rel=REL)
    assert budget.residual_margin_db == pytest.approx(6.2, rel=REL)
    assert budget.status == "feasible"

    dispersion = calculate_dispersion(s, catalog)
    assert dispersion.Lmax_dispersion_km == pytest.approx(
        440.0 / (0.622 * 2.0 * 3.0), rel=REL
    )


# --- two splitters in series -----------------------------------------------------


def test_two_splitters_in_series(catalog):
    """S1 and S2 each select 2 outputs of splitter-1x8-course (9 dB/output).

    Fiber = (6 + 1) km * 0.4 = 2.8 dB; connectors 4.2; splices 1.2;
    splitters = 4 * 9 = 36 dB -> physical 44.2 dB, received -44.2 dBm.
    Ambiguous FEC gives penalty residual -18.2 and coding_gain residual -14.2 dB.
    """

    def mutate(d):
        chain(
            "exams/exam-b-pon-6km.yaml",
            ["TX", "S1", "S2"],
            [
                {
                    "id": "span-1",
                    "from": "TX",
                    "to": "S1",
                    "fiber_profile_id": "course-g652",
                    "length_km": 6.0,
                },
                {
                    "id": "span-2",
                    "from": "S1",
                    "to": "S2",
                    "fiber_profile_id": "course-g652",
                    "length_km": 1.0,
                },
            ],
        )(d)
        d["components"]["splitters"] = [
            {
                "node": "S1",
                "component_profile_id": "splitter-1x8-course",
                "selected_outputs": [1, 2],
            },
            {
                "node": "S2",
                "component_profile_id": "splitter-1x8-course",
                "selected_outputs": [1, 2],
            },
        ]

    s = scenario("exams/exam-b-pon-6km.yaml", mutate)
    assert len(enumerate_paths(s)) == 1
    assert s.destination == "S2"  # splitter destination permitted by A0-5

    budget = calculate_power_budget(s, catalog)
    assert budget.fiber_loss_db == pytest.approx(2.8, rel=REL)
    assert budget.connector_loss_db == pytest.approx(4.2, rel=REL)
    assert budget.splice_loss_db == pytest.approx(1.2, rel=REL)
    assert budget.splitter_loss_db == pytest.approx(36.0, rel=REL)
    assert budget.physical_loss_db == pytest.approx(44.2, rel=REL)
    assert budget.received_power_dbm == pytest.approx(-44.2, rel=REL)
    assert budget.available_power_budget_db == pytest.approx(30.0, rel=REL)
    assert budget.raw_margin_db == pytest.approx(-14.2, rel=REL)
    interpretations = {
        i.treatment: i.residual_margin_db for i in budget.fec_interpretations
    }
    assert interpretations["penalty"] == pytest.approx(-18.2, rel=REL)
    assert interpretations["coding_gain"] == pytest.approx(-14.2, rel=REL)
    assert budget.status == "indeterminate"


# --- splitter branches with different output losses ------------------------------


def test_splitter_branches_with_different_output_losses(tmp_path):
    """Two per-port splitter profiles (9 dB and 12 dB) on branch outputs of S1.

    Fiber = (6 + 1 + 1) * 0.4 = 3.2 dB; connectors 4.2; splices 1.2;
    splitter = 9 + 12 = 21 dB -> physical 29.6 dB, received -29.6 dBm,
    raw margin 0.4 dB; with FEC penalty 2 + safety 2 -> -3.6 dB (infeasible).
    """
    root = copy_catalog(tmp_path, "two-branch")
    template = (root / "components" / "splitter-1x8-course.yaml").read_text(
        encoding="utf-8"
    )
    import yaml

    doc_a = yaml.safe_load(template)
    doc_a["component_id"] = "splitter-branch-a"
    doc_a["insertion_loss_db_per_output"] = 9.0
    (root / "components" / "splitter-branch-a.yaml").write_text(
        yaml.safe_dump(doc_a, sort_keys=False), encoding="utf-8"
    )
    doc_b = yaml.safe_load(template)
    doc_b["component_id"] = "splitter-branch-b"
    doc_b["insertion_loss_db_per_output"] = 12.0
    (root / "components" / "splitter-branch-b.yaml").write_text(
        yaml.safe_dump(doc_b, sort_keys=False), encoding="utf-8"
    )
    catalog = load_catalog(root)

    def mutate(d):
        chain(
            "exams/exam-b-pon-6km.yaml",
            ["TX", "S1", "RX1", "RX2"],
            [
                {
                    "id": "span-1",
                    "from": "TX",
                    "to": "S1",
                    "fiber_profile_id": "course-g652",
                    "length_km": 6.0,
                },
                {
                    "id": "branch-a",
                    "from": "S1",
                    "to": "RX1",
                    "fiber_profile_id": "course-g652",
                    "length_km": 1.0,
                },
                {
                    "id": "branch-b",
                    "from": "S1",
                    "to": "RX2",
                    "fiber_profile_id": "course-g652",
                    "length_km": 1.0,
                },
            ],
        )(d)
        d["components"]["splitters"] = [
            {
                "node": "S1",
                "component_profile_id": "splitter-branch-a",
                "selected_outputs": [1],
            },
            {
                "node": "S1",
                "component_profile_id": "splitter-branch-b",
                "selected_outputs": [2],
            },
        ]
        d["fec"] = {"value_db": 2.0, "treatment": "penalty"}

    s = scenario("exams/exam-b-pon-6km.yaml", mutate, catalog_root=root)
    assert len(enumerate_paths(s)) == 1  # v1: one path to the declared destination RX1

    budget = calculate_power_budget(s, catalog)
    assert budget.splitter_loss_db == pytest.approx(21.0, rel=REL)
    assert budget.fiber_loss_db == pytest.approx(3.2, rel=REL)
    assert budget.physical_loss_db == pytest.approx(29.6, rel=REL)
    assert budget.received_power_dbm == pytest.approx(-29.6, rel=REL)
    assert budget.residual_margin_db == pytest.approx(-3.6, rel=REL)
    assert budget.status == "infeasible"
    assert "splitter_ideal_loss_used" not in budget.warnings


# --- two alternative paths with different losses ---------------------------------


def test_two_alternative_paths_compared_as_single_path_scenarios(catalog):
    """Path A = 10 km G.655-exam-b (3.0 dB); Path B = 20 km (6.0 dB).

    v1 graph validation requires exactly ONE simple path per scenario (a
    parallel-edge graph is rejected — see test_graph_negatives.py). Comparing
    two single-path alternatives is therefore done as two scenarios.
    """

    def path_of(length_km):
        def mutate(d):
            chain(
                "exams/exam-b-10g-g655-1550.yaml",
                ["TX", "RX"],
                [
                    {
                        "id": "span-1",
                        "from": "TX",
                        "to": "RX",
                        "fiber_profile_id": "course-g655-1550-exam-b",
                        "length_km": length_km,
                    }
                ],
            )(d)
            d["components"]["connectors"] = {
                "count": 0,
                "loss_db_each": 0.0,
                "component_profile_id": None,
                "assumed": False,
            }
            d["components"]["splices"] = {
                "policy": "explicit_count",
                "count": 0,
                "loss_db_each": 0.0,
                "reel_length_km": None,
            }

        return scenario("exams/exam-b-10g-g655-1550.yaml", mutate)

    a, b = path_of(10.0), path_of(20.0)
    ba, bb = calculate_power_budget(a, catalog), calculate_power_budget(b, catalog)
    assert ba.fiber_loss_db == pytest.approx(3.0, rel=REL)
    assert bb.fiber_loss_db == pytest.approx(6.0, rel=REL)
    # Received power also includes fiber aging (A0-9: 0.05 dB/km):
    # delta = 10 km * (0.30 + 0.05) = 3.5 dB.
    assert ba.received_power_dbm - bb.received_power_dbm == pytest.approx(3.5, rel=REL)
    assert ba.residual_margin_db - bb.residual_margin_db == pytest.approx(3.5, rel=REL)
    # Per-km reach limits are path-length-independent under uniform attenuation/D.
    # The path variants use explicit_count=0 splices, so per_km = 0.30 + 0.05 = 0.35
    # and fixed = 0 dB (available = PT - sens - 3 - 1 - 1 = 17 dB).
    ra, rb = calculate_reach(a, catalog), calculate_reach(b, catalog)
    assert constraint(ra, "attenuation").value_km == pytest.approx(17.0 / 0.35, rel=REL)
    assert constraint(rb, "attenuation").value_km == pytest.approx(17.0 / 0.35, rel=REL)


# --- mixed fiber types in series -------------------------------------------------


def test_mixed_fiber_types_smf_plus_dcf_signed_series(catalog):
    """T2.3 P5 two-fiber chain: SMF(+17) 20 km + DCF(-80) 4.25 km -> D_total 0."""

    def set_lengths(d):
        d["route"]["edges"][0]["length_km"] = 20.0
        d["route"]["edges"][1]["length_km"] = 4.25

    s = scenario("course/t23-p5-smf-dcf.yaml", set_lengths)
    assert [e.fiber_profile_id for e in s.edges] == [
        "course-smf-1550",
        "course-dcf-1550",
    ]
    disp = calculate_dispersion(s, catalog)
    assert disp.D_total_ps_nm == pytest.approx(0.0, abs=1e-12)
    assert disp.sigma_chromatic_ps == pytest.approx(0.0, abs=1e-12)
    # A0-2: these course profiles declare dispersion only, no attenuation.
    budget = calculate_power_budget(s, catalog)
    assert budget.status == "indeterminate"
    assert any("not resolved" in r for r in budget.status_reasons)
    assert calculate_reach(s, catalog).status == "indeterminate"


# F-LE007-01 remediated 2026-12-28 (A2: budget.py fiber_resolved flag); strict
# XFAIL removed — assertions unchanged. See LE-007-remediation-evidence.md.
def test_unresolved_attenuation_must_not_report_zero_fiber_loss(catalog):
    """Semantic-null contract: an unresolved attenuation cannot yield 0.0 dB loss."""

    def set_lengths(d):
        d["route"]["edges"][0]["length_km"] = 20.0
        d["route"]["edges"][1]["length_km"] = 4.25

    s = scenario("course/t23-p5-smf-dcf.yaml", set_lengths)
    budget = calculate_power_budget(s, catalog)
    assert budget.fiber_loss_db is None
    assert budget.physical_loss_db is None
    assert budget.total_allocated_db is None


def test_mixed_fiber_types_uniformity_rules_honest(catalog):
    """G.653(0.35, D=3) 20 km + G.655-exam-b(0.30, D=5) 30 km at 1550 nm.

    Per-edge fiber loss adds to 16.0 dB and signed D_total = 210 ps/nm, but the
    continuous single-D / single-alpha reach forms are NOT applicable (A0-3/A0-6).
    """

    def mutate(d):
        chain(
            "course/t23-p2-g653-50km.yaml",
            ["TX", "N1", "RX"],
            [
                {
                    "id": "span-1",
                    "from": "TX",
                    "to": "N1",
                    "fiber_profile_id": "course-g653-1550",
                    "length_km": 20.0,
                },
                {
                    "id": "span-2",
                    "from": "N1",
                    "to": "RX",
                    "fiber_profile_id": "course-g655-1550-exam-b",
                    "length_km": 30.0,
                },
            ],
        )(d)

    s = scenario("course/t23-p2-g653-50km.yaml", mutate)
    budget = calculate_power_budget(s, catalog)
    disp = calculate_dispersion(s, catalog)
    reach = calculate_reach(s, catalog)
    assert budget.fiber_loss_db == pytest.approx(20.0 * 0.35 + 30.0 * 0.30, rel=REL)
    assert disp.D_total_ps_nm == pytest.approx(20.0 * 3.0 + 30.0 * 5.0, rel=REL)
    assert disp.Lmax_dispersion_km is None
    assert constraint(reach, "attenuation").status == "not_evaluated"
    assert constraint(reach, "chromatic_dispersion").status == "not_evaluated"
    assert reach.status == "indeterminate"


# --- multiple wavelength windows -------------------------------------------------


@pytest.mark.parametrize(
    "relpath,wavelength_nm,expected_d,expected_lmax",
    [
        ("course/t23-p1a-1300nm.yaml", 1300.0, 3.0, 440.0 / (0.155 * 3.0 * 3.0)),
        ("course/t23-p1a-1550nm.yaml", 1550.0, 20.0, 440.0 / (0.155 * 3.0 * 20.0)),
    ],
)
def test_multiple_wavelength_windows_on_same_profile(
    catalog, relpath, wavelength_nm, expected_d, expected_lmax
):
    s = scenario(relpath)
    assert s.operating_point["wavelength_nm"] == wavelength_nm
    disp = calculate_dispersion(s, catalog)
    assert disp.per_edge[0]["D_ps_nm_km"] == pytest.approx(expected_d, rel=REL)
    assert disp.Lmax_dispersion_km == pytest.approx(expected_lmax, rel=REL)


def test_intermediate_wavelength_uses_declared_linear_interpolation(catalog):
    """course-g652 interpolates D at 1400 nm: 3 + (20-3)*(100/250) = 9.8 ps/(nm*km)."""
    s = scenario(
        "course/t23-p1a-1300nm.yaml",
        lambda d: d["operating_point"].__setitem__("wavelength_nm", 1400.0),
    )
    disp = calculate_dispersion(s, catalog)
    assert disp.per_edge[0]["D_ps_nm_km"] == pytest.approx(9.8, rel=REL)
    assert disp.Lmax_dispersion_km == pytest.approx(
        440.0 / (0.155 * 3.0 * 9.8), rel=REL
    )
    assert (
        calculate_power_budget(s, catalog).fiber_loss_db is None
    )  # attenuation absent


# --- explicit connector/splice inventory -----------------------------------------


def test_explicit_connector_and_splice_inventory(catalog):
    """PON explicit 7x0.6 + 6x0.2; P2 explicit profile 2x0.7 + discrete 24x0.1."""
    pon = scenario("exams/exam-b-pon-6km.yaml")
    pon_budget = calculate_power_budget(pon, catalog)
    assert pon.connectors == {
        "count": 7,
        "loss_db_each": 0.6,
        "component_profile_id": None,
        "assumed": False,
    }
    assert pon.splices["policy"] == "explicit_count"
    assert pon_budget.connector_loss_db == pytest.approx(4.2, rel=REL)
    assert pon_budget.splice_loss_db == pytest.approx(1.2, rel=REL)

    p2 = scenario("course/t23-p2-g653-50km.yaml")
    p2_budget = calculate_power_budget(p2, catalog)
    assert p2.connectors["component_profile_id"] == "connector-course"
    assert catalog.components["connector-course"].insertion_loss_db == 0.7
    assert p2_budget.connector_loss_db == pytest.approx(1.4, rel=REL)
    assert p2_budget.splice_loss_db == pytest.approx(24 * 0.1, rel=REL)


# --- course reel-rate vs discrete reel-count -------------------------------------


def test_course_reel_rate_vs_discrete_reel_count(catalog):
    """Continuous course_reel_rate (0.05 dB/km) vs discrete 24-splice count.

    P4: 2 km reels, 0.1 dB/splice -> 0.05 dB/km; total 0.35+0.05+0.05=0.45 dB/km;
    attenuation reach = (35 - 3 - 1 - 1 - 1.4)/0.45 = 28.6/0.45 = 63.5555... km.
    P2: discrete_reel_count -> 50/2 - 1 = 24 splices -> 2.4 dB; swapping the
    same scenario to course_reel_rate yields 50*0.05 = 2.5 dB (never silent).
    """
    from dataclasses import replace

    p4 = scenario("course/t23-p4-g655-700km.yaml")
    p4_reach = calculate_reach(p4, catalog)
    assert p4_reach.attenuation_detail["per_km_db"] == pytest.approx(0.45, rel=REL)
    assert constraint(p4_reach, "attenuation").value_km == pytest.approx(
        28.6 / 0.45, rel=REL
    )
    assert constraint(p4_reach, "chromatic_dispersion").value_km == pytest.approx(
        352.0, rel=REL
    )
    assert p4_reach.limiting_impairment == "attenuation"

    p2 = scenario("course/t23-p2-g653-50km.yaml")
    p2_discrete = calculate_power_budget(p2, catalog)
    assert p2_discrete.splice_policy == "discrete_reel_count"
    assert p2_discrete.splice_loss_db == pytest.approx(2.4, rel=REL)
    assert (
        constraint(calculate_reach(p2, catalog), "attenuation").status
        == "not_evaluated"
    )

    p2_continuous = replace(p2, splices={**p2.splices, "policy": "course_reel_rate"})
    p2_swapped = calculate_power_budget(p2_continuous, catalog)
    assert p2_swapped.splice_policy == "course_reel_rate"
    assert p2_swapped.splice_loss_db == pytest.approx(50.0 * 0.05, rel=REL)
    assert p2_swapped.splice_loss_db != p2_discrete.splice_loss_db
    assert constraint(
        calculate_reach(p2_continuous, catalog), "attenuation"
    ).value_km == pytest.approx(28.6 / 0.45, rel=REL)


# --- EDFA(s), 3R boundaries, gain saturation, unreachable designs ---------------


def test_route_with_edfa_gain_limits_and_3r_boundary(catalog):
    """4x100 km G.655 spans; EDFAs at N1,N2 (range [5,30] dB), 3R at N3.

    Segment fiber loss = 100 * 0.35 = 35 dB > EDFA gain_flatmax 30 dB (violation).
    Engine required gain = 70 dB, proposed sum = 60 dB -> shortfall 10 dB.
    The 3R at N3 declares resets ['chromatic_dispersion'] and is NOT a gain node.
    """

    def mutate(d):
        chain(
            "course/t23-p4-g655-700km.yaml",
            ["TX", "N1", "N2", "N3", "RX"],
            [
                {
                    "id": f"span-{i}",
                    "from": a,
                    "to": b,
                    "fiber_profile_id": "course-g655-1550",
                    "length_km": 100.0,
                }
                for i, (a, b) in enumerate(
                    [("TX", "N1"), ("N1", "N2"), ("N2", "N3"), ("N3", "RX")], 1
                )
            ],
            repeaters=[
                {
                    "kind": "edfa",
                    "node": "N1",
                    "component_profile_id": "edfa-course-example",
                    "proposed_gain_db": [30.0],
                },
                {
                    "kind": "edfa",
                    "node": "N2",
                    "component_profile_id": "edfa-course-example",
                    "proposed_gain_db": [30.0],
                },
                {
                    "kind": "regenerator-3r",
                    "node": "N3",
                    "component_profile_id": "regenerator-3r-idealized",
                },
            ],
        )(d)

    s = scenario("course/t23-p4-g655-700km.yaml", mutate)
    plan = calculate_repeater_plan(s, catalog)
    assert plan.evidence_class == "gain_budget_estimate"
    assert len(plan.segments) == 3
    for index in (0, 1):
        assert plan.segments[index]["required_gain_db"] == pytest.approx(35.0, rel=REL)
        assert plan.segments[index]["gain_range_ok"] is False
        assert any(
            "outside EDFA gain range" in v for v in plan.segments[index]["violations"]
        )
    assert plan.segments[2]["required_gain_db"] is None
    assert plan.engine_required_gain_db == pytest.approx(70.0, rel=REL)
    assert plan.proposed_gain_db_sum == pytest.approx(60.0, rel=REL)
    assert plan.shortfall_db == pytest.approx(10.0, rel=REL)
    assert plan.status == "infeasible"
    assert any("resets ONLY ['chromatic_dispersion']" in a for a in plan.assumptions)
    # Unamplified 400 km route is infeasible: -140 dB fiber loss alone.
    assert calculate_power_budget(s, catalog).status == "infeasible"


def test_feasible_edfa_segment_and_zero_repeaters_indeterminate(catalog):
    """50 km segment = 17.5 dB inside EDFA [5,30] dB; proposed 18 dB suffices."""

    def mutate(d):
        chain(
            "course/t23-p4-g655-700km.yaml",
            ["TX", "N1", "RX"],
            [
                {
                    "id": "span-1",
                    "from": "TX",
                    "to": "N1",
                    "fiber_profile_id": "course-g655-1550",
                    "length_km": 50.0,
                },
                {
                    "id": "span-2",
                    "from": "N1",
                    "to": "RX",
                    "fiber_profile_id": "course-g655-1550",
                    "length_km": 50.0,
                },
            ],
            repeaters=[
                {
                    "kind": "edfa",
                    "node": "N1",
                    "component_profile_id": "edfa-course-example",
                    "proposed_gain_db": [18.0],
                }
            ],
        )(d)

    s = scenario("course/t23-p4-g655-700km.yaml", mutate)
    plan = calculate_repeater_plan(s, catalog)
    assert plan.segments[0]["required_gain_db"] == pytest.approx(17.5, rel=REL)
    assert plan.segments[0]["gain_range_ok"] is True
    assert plan.engine_required_gain_db == pytest.approx(17.5, rel=REL)
    assert plan.shortfall_db == pytest.approx(0.0, rel=REL)
    assert plan.status == "feasible"

    no_repeaters = scenario(
        "course/t23-p4-g655-700km.yaml", lambda d: d.__setitem__("repeaters", [])
    )
    empty_plan = calculate_repeater_plan(no_repeaters, catalog)
    assert empty_plan.status == "indeterminate"
    assert empty_plan.engine_required_gain_db is None
