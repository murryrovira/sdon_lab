#!/usr/bin/env python3
"""TASK-LE-009 (A5 independent adversarial review) — Check 1: golden independence.

Re-derives golden values BY HAND from:
  * AI_AGENT_PLAN_OPTICAL_LINK_ENGINEERING.md §5 (formula conventions) and
    §8 Phase 4 (stated course/exam values), and
  * the landed scenario YAML inputs (engineering/scenarios/**).

This script deliberately does NOT import optical_engineering and does NOT read
expected-values.json until the comparison step at the end. Every value below
is computed from the plan's frozen formulas with explicit unit annotations.
The landed YAMLs are parsed only to confirm the SCENARIO INPUTS the engine
will see match the inputs the hand derivation used (input-parity guard).

Exit 0 = every hand-derived value matches the fixture within the fixture's
own stated tolerance; exit 1 = divergence (reported, never patched).
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]
FIXTURE = REPO / "engineering/tests/fixtures/golden/expected-values.json"

# --- the plan's frozen formulas (plan §5.4 / §5.5 / §5.2, CONTRACTS §5) --------
COURSE_REACH_COEFF = 440.0  # course unit convention, NOT universal (plan §12.3)
GAUSSIAN_FWHM = 2.35  # course FWHM->sigma factor (plan §5.4)


def dispersion_reach_km(
    bit_rate_gbps: float, delta_lambda_nm: float, d_ps_nm_km: float
) -> float:
    """Lmax = 440 / (B_Gbps * dl_nm * |D_ps/(nm km)|)  -> km (plan §5.4)."""
    return COURSE_REACH_COEFF / (bit_rate_gbps * delta_lambda_nm * abs(d_ps_nm_km))


def max_bit_rate_gbps(
    length_km: float, delta_lambda_nm: float, d_ps_nm_km: float
) -> float:
    """B_max = 440 / (L_km * dl_nm * |D|) -> Gbps (A0-3 inverse form)."""
    return COURSE_REACH_COEFF / (length_km * delta_lambda_nm * abs(d_ps_nm_km))


def sigma_ps(d_total_ps_nm: float, delta_lambda_nm: float) -> float:
    """sigma = |D_total| * dl / 2.35 -> ps (plan §5.4)."""
    return abs(d_total_ps_nm) * delta_lambda_nm / GAUSSIAN_FWHM


def atten_reach_km(available_db: float, fixed_db: float, per_km_db: float) -> float:
    """L = (available - fixed) / per_km -> km (A0-6; available = PT - sens)."""
    return (available_db - fixed_db) / per_km_db


def discrete_reel_splices(length_km: float, reel_km: float) -> int:
    """ceil(L / reel) - 1, clamped at 0 (plan §5.3 discrete policy)."""
    return max(0, math.ceil(length_km / reel_km) - 1)


failures: list[str] = []
checked = 0


def check(label: str, derived: float, expected: float, tol: float = 1e-9) -> None:
    global checked
    checked += 1
    if tol == 0.0:
        ok = derived == expected
    else:
        ok = (
            math.isclose(derived, expected, rel_tol=tol, abs_tol=0.0)
            if expected != 0
            else abs(derived) <= tol
        )
    if not ok:
        failures.append(
            f"{label}: hand-derived {derived!r} != fixture {expected!r} (tol {tol})"
        )
    print(
        f"  [{'OK ' if ok else 'FAIL'}] {label}: hand {derived!r} vs fixture {expected!r}"
    )


def check_str(label: str, derived: str, expected: str) -> None:
    global checked
    checked += 1
    ok = derived == expected
    if not ok:
        failures.append(f"{label}: hand-derived {derived!r} != fixture {expected!r}")
    print(
        f"  [{'OK ' if ok else 'FAIL'}] {label}: hand {derived!r} vs fixture {expected!r}"
    )


def main() -> int:
    fixture = json.loads(FIXTURE.read_text())
    scen = fixture["scenarios"]

    # ---- input parity: landed YAMLs must carry the inputs used below ----------
    def load_scenario(rel: str) -> dict:
        return yaml.safe_load((REPO / rel).read_text())

    p2 = load_scenario("engineering/scenarios/course/t23-p2-g653-50km.yaml")
    assert p2["operating_point"]["transmitter_power_dbm"] == -3.0
    assert p2["operating_point"]["receiver_sensitivity_dbm"] == -38.0
    assert p2["operating_point"]["bit_rate_gbps"] == 0.622
    assert p2["operating_point"]["spectral_width_nm"] == 2.0
    assert p2["route"]["edges"][0]["length_km"] == 50.0
    assert p2["components"]["splices"]["policy"] == "discrete_reel_count"
    assert p2["components"]["connectors"]["count"] == 2

    p4 = load_scenario("engineering/scenarios/course/t23-p4-g655-700km.yaml")
    assert p4["operating_point"]["transmitter_power_dbm"] == 0.0
    assert p4["operating_point"]["receiver_sensitivity_dbm"] == -35.0
    assert p4["route"]["edges"][0]["length_km"] == 700.0
    assert p4["components"]["splices"]["policy"] == "course_reel_rate"
    assert p4["repeaters"][0]["course_required_gain_db"] == 135.9
    assert p4["repeaters"][0]["proposed_gain_db"] == [30.0, 30.0, 25.0, 25.0, 25.0]

    pon = load_scenario("engineering/scenarios/exams/exam-b-pon-6km.yaml")
    assert pon["operating_point"]["transmitter_power_dbm"] == 0.0
    assert pon["operating_point"]["receiver_sensitivity_dbm"] == -30.0
    assert pon["fec"]["value_db"] == 2.0 and pon["fec"]["treatment"] == "ambiguous"
    assert pon["route"]["edges"][0]["length_km"] == 6.0

    print("input-parity guards: landed YAMLs match hand-derivation inputs")

    # ---- 1. T2.3 P1a dispersion reaches (plan §8 P1: D=3@1300, D=20@1550,
    #      dl=3 nm, B=155 Mbps = 0.155 Gbps) ------------------------------------
    v = scen["t23-p1a-1300"]["values"]["dispersion_reach_km"]
    check(
        "P1a 1300nm reach km = 440/(0.155*3*3)",
        dispersion_reach_km(0.155, 3.0, 3.0),
        v["expected"],
    )
    v = scen["t23-p1a-1550"]["values"]["dispersion_reach_km"]
    check(
        "P1a 1550nm reach km = 440/(0.155*3*20)",
        dispersion_reach_km(0.155, 3.0, 20.0),
        v["expected"],
    )

    # ---- 2. T2.3 P1b inverse bit rates (60-vs-50 km discrepancy preserved) ----
    v = scen["t23-p1b-50km"]["values"]["max_bit_rate_gbps"]
    check(
        "P1b 50km Bmax Gbps = 440/(50*3*3)",
        max_bit_rate_gbps(50.0, 3.0, 3.0),
        v["expected"],
    )
    v = scen["t23-p1b-60km-variant"]["values"]["max_bit_rate_gbps"]
    check(
        "P1b 60km Bmax Gbps = 440/(60*3*3)",
        max_bit_rate_gbps(60.0, 3.0, 3.0),
        v["expected"],
    )

    # ---- 3. T2.3 P2 power budget + dispersion reach ---------------------------
    # discrete splices: ceil(50/2)-1 = 24; loss 24*0.1 = 2.4 dB (NOT continuous 2.5)
    n_sp = discrete_reel_splices(50.0, 2.0)
    check_str(
        "P2 splice count",
        str(n_sp),
        str(scen["t23-p2"]["values"]["splice_count"]["expected"]),
    )
    v = scen["t23-p2"]["values"]
    check("P2 splice_loss_db = 24*0.1", 24 * 0.1, v["splice_loss_db"]["expected"])
    check(
        "P2 fiber_loss_db (bundled (0.35+0.05)*50)",
        (0.35 + 0.05) * 50.0,
        v["fiber_loss_db"]["expected"],
    )
    check(
        "P2 fiber without aging = 0.35*50",
        0.35 * 50.0,
        v["fiber_loss_without_aging_db"]["expected"],
    )
    check("P2 fiber aging = 0.05*50", 0.05 * 50.0, v["fiber_aging_db"]["expected"])
    check("P2 connector_loss_db = 2*0.7", 2 * 0.7, v["connector_loss_db"]["expected"])
    check(
        "P2 total_allocated_db = 20.0+2.4+1.4+(3+1+1)",
        20.0 + 2.4 + 1.4 + (3.0 + 1.0 + 1.0),
        v["total_allocated_db"]["expected"],
    )
    check(
        "P2 excess margin = (PT-sens) - 28.8 = 35-28.8",
        (-3.0 - (-38.0)) - 28.8,
        v["excess_margin_db"]["expected"],
    )
    check(
        "P2 dispersion reach = 440/(0.622*2*3)",
        dispersion_reach_km(0.622, 2.0, 3.0),
        v["dispersion_reach_km"]["expected"],
    )
    check(
        "P2 continuous-policy contrast = (0.1/2)*50 = 2.5 (policy discriminator)",
        (0.1 / 2.0) * 50.0,
        v["continuous_rate_splice_loss_db_contrast"]["expected"],
    )

    # ---- 4. T2.3 P3: 2.5 Gbps on the same link --------------------------------
    v = scen["t23-p3"]["values"]
    check(
        "P3 reach = 440/(2.5*2*3)",
        dispersion_reach_km(2.5, 2.0, 3.0),
        v["dispersion_reach_km"]["expected"],
    )
    check_str(
        "P3 50km feasible on dispersion?",
        "false",
        str(v["feasible_50km_on_dispersion"]["expected"]).lower(),
    )
    check(
        "P3 delta_lambda_max for 50km = 440/(50*2.5*3)",
        COURSE_REACH_COEFF / (50.0 * 2.5 * 3.0),
        v["delta_lambda_max_for_50km_nm"]["expected"],
    )
    check(
        "P3 reach at dl=1nm = 440/(2.5*1*3)",
        dispersion_reach_km(2.5, 1.0, 3.0),
        v["dispersion_reach_at_1nm_km"]["expected"],
    )

    # ---- 5. T2.3 P4 / Exam V P2: 700 km G.655 ---------------------------------
    v = scen["t23-p4-exam-v-p2"]["values"]
    check(
        "P4 splice-equivalent = 0.1/2 = 0.05 dB/km",
        0.1 / 2.0,
        v["splice_equivalent_attenuation_db_per_km"]["expected"],
    )
    check(
        "P4 total coefficient = 0.35+0.05+0.05 = 0.45",
        0.35 + 0.05 + 0.05,
        v["total_attenuation_coefficient_db_per_km"]["expected"],
    )
    check(
        "P4 available = 0-(-35) = 35",
        0.0 - (-35.0),
        v["available_budget_db"]["expected"],
    )
    check(
        "P4 usable = 35 - 1.4 - 5 = 28.6",
        35.0 - 2 * 0.7 - 5.0,
        v["usable_for_fiber_db"]["expected"],
    )
    check(
        "P4 atten reach = 28.6/0.45",
        atten_reach_km(35.0, 1.4 + 5.0, 0.45),
        v["attenuation_reach_km"]["expected"],
    )
    check(
        "P4 dispersion reach = 440/(2.5*0.1*5) = 352",
        dispersion_reach_km(2.5, 0.1, 5.0),
        v["dispersion_reach_km"]["expected"],
    )
    check_str(
        "P4 limiting impairment", "attenuation", v["limiting_impairment"]["expected"]
    )
    # 135.9 dB: HAND-CHECKED as UNRECONCILABLE. Candidates:
    #   plan's own stated convention: 350*0.45 - 1.4 - 5 = 151.1
    #   discrete splices (ceil(350/2)-1 = 174): 350*0.40 - 17.4 - 1.4 - 5 = 116.2
    # exact 135.9 reproductions require double-counted splices or 3/6 connectors
    # (DERIVATION.md §4a); 135.9/0.45 = 302.0 km exactly (undocumented intermediate).
    check(
        "P4 gain candidate continuous = 350*0.45-1.4-5",
        350.0 * 0.45 - 1.4 - 5.0,
        v["gain_candidate_continuous_db"]["expected"],
    )
    check(
        "P4 gain candidate discrete = 350*0.40-174*0.1-1.4-5",
        350.0 * 0.40 - 174 * 0.1 - 1.4 - 5.0,
        v["gain_candidate_discrete_db"]["expected"],
    )
    check(
        "P4 proposed amp total = 2*30+3*25 = 135",
        2 * 30.0 + 3 * 25.0,
        v["proposed_amplifier_total_db"]["expected"],
    )
    check(
        "P4 shortfall vs course claim = 135.9-135.0 = 0.9",
        135.9 - 135.0,
        v["shortfall_vs_course_claim_db"]["expected"],
    )
    check(
        "P4 shortfall vs continuous candidate = 151.1-135.0 = 16.1",
        151.1 - 135.0,
        v["shortfall_vs_continuous_candidate_db"]["expected"],
    )
    check_str(
        "P4 PMD feasibility (no threshold)",
        "not_evaluated",
        v["pmd_feasibility"]["expected"],
    )
    # the 135.9 claim itself must be echoed EXACTLY (fixture tolerance null)
    check_str(
        "P4 course claim echo 135.9",
        "135.9",
        str(v["half_route_gain_requirement_db_course_claim"]["expected"]),
    )
    # cross-check the UNRECONCILABLE verdict arithmetic:
    assert abs(135.9 / 0.45 - 302.0) < 1e-12, (
        "135.9/0.45 must equal 302.0 exactly (DERIVATION §4a observation)"
    )

    # ---- 6. T2.3 P5: SMF+DCF signed compensation ------------------------------
    v = scen["t23-p5"]["values"]
    check(
        "P5 bit period = 1000/10 = 100 ps",
        1000.0 / 10.0,
        v["bit_period_ps"]["expected"],
    )
    check(
        "P5 permitted broadening = 100/4 = 25 ps",
        100.0 / 4.0,
        v["permitted_broadening_ps"]["expected"],
    )
    l_smf = 25.0 * GAUSSIAN_FWHM / (17.0 * 0.2)  # solve |D|*L*dl/2.35 = 25
    check(
        "P5 L_smf = 25*2.35/(17*0.2)", l_smf, v["smf_length_km_algebraic"]["expected"]
    )
    l_dcf = 17.0 * l_smf / 80.0  # zero signed residual
    check("P5 L_dcf = 17*L_smf/80", l_dcf, v["dcf_length_km_zero_residual"]["expected"])
    residual = 17.0 * l_smf + (-80.0) * l_dcf  # signed cancellation
    check(
        "P5 signed residual = 0 (per-segment abs would give 587.5)",
        residual,
        v["residual_signed_dispersion_ps_nm"]["expected"],
        tol=1e-9,
    )
    check(
        "P5 uncompensated 20km broadening = 17*20*0.2/2.35",
        sigma_ps(17.0 * 20.0, 0.2),
        v["uncompensated_20km_broadening_ps"]["expected"],
    )
    check(
        "P5 DCF at 20km SMF = 17*20/80 = 4.25",
        17.0 * 20.0 / 80.0,
        v["dcf_length_at_20km_smf_km"]["expected"],
    )

    # ---- 7. Exam B/V P1: 6 km PON, ambiguous FEC -------------------------------
    v = scen["exam-b-v-p1-pon-6km"]["values"]
    check("PON fiber = 6*0.4 = 2.4", 6.0 * 0.4, v["fiber_loss_db"]["expected"])
    check("PON connectors = 7*0.6 = 4.2", 7 * 0.6, v["connector_loss_db"]["expected"])
    check("PON splices = 6*0.2 = 1.2", 6 * 0.2, v["splice_loss_db"]["expected"])
    check(
        "PON splitters = 2*9.0 = 18.0 (explicit loss AS-IS)",
        2 * 9.0,
        v["splitter_loss_db"]["expected"],
    )
    phys = 2.4 + 4.2 + 1.2 + 18.0
    check("PON physical total = 25.8", phys, v["physical_loss_total_db"]["expected"])
    check(
        "PON received = 0 - 25.8 = -25.8 dBm",
        0.0 - phys,
        v["received_power_dbm"]["expected"],
    )
    check(
        "PON available budget = 0-(-30) = 30.0",
        0.0 - (-30.0),
        v["raw_power_budget_available_db"]["expected"],
    )
    check(
        "PON raw margin = -25.8-(-30) = 4.2",
        -25.8 - (-30.0),
        v["raw_receiver_margin_db"]["expected"],
    )
    check(
        "PON residual FEC=penalty = 30-25.8-2-2 = 0.2",
        30.0 - phys - 2.0 - 2.0,
        v["residual_margin_fec_as_penalty_db"]["expected"],
    )
    check(
        "PON residual FEC=gain = 30-25.8-2+2 = 4.2",
        30.0 - phys - 2.0 + 2.0,
        v["residual_margin_fec_as_coding_gain_db"]["expected"],
    )
    check_str(
        "PON overall status (ambiguous FEC)",
        "indeterminate",
        v["overall_status"]["expected"],
    )

    # ---- 8. Exam B P2: G.652B@1310 and G.655@1550 ------------------------------
    for key, alpha, d_coeff, pmd_coeff in (
        ("exam-b-p2-g652b-1310", 0.4, 2.0, 0.2),
        ("exam-b-p2-g655-1550", 0.3, 5.0, 0.1),
    ):
        v = scen[key]["values"]
        splice_eq = 0.1 / 5.0
        coeff = alpha + 0.05 + splice_eq
        check(
            f"{key} splice-equivalent = 0.1/5 = 0.02",
            splice_eq,
            v["splice_equivalent_attenuation_db_per_km"]["expected"],
        )
        check(
            f"{key} total coefficient = {alpha}+0.05+0.02",
            coeff,
            v["total_attenuation_coefficient_db_per_km"]["expected"],
        )
        usable = (-3.0 - (-25.0)) - 2 * 0.7 - 5.0  # 22 - 1.4 - 5 = 15.6
        if "usable_for_fiber_db" in v:
            check(
                f"{key} usable = 22-1.4-5 = 15.6",
                usable,
                v["usable_for_fiber_db"]["expected"],
            )
        reach = usable / coeff
        check(
            f"{key} atten reach = 15.6/{coeff}",
            reach,
            v["attenuation_reach_km"]["expected"],
        )
        check(
            f"{key} dispersion reach = 440/(10*0.1*{d_coeff})",
            dispersion_reach_km(10.0, 0.1, d_coeff),
            v["dispersion_reach_km"]["expected"],
        )
        check_str(
            f"{key} limiting impairment",
            "attenuation",
            v["limiting_impairment"]["expected"],
        )
        check(
            f"{key} PMD delay at reach = {pmd_coeff}*sqrt({reach:.6f})",
            pmd_coeff * math.sqrt(reach),
            v["pmd_delay_at_attenuation_reach_ps"]["expected"],
        )
        check_str(
            f"{key} PMD feasibility (no threshold)",
            "not_evaluated",
            v["pmd_feasibility"]["expected"],
        )
        check(
            f"{key} reach @0 connectors = 17.0/{coeff}",
            17.0 / coeff,
            v["attenuation_reach_at_0_connectors_km"]["expected"],
        )
        check(
            f"{key} reach @4 connectors = 14.2/{coeff}",
            14.2 / coeff,
            v["attenuation_reach_at_4_connectors_km"]["expected"],
        )
        # monotonicity anchors (plan §9.4): 0 > 2 > 4 connectors
        assert (
            v["attenuation_reach_at_0_connectors_km"]["expected"]
            > v["attenuation_reach_km"]["expected"]
            > v["attenuation_reach_at_4_connectors_km"]["expected"]
        )

    # ---- 9. property anchors stated in the fixture ------------------------------
    anchors = scen["exam-b-p2-g652b-1310"]["values"]
    anchors2 = scen["exam-b-p2-g655-1550"]["values"]
    assert (
        anchors["attenuation_reach_km"]["expected"]
        < anchors2["attenuation_reach_km"]["expected"]
    ), (
        "higher-loss fiber (0.47 coeff) must have SHORTER reach than 0.37 coeff at identical budget"
    )

    print(f"\nhand-checked values: {checked}")
    if failures:
        print("FAILURES:")
        for f in failures:
            print("  " + f)
        return 1
    print(
        "RESULT: PASS — all hand-derived values agree with expected-values.json "
        "within the fixture's own stated tolerances; inputs in landed YAMLs match."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
