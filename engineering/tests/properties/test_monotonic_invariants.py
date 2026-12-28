"""Deterministic parameter-sweep property/sensitivity tests (plan §9.4).

Every sweep is performed against REAL landed scenarios using in-memory
``dataclasses.replace`` / dict mutation or temporary COPIES of the profile
catalogue under ``tmp_path``. All expected numeric relationships are derived
from first principles in this file (plan §5 formulas, CONTRACTS §5, A0-6/A0-9/
A0-10) BEFORE calling the engine; no expected value is copied from engine
output. Tolerance is rel=1e-9 (frozen arithmetic tolerance, CONTRACTS §11).
"""

from __future__ import annotations

import itertools
import math
from dataclasses import replace

import pytest

from optical_engineering.budget import calculate_power_budget
from optical_engineering.catalog import load_catalog
from optical_engineering.compensation import calculate_compensation
from optical_engineering.errors import ProfileSchemaError, UnitError
from optical_engineering.models.chromatic_dispersion import calculate_dispersion
from optical_engineering.models.pmd import calculate_pmd
from optical_engineering.profile import load_fiber_profile, resolve_fiber_properties
from optical_engineering.reach import calculate_reach
from optical_engineering.repeaters import calculate_repeater_plan

from property_helpers import (
    constraint_by_name,
    copy_catalog,
    patch_yaml,
    scene,
    set_spectral_point,
    with_connectors,
    with_edge_lengths,
    with_fec,
    with_operating_point,
    with_pmd,
    with_reserves,
    with_splices,
)

REL = 1e-9  # CONTRACTS §11 frozen pure-arithmetic tolerance


# --- §9.4.1 increasing fiber attenuation cannot increase attenuation reach ----


@pytest.mark.parametrize("alpha_db_per_km", [0.25, 0.30, 0.35, 0.40, 0.50])
def test_attenuation_up_monotone_decreases_attenuation_reach(
    tmp_path, catalog, alpha_db_per_km
):
    """A0-6: L_atten = (PT - sens - eq - isi - safety - fixed) / (alpha + aging + splice_rate).

    Base exam-b-10g-g655-1550: PT=-3 dBm, sens=-25 dBm, reserves 3+1+1 dB,
    connectors 2x0.7=1.4 dB, fiber aging 0.05 dB/km, course reel splice
    rate=0.1/5=0.02 dB/km -> available 17 dB, fixed 1.4 dB, per_km=alpha+0.07.
    """
    root = copy_catalog(tmp_path, f"att-{alpha_db_per_km}")
    patch_yaml(
        root,
        "fibers/course-g655-1550-exam-b.yaml",
        lambda doc: set_spectral_point(
            doc, "attenuation_db_per_km", 1550.0, alpha_db_per_km
        ),
    )
    local_catalog = load_catalog(root)
    scenario = scene("exams/exam-b-10g-g655-1550.yaml", catalog_root=root)
    derived_l_atten = (17.0 - 1.4) / (alpha_db_per_km + 0.05 + 0.1 / 5.0)

    reach = calculate_reach(scenario, local_catalog)
    att = constraint_by_name(reach, "attenuation")
    disp = constraint_by_name(reach, "chromatic_dispersion")
    assert att.status == "evaluated"
    assert att.value_km == pytest.approx(derived_l_atten, rel=REL)
    # Chromatic constraint is independent of attenuation: 440/(10*0.1*5) = 88 km.
    assert disp.value_km == pytest.approx(88.0, rel=REL)
    assert reach.limiting_impairment == "attenuation"
    assert reach.max_unregenerated_reach_km == pytest.approx(derived_l_atten, rel=REL)


def test_attenuation_sweep_is_strictly_non_increasing(tmp_path):
    alphas = [0.20, 0.25, 0.30, 0.35, 0.40, 0.50, 0.70]
    reaches = []
    for index, alpha in enumerate(alphas):
        root = copy_catalog(tmp_path, f"sweep-{index}")
        patch_yaml(
            root,
            "fibers/course-g655-1550-exam-b.yaml",
            lambda doc, a=alpha: set_spectral_point(
                doc, "attenuation_db_per_km", 1550.0, a
            ),
        )
        local_catalog = load_catalog(root)
        scenario = scene("exams/exam-b-10g-g655-1550.yaml", catalog_root=root)
        reaches.append(
            constraint_by_name(calculate_reach(scenario, local_catalog), "attenuation").value_km
        )
    assert all(b < a for a, b in zip(reaches, reaches[1:])), reaches


# --- §9.4.2 connector / splice / splitter loss up -> received power & margin down


@pytest.mark.parametrize("loss_each_db", [0.6, 0.7, 0.8, 1.0, 1.5])
def test_connector_loss_up_never_increases_received_power_or_margin(catalog, loss_each_db):
    """PON base: fiber 2.4 + splices 1.2 + splitters 18.0 = 21.6 dB fixed physical.

    connectors = 7 * loss_each_db; PT=0 dBm; sens=-30 dBm; safety=2 dB;
    FEC fixed to 'penalty' 2 dB -> residual = 30 - physical - 4 = 4.4 - 7*loss.
    """
    scenario = with_fec(
        with_connectors(scene("exams/exam-b-pon-6km.yaml"), loss_db_each=loss_each_db),
        2.0,
        "penalty",
    )
    derived_physical = 2.4 + 7 * loss_each_db + 1.2 + 2 * 9.0
    result = calculate_power_budget(scenario, catalog)
    assert result.connector_loss_db == pytest.approx(7 * loss_each_db, rel=REL)
    assert result.physical_loss_db == pytest.approx(derived_physical, rel=REL)
    assert result.received_power_dbm == pytest.approx(-derived_physical, rel=REL)
    assert result.raw_margin_db == pytest.approx(30.0 - derived_physical, rel=REL)
    assert result.residual_margin_db == pytest.approx(26.0 - derived_physical, rel=REL)


def test_connector_loss_sweep_strictly_decreasing(catalog):
    losses = [0.0, 0.3, 0.6, 0.9, 1.2]
    received, margins = [], []
    for loss in losses:
        s = with_fec(
            with_connectors(scene("exams/exam-b-pon-6km.yaml"), loss_db_each=loss),
            2.0,
            "penalty",
        )
        result = calculate_power_budget(s, catalog)
        received.append(result.received_power_dbm)
        margins.append(result.residual_margin_db)
    assert all(b < a for a, b in zip(received, received[1:]))
    assert all(b < a for a, b in zip(margins, margins[1:]))


@pytest.mark.parametrize("loss_each_db", [0.1, 0.2, 0.3, 0.5])
def test_splice_loss_up_never_increases_received_power_or_margin(catalog, loss_each_db):
    """PON explicit_count: 6 splices × loss_each_db; base other physical = 24.6 dB."""
    scenario = with_fec(
        with_splices(
            scene("exams/exam-b-pon-6km.yaml"),
            policy="explicit_count",
            count=6,
            loss_db_each=loss_each_db,
        ),
        2.0,
        "penalty",
    )
    derived_physical = 2.4 + 4.2 + 6 * loss_each_db + 18.0
    result = calculate_power_budget(scenario, catalog)
    assert result.splice_loss_db == pytest.approx(6 * loss_each_db, rel=REL)
    assert result.physical_loss_db == pytest.approx(derived_physical, rel=REL)
    assert result.received_power_dbm == pytest.approx(-derived_physical, rel=REL)
    assert result.residual_margin_db == pytest.approx(26.0 - derived_physical, rel=REL)


@pytest.mark.parametrize("loss_per_output_db", [9.0, 10.0, 11.0, 12.0])
def test_splitter_loss_up_never_increases_received_power_or_margin(
    tmp_path, loss_per_output_db
):
    """PON selects TWO outputs of splitter-1x8-course; explicit insertion loss USED AS-IS.

    Base non-splitter physical = 2.4 + 4.2 + 1.2 = 7.8 dB; splitter = 2*loss.
    """
    root = copy_catalog(tmp_path, f"split-{loss_per_output_db}")
    patch_yaml(
        root,
        "components/splitter-1x8-course.yaml",
        lambda doc: doc.__setitem__("insertion_loss_db_per_output", loss_per_output_db),
    )
    local_catalog = load_catalog(root)
    scenario = with_fec(
        scene("exams/exam-b-pon-6km.yaml", catalog_root=root), 2.0, "penalty"
    )
    derived_physical = 7.8 + 2 * loss_per_output_db
    result = calculate_power_budget(scenario, local_catalog)
    assert result.splitter_loss_db == pytest.approx(2 * loss_per_output_db, rel=REL)
    assert result.physical_loss_db == pytest.approx(derived_physical, rel=REL)
    assert result.received_power_dbm == pytest.approx(-derived_physical, rel=REL)
    assert result.residual_margin_db == pytest.approx(26.0 - derived_physical, rel=REL)
    # Explicit insertion loss is NOT double-counted with ideal 10*log10(8).
    assert "splitter_ideal_loss_used" not in result.warnings


def test_splitter_loss_sweep_strictly_decreasing(tmp_path):
    received, margins = [], []
    for index, loss in enumerate([7.0, 8.0, 9.0, 10.0, 12.0]):
        root = copy_catalog(tmp_path, f"split-sweep-{index}")
        patch_yaml(
            root,
            "components/splitter-1x8-course.yaml",
            lambda doc, x=loss: doc.__setitem__("insertion_loss_db_per_output", x),
        )
        s = with_fec(
            scene("exams/exam-b-pon-6km.yaml", catalog_root=root), 2.0, "penalty"
        )
        result = calculate_power_budget(s, load_catalog(root))
        received.append(result.received_power_dbm)
        margins.append(result.residual_margin_db)
    assert all(b < a for a, b in zip(received, received[1:]))
    assert all(b < a for a, b in zip(margins, margins[1:]))


# --- §9.4.3 transmitter power up -> margin not reduced --------------------------


@pytest.mark.parametrize("tx_dbm", [-4.0, -2.0, 0.0, 2.0, 5.0])
def test_tx_power_up_never_reduces_margin(catalog, tx_dbm):
    """PON with FEC penalty: residual = PT - 25.8 - (-30) - 2(safety) - 2(FEC) = PT + 0.2."""
    scenario = with_fec(
        with_operating_point(scene("exams/exam-b-pon-6km.yaml"), transmitter_power_dbm=tx_dbm),
        2.0,
        "penalty",
    )
    result = calculate_power_budget(scenario, catalog)
    assert result.available_power_budget_db == pytest.approx(tx_dbm + 30.0, rel=REL)
    assert result.received_power_dbm == pytest.approx(tx_dbm - 25.8, rel=REL)
    assert result.raw_margin_db == pytest.approx(tx_dbm + 4.2, rel=REL)
    assert result.residual_margin_db == pytest.approx(tx_dbm + 0.2, rel=REL)


# --- §9.4.4 more sensitive Rx -> budget not reduced ------------------------------


@pytest.mark.parametrize("sensitivity_dbm", [-25.0, -30.0, -35.0, -40.0])
def test_more_sensitive_receiver_never_reduces_budget(catalog, sensitivity_dbm):
    """available = PT - sens = -sens (PT=0); residual = -25.8 - sens - 4."""
    scenario = with_fec(
        with_operating_point(
            scene("exams/exam-b-pon-6km.yaml"), receiver_sensitivity_dbm=sensitivity_dbm
        ),
        2.0,
        "penalty",
    )
    result = calculate_power_budget(scenario, catalog)
    assert result.available_power_budget_db == pytest.approx(-sensitivity_dbm, rel=REL)
    assert result.raw_margin_db == pytest.approx(-25.8 - sensitivity_dbm, rel=REL)
    assert result.residual_margin_db == pytest.approx(-29.8 - sensitivity_dbm, rel=REL)


# --- §9.4.5 spectral width up -> chromatic reach not improved --------------------


@pytest.mark.parametrize("width_nm", [0.02, 0.05, 0.1, 0.2, 0.5, 1.0])
def test_spectral_width_up_never_improves_chromatic_reach(catalog, width_nm):
    """Course 440 convention: Lmax = 440/(B*Δλ*|D|) = 440/(10*Δλ*5) = 8.8/Δλ km."""
    scenario = with_operating_point(
        scene("exams/exam-b-10g-g655-1550.yaml"), spectral_width_nm=width_nm
    )
    derived = 440.0 / (10.0 * width_nm * 5.0)
    dispersion = calculate_dispersion(scenario, catalog)
    reach = calculate_reach(scenario, catalog)
    assert dispersion.Lmax_dispersion_km == pytest.approx(derived, rel=REL)
    assert constraint_by_name(reach, "chromatic_dispersion").value_km == pytest.approx(
        derived, rel=REL
    )
    assert constraint_by_name(reach, "attenuation").value_km == pytest.approx(
        15.6 / 0.37, rel=REL
    )
    assert reach.max_unregenerated_reach_km <= 15.6 / 0.37 + 1e-9


def test_spectral_width_sweep_strictly_decreases_chromatic_reach(catalog):
    widths = [0.02, 0.05, 0.1, 0.2, 0.5, 1.0]
    lmax = [
        calculate_dispersion(
            with_operating_point(
                scene("exams/exam-b-10g-g655-1550.yaml"), spectral_width_nm=w
            ),
            catalog,
        ).Lmax_dispersion_km
        for w in widths
    ]
    assert all(b < a for a, b in zip(lmax, lmax[1:]))


# --- §9.4.6 |D| up -> chromatic reach not improved -------------------------------


@pytest.mark.parametrize("d_ps_nm_km", [2.0, 5.0, 8.0, 12.0, 20.0])
def test_dispersion_magnitude_up_never_improves_reach(tmp_path, d_ps_nm_km):
    """Course 440 convention: Lmax = 440/(10*0.1*|D|) = 440/|D| km.

    Attenuation reach is fixed at 15.6/0.37 = 42.162162... km. The sign of D
    does not change |D| in the reach form, but signed accumulation stays signed.
    """
    root = copy_catalog(tmp_path, f"disp-{d_ps_nm_km}")
    patch_yaml(
        root,
        "fibers/course-g655-1550-exam-b.yaml",
        lambda doc: set_spectral_point(
            doc, "chromatic_dispersion_ps_nm_km", 1550.0, d_ps_nm_km
        ),
    )
    local_catalog = load_catalog(root)
    scenario = scene("exams/exam-b-10g-g655-1550.yaml", catalog_root=root)
    derived = 440.0 / (10.0 * 0.1 * abs(d_ps_nm_km))
    derived_atten = 15.6 / 0.37
    reach = calculate_reach(scenario, local_catalog)
    assert constraint_by_name(reach, "chromatic_dispersion").value_km == pytest.approx(
        derived, rel=REL
    )
    assert constraint_by_name(reach, "attenuation").value_km == pytest.approx(
        derived_atten, rel=REL
    )
    assert reach.limiting_impairment == (
        "chromatic_dispersion" if derived < derived_atten else "attenuation"
    )
    assert reach.max_unregenerated_reach_km == pytest.approx(
        min(derived, derived_atten), rel=REL
    )


# --- §9.4.7 signed DCF reduces residual accumulated dispersion ------------------


@pytest.mark.parametrize("dcf_length_km", [0.0, 1.0, 2.0, 3.0, 4.25])
def test_signed_dcf_reduces_residual_accumulated_dispersion(catalog, dcf_length_km):
    """T2.3 P5 signed accumulation: D_total = (+17)*20 + (-80)*L_dcf ps/nm.

    Per-segment absolute summation (forbidden) would give 340 + 80*L_dcf and
    could never cancel; signed accumulation reaches exactly 0 at L_dcf=4.25 km.
    """
    base = scene("course/t23-p5-smf-dcf.yaml")
    scenario = with_edge_lengths(base, [20.0, dcf_length_km])
    derived = 17.0 * 20.0 + (-80.0) * dcf_length_km
    dispersion = calculate_dispersion(scenario, catalog)
    assert dispersion.D_total_ps_nm == pytest.approx(derived, rel=REL)
    assert dispersion.sigma_chromatic_ps == pytest.approx(
        abs(derived) * 0.2 / 2.35, rel=REL
    )
    assert dispersion.D_total_ps_nm <= 340.0
    if dcf_length_km == 4.25:
        assert dispersion.D_total_ps_nm == pytest.approx(0.0, abs=1e-12)
        assert 340.0 + 80.0 * dcf_length_km == pytest.approx(680.0, rel=REL)
        assert abs(dispersion.D_total_ps_nm) < 1e-9  # abs-per-segment would not cancel


def test_compensation_solver_matches_independent_algebra(catalog):
    """T2.3 P5: bit period 1000/10 = 100 ps; permitted 25 ps;
    L_smf = 25*2.35/(17*0.2) = 17.279411764705882 km;
    L_dcf = 17*L_smf/80 = 3.671875 km; signed residual = 0.
    """
    scenario = scene("course/t23-p5-smf-dcf.yaml")
    derived_smf = 25.0 * 2.35 / (17.0 * 0.2)
    derived_dcf = 17.0 * derived_smf / 80.0
    result = calculate_compensation(scenario, catalog)
    assert result.bit_period_ps == pytest.approx(100.0, rel=REL)
    assert result.permitted_broadening_ps == pytest.approx(25.0, rel=REL)
    assert result.L_smf_km == pytest.approx(derived_smf, rel=REL)
    assert result.L_dcf_km == pytest.approx(derived_dcf, rel=REL)
    assert 17.0 * result.L_smf_km - 80.0 * result.L_dcf_km == pytest.approx(
        0.0, abs=1e-12
    )
    # Algebraic result and slide's rounded 20 km design suggestion stay distinct.
    assert abs(result.L_smf_km - 20.0) > 2.0


# --- §9.4.8 changing profile changes outputs only through changed properties ----


def test_profile_changes_outputs_only_through_changed_properties(tmp_path):
    base_root = copy_catalog(tmp_path, "fiducial")
    changed_root = copy_catalog(tmp_path, "changed-numeric")
    patch_yaml(
        changed_root,
        "fibers/course-g655-1550-exam-b.yaml",
        lambda doc: set_spectral_point(
            doc, "attenuation_db_per_km", 1550.0, 0.35
        ),
    )
    base_catalog = load_catalog(base_root)
    changed_catalog = load_catalog(changed_root)

    def mutate_length(doc):
        doc["route"]["edges"][0]["length_km"] = 10.0
        doc["components"]["connectors"] = {
            "count": 0, "loss_db_each": 0.0, "component_profile_id": None, "assumed": False
        }
        doc["components"]["splices"] = {
            "policy": "explicit_count", "count": 0, "loss_db_each": 0.0,
            "reel_length_km": None,
        }

    fiducial = scene("exams/exam-b-10g-g655-1550.yaml", mutate_length, catalog_root=base_root)
    altered = scene("exams/exam-b-10g-g655-1550.yaml", mutate_length, catalog_root=changed_root)

    b_budget = calculate_power_budget(fiducial, base_catalog)
    c_budget = calculate_power_budget(altered, changed_catalog)
    b_disp = calculate_dispersion(fiducial, base_catalog)
    c_disp = calculate_dispersion(altered, changed_catalog)
    b_pmd = calculate_pmd(fiducial, base_catalog)
    c_pmd = calculate_pmd(altered, changed_catalog)
    b_reach = calculate_reach(fiducial, base_catalog)
    c_reach = calculate_reach(altered, changed_catalog)

    # Only attenuation-dependent quantities change: 10 km * (0.35 - 0.30) = +0.5 dB.
    assert b_budget.fiber_loss_db == pytest.approx(3.0, rel=REL)
    assert c_budget.fiber_loss_db == pytest.approx(3.5, rel=REL)
    assert c_budget.received_power_dbm - b_budget.received_power_dbm == pytest.approx(
        -0.5, rel=REL
    )
    assert c_budget.residual_margin_db - b_budget.residual_margin_db == pytest.approx(
        -0.5, rel=REL
    )
    assert b_budget.connector_loss_db == c_budget.connector_loss_db
    # Dispersion/PMD numeric outputs are untouched by the attenuation change;
    # provenance legitimately differs (the profile file hash changed).
    assert {k: v for k, v in vars(b_disp).items() if k != "provenance"} == {
        k: v for k, v in vars(c_disp).items() if k != "provenance"
    }
    assert {k: v for k, v in vars(b_pmd).items() if k != "provenance"} == {
        k: v for k, v in vars(c_pmd).items() if k != "provenance"
    }
    assert c_reach.attenuation_detail["per_km_db"] - b_reach.attenuation_detail[
        "per_km_db"
    ] == pytest.approx(0.05, rel=REL)

    # Hash metadata follows the changed file; scenario hash is unchanged.
    assert b_budget.provenance["scenario_sha256"] == c_budget.provenance["scenario_sha256"]
    assert (
        b_budget.provenance["profile_sha256"]["course-g655-1550-exam-b"]
        != c_budget.provenance["profile_sha256"]["course-g655-1550-exam-b"]
    )
    assert b_disp.provenance["resolved_inputs"][0]["attenuation"]["source_value"] == 0.3
    assert c_disp.provenance["resolved_inputs"][0]["attenuation"]["source_value"] == 0.35


def test_identical_physical_properties_with_different_profile_id_give_identical_outputs(tmp_path):
    """Only metadata (profile_ids/hashes) changes when a data-only clone is used."""
    root = copy_catalog(tmp_path, "renamed-profile")
    source = root / "fibers" / "course-g655-1550-exam-b.yaml"
    import yaml

    doc = yaml.safe_load(source.read_text(encoding="utf-8"))
    doc["profile_id"] = "probe-g655-identical"
    doc["display_name"] = "Data-only clone with identical physical properties"
    (root / "fibers" / "probe-g655-identical.yaml").write_text(
        yaml.safe_dump(doc, sort_keys=False), encoding="utf-8"
    )

    def switch_profile(d):
        d["route"]["edges"][0]["fiber_profile_id"] = "probe-g655-identical"
        d["route"]["edges"][0]["length_km"] = 10.0

    base_catalog = load_catalog()
    local_catalog = load_catalog(root)
    original = scene("exams/exam-b-10g-g655-1550.yaml", lambda d: d["route"]["edges"][0].__setitem__("length_km", 10.0))
    clone = scene("exams/exam-b-10g-g655-1550.yaml", switch_profile, catalog_root=root)

    for func in (calculate_power_budget, calculate_dispersion, calculate_pmd, calculate_reach):
        a = func(original, base_catalog)
        b = func(clone, local_catalog)
        a_dict = {k: v for k, v in vars(a).items() if k != "provenance"}
        b_dict = {k: v for k, v in vars(b).items() if k != "provenance"}
        assert a_dict == b_dict, f"{func.__name__} changed with identical physical properties"
        assert a.provenance["profile_ids"] != b.provenance["profile_ids"]


# --- §9.4.9 reordering independent passive losses leaves total path loss fixed ----


def test_reordering_independent_passive_losses_preserves_path_loss(catalog):
    """Permutation of other_passive entries cannot change additive dB loss."""
    base = with_fec(scene("exams/exam-b-pon-6km.yaml"), 2.0, "penalty")
    passives = [
        {"name": "filter-a", "loss_db": 1.1},
        {"name": "filter-b", "loss_db": 0.3},
        {"name": "attenuator-c", "loss_db": 2.6},
    ]
    derived = 25.8 + 1.1 + 0.3 + 2.6  # = 29.8 dB
    results = []
    for order in itertools.permutations(passives):
        variant = replace(base, other_passive=tuple(order))
        result = calculate_power_budget(variant, catalog)
        assert result.physical_loss_db == pytest.approx(derived, rel=REL)
        assert result.received_power_dbm == pytest.approx(-derived, rel=REL)
        assert result.raw_margin_db == pytest.approx(30.0 - derived, rel=REL)
        assert result.residual_margin_db == pytest.approx(26.0 - derived, rel=REL)
        assert result.other_passive_db == pytest.approx(4.0, rel=REL)
        results.append(result.physical_loss_db)
    assert len(results) == 6 and len(set(results)) == 1


def test_reordering_series_fiber_spans_preserves_total_fiber_loss(catalog):
    """Addition of span losses in dB is commutative for constant-attenuation spans."""
    from optical_engineering.graph import RouteEdge

    base = scene("course/t23-p2-g653-50km.yaml")
    e1 = RouteEdge(
        "span-a", "TX", "N1", "course-g655-1550-exam-b", 10.0,
        resolve_fiber_properties(load_fiber_profile("course-g655-1550-exam-b"), 1550.0),
    )
    e2 = RouteEdge(
        "span-b", "N1", "RX", "course-g653-1550", 20.0,
        resolve_fiber_properties(load_fiber_profile("course-g653-1550"), 1550.0),
    )
    for edges in ((e1, e2), (e2, e1)):
        variant = replace(
            base,
            edges=edges,
            source="TX",
            destination="RX",
            nodes=(
                {"id": "TX", "kind": "terminal"},
                {"id": "N1", "kind": "junction"},
                {"id": "RX", "kind": "terminal"},
            ),
        )
        result = calculate_power_budget(variant, catalog)
        assert result.fiber_loss_db == pytest.approx(10.0 * 0.3 + 20.0 * 0.35, rel=REL)


# --- §9.4.10 3R resets only declared impairment types ---------------------------


def test_3r_resets_only_profile_declared_impairments(tmp_path, catalog):
    """3R is a distinct idealized element: resets ONLY resets_impairments; never gain."""
    def two_segments(doc):
        doc["route"]["nodes"] = [
            {"id": "TX", "kind": "terminal"},
            {"id": "N1", "kind": "junction"},
            {"id": "N2", "kind": "junction"},
            {"id": "RX", "kind": "terminal"},
        ]
        doc["route"]["edges"] = [
            {"id": "span-1", "from": "TX", "to": "N1", "fiber_profile_id": "course-g655-1550", "length_km": 350.0},
            {"id": "span-2", "from": "N1", "to": "N2", "fiber_profile_id": "course-g655-1550", "length_km": 350.0},
            {"id": "span-3", "from": "N2", "to": "RX", "fiber_profile_id": "course-g655-1550", "length_km": 350.0},
        ]
        doc["repeaters"] = [
            {"kind": "edfa", "node": "N1", "component_profile_id": "edfa-course-example",
             "proposed_gain_db": [30.0], "course_required_gain_db": None},
            {"kind": "regenerator-3r", "node": "N2", "component_profile_id": "regenerator-3r-idealized"},
        ]

    s = scene("course/t23-p4-g655-700km.yaml", two_segments)
    s_no_3r = replace(s, repeaters=(s.repeaters[0],))  # same route, no 3R element
    plan = calculate_repeater_plan(s, catalog)
    assert plan.evidence_class == "gain_budget_estimate"
    assert any("EDFA amplifies; it does NOT reset dispersion" in a for a in plan.assumptions)
    assert any("resets ONLY ['chromatic_dispersion']" in a for a in plan.assumptions)
    assert not any("resets ONLY" in a and "pmd" in a for a in plan.assumptions)
    # v1 required gain = segment FIBER loss only (350 km * 0.35 dB/km = 122.5 dB;
    # aging and splice rate are excluded by documented CONTRACTS §5.8 limitation).
    assert plan.segments[0]["required_gain_db"] == pytest.approx(350.0 * 0.35, rel=REL)
    assert plan.segments[0]["gain_range_ok"] is False  # 122.5 dB > EDFA max 30 dB
    assert plan.segments[1]["required_gain_db"] is None  # 3R is never a gain element
    assert plan.status == "infeasible"

    # Exposure of undeclared resets: only profile declarations can widen the set.
    root = copy_catalog(tmp_path, "wide-3r")
    patch_yaml(
        root,
        "components/regenerator-3r-idealized.yaml",
        lambda doc: doc.__setitem__(
            "resets_impairments", ["chromatic_dispersion", "pmd", "attenuation"]
        ),
    )
    wide_plan = calculate_repeater_plan(
        scene("course/t23-p4-g655-700km.yaml", two_segments, catalog_root=root),
        load_catalog(root),
    )
    assert any(
        "resets ONLY ['chromatic_dispersion', 'pmd', 'attenuation']" in a
        for a in wide_plan.assumptions
    )
    # v1 applies no silent impairment reset (nor arithmetic) when a 3R is added;
    # only the provenance component-profile metadata changes.
    for func in (calculate_dispersion, calculate_pmd):
        a = func(s, catalog)
        b = func(s_no_3r, catalog)
        assert {k: v for k, v in vars(a).items() if k != "provenance"} == {
            k: v for k, v in vars(b).items() if k != "provenance"
        }
    assert "regenerator-3r-idealized" in calculate_dispersion(
        s, catalog
    ).provenance["component_profile_ids"]
    assert "regenerator-3r-idealized" not in calculate_dispersion(
        s_no_3r, catalog
    ).provenance["component_profile_ids"]


# --- §9.4.11 non-limiting parameter must not flip limiting impairment -----------


@pytest.mark.parametrize("width_nm", [0.02, 0.05, 0.1, 0.2])
def test_varying_non_limiting_spectral_width_keeps_attenuation_limiting(catalog, width_nm):
    """G.652B@1310: attenuation reach = 15.6/0.47 = 33.191489... km;
    dispersion reach = 440/(10*width*2) = 22/width >= 110 km > attenuation.
    """
    scenario = with_operating_point(
        scene("exams/exam-b-10g-g652b-1310.yaml"), spectral_width_nm=width_nm
    )
    derived_atten = (17.0 - 1.4) / (0.4 + 0.05 + 0.1 / 5.0)
    derived_disp = 440.0 / (10.0 * width_nm * 2.0)
    assert derived_disp > derived_atten
    reach = calculate_reach(scenario, catalog)
    assert reach.limiting_impairment == "attenuation"
    assert reach.max_unregenerated_reach_km == pytest.approx(derived_atten, rel=REL)


@pytest.mark.parametrize("equipment_aging_db", [0.0, 1.0, 3.0, 5.0])
def test_varying_non_limiting_reserve_keeps_dispersion_limiting(catalog, equipment_aging_db):
    """G.655@1550 at 100 Gbps: dispersion reach = 440/(100*0.1*5) = 8.8 km;
    attenuation reach = (20 - equipment_aging - 1 - 1 - 1.4)/0.37 >= 31.35 km > 8.8.
    """
    scenario = with_reserves(
        with_operating_point(
            scene("exams/exam-b-10g-g655-1550.yaml"), bit_rate_gbps=100.0
        ),
        equipment_aging_db=equipment_aging_db,
    )
    derived_atten = (20.0 - equipment_aging_db - 1.0 - 1.0 - 1.4) / 0.37
    assert derived_atten > 8.8
    reach = calculate_reach(scenario, catalog)
    assert reach.limiting_impairment == "chromatic_dispersion"
    assert reach.max_unregenerated_reach_km == pytest.approx(8.8, rel=REL)


# --- Separate attenuation / chromatic / PMD constraints (plan §9.4, §5.6) --------


@pytest.mark.parametrize(
    "allowable_delay_ps,expected_pmd_limit_km,expected_limiting",
    [
        (None, None, "attenuation"),
        (4.2, 1764.0, "attenuation"),
        (0.42, 17.64, "pmd"),
        (0.0, 0.0, "pmd"),
    ],
)
def test_pmd_constraint_independent_and_threshold_gated(
    catalog, allowable_delay_ps, expected_pmd_limit_km, expected_limiting
):
    """PMD delay = 0.1*sqrt(L); L_pmd = (allowable/0.1)^2 km.

    Without an explicit threshold PMD is not_evaluated (never pass); with one it
    is an independent constraint competing with attenuation (42.162 km) and
    chromatic dispersion (88 km).
    """
    scenario = with_pmd(
        scene("exams/exam-b-10g-g655-1550.yaml"),
        allowable_delay_ps=allowable_delay_ps,
    )
    reach = calculate_reach(scenario, catalog)
    pmd_con = constraint_by_name(reach, "pmd")
    assert constraint_by_name(reach, "attenuation").value_km == pytest.approx(
        15.6 / 0.37, rel=REL
    )
    assert constraint_by_name(reach, "chromatic_dispersion").value_km == pytest.approx(
        88.0, rel=REL
    )
    if expected_pmd_limit_km is None:
        assert pmd_con.status == "not_evaluated"
        assert pmd_con.missing_input is not None
        assert "pmd.allowable_delay_ps" in pmd_con.missing_input
        assert reach.status == "indeterminate"
    else:
        assert pmd_con.status == "evaluated"
        assert pmd_con.value_km == pytest.approx(expected_pmd_limit_km, rel=REL)
        assert reach.limiting_impairment == expected_limiting
        assert reach.max_unregenerated_reach_km == pytest.approx(
            min(15.6 / 0.37, 88.0, expected_pmd_limit_km), rel=REL
        )


# --- Wavelength resolution & dimensional/boundary guards (plan §9.1/§9.2) --------


@pytest.mark.parametrize(
    "wavelength_nm,expected_attenuation,expected_dispersion,expected_method",
    [
        (1300.0, 0.4, 3.0, "exact"),
        (1550.0, None, 20.0, "exact"),
        (1400.0, None, 9.8, "linear_interpolation"),
    ],
)
def test_wavelength_resolution_exact_interpolation_and_absent(
    catalog, wavelength_nm, expected_attenuation, expected_dispersion, expected_method
):
    """course-g652 declares D(1300)=3, D(1550)=20, attenuation(1300)=0.4,
    interpolation: linear, coverage [1280, 1580] nm.
    At 1400 nm: D = 3 + (20-3)*(1400-1300)/(1550-1300) = 9.8 ps/(nm*km);
    attenuation has a single point -> 'absent' (A0-2), never extrapolated.
    """
    profile = load_fiber_profile("course-g652")
    resolved = resolve_fiber_properties(profile, wavelength_nm)
    assert resolved.attenuation_db_per_km == expected_attenuation
    assert resolved.chromatic_dispersion_ps_nm_km == pytest.approx(
        expected_dispersion, rel=REL
    )
    assert resolved.resolution["dispersion"].method == expected_method


@pytest.mark.parametrize("wavelength_nm", [1279.9, 1580.1, 900.0])
def test_out_of_coverage_wavelength_rejected(catalog, wavelength_nm):
    from optical_engineering.errors import WavelengthRangeError

    profile = load_fiber_profile("course-g652")
    with pytest.raises(WavelengthRangeError, match="wavelength_out_of_coverage:"):
        resolve_fiber_properties(profile, wavelength_nm)


def test_interpolation_undeclared_is_rejected(tmp_path):
    from optical_engineering.errors import WavelengthRangeError

    root = copy_catalog(tmp_path, "no-interp")
    patch_yaml(
        root,
        "fibers/course-g652.yaml",
        lambda doc: doc["spectral_properties"].__setitem__("interpolation", None),
    )
    local_catalog = load_catalog(root)
    profile = local_catalog.fibers["course-g652"]
    with pytest.raises(WavelengthRangeError, match="interpolation_undeclared:"):
        resolve_fiber_properties(profile, 1400.0)
    # Exact declared points remain usable even without interpolation.
    assert resolve_fiber_properties(profile, 1300.0).chromatic_dispersion_ps_nm_km == 3.0


@pytest.mark.parametrize(
    "bad_value,prefix",
    [
        (float("nan"), "nan_value:"),
        (float("inf"), "infinity_value:"),
        (True, "bool_as_number:"),
        (-1.0, "negative_length:"),
    ],
)
def test_dimensional_guards_reject_non_finite_bool_and_negative_length(bad_value, prefix):
    from optical_engineering.units import check_number

    with pytest.raises(UnitError, match=prefix):
        check_number(bad_value, "length_km", minimum=0.0)


def test_unknown_unit_rejected():
    from optical_engineering.units import validate_unit

    with pytest.raises(UnitError, match="unknown_unit:"):
        validate_unit("ps/km", ("ps/sqrt-km",))


def test_profile_schema_version_rejected(tmp_path):
    root = copy_catalog(tmp_path, "stale-profile")
    patch_yaml(
        root,
        "fibers/course-g655-1550.yaml",
        lambda doc: doc.__setitem__("fiber_profile_schema_version", 99),
    )
    with pytest.raises(ProfileSchemaError, match="unsupported_schema_version:"):
        load_catalog(root)
