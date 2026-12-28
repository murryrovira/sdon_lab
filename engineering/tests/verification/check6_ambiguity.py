#!/usr/bin/env python3
"""TASK-LE-009 (A5 adversarial review) — Check 6: ambiguity handling.

Verifies, against the LANDED engine + landed scenarios (expected semantics
from CONTRACTS §5.2/§5.3/§5.5, amendments A0-5/A0-7/A0-11, plan §8/§12.4 —
never from engine output):

6a. Ambiguous FEC (exam-b-pon-6km, exam-v-pon-6km): BOTH interpretations
    present (coding_gain +2 dB -> residual 4.2; penalty -2 dB -> residual 0.2),
    warning ``fec_treatment_ambiguous`` fires, overall status ``indeterminate``,
    single-valued fec_effective_db/residual_margin_db stay null.
6b. PMD without threshold: every scenario with pmd.allowable_delay_ps null ->
    PMD feasibility ``not_evaluated`` (never pass/feasible); null edge lengths
    (A0-5) -> semantic-null route delay; informational delay at the
    hand-derived attenuation reach via the pure core.
6c. Splice policy is per-scenario and never switched silently: P2 pins
    discrete_reel_count (24 splices / 2.4 dB), P4 + exam-b-10g pin
    course_reel_rate; each result echoes its own policy; null-length
    course_reel_rate splice loss is a semantic null, never 0.0.
6d. T2.3 P4 135.9 dB is a FLAGGED course claim, never a derived result:
    repeater plan echoes the declared claim, engine-required gain is null
    (unanchored), shortfall 0.9 dB flagged vs the claim ONLY, plan status
    infeasible, never 'sufficient'.
6e. 60-vs-50 km discrepancy preserved: t23-p1b-50km.yaml keeps the worked
    solution's 50 km and its assumptions flag the statement's 60 km; the 60 km
    variant (in-memory) yields 0.8148 Gbps; no file silently 'corrects'.

Exit 0 = all hold; exit 1 = any violation (printed).
"""

from __future__ import annotations

import math
import sys
from dataclasses import replace
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "engineering"))

from optical_engineering.budget import calculate_power_budget  # noqa: E402
from optical_engineering.catalog import load_catalog  # noqa: E402
from optical_engineering.models import pmd as pmd_model  # noqa: E402
from optical_engineering.models.pmd import pmd_delay_ps  # noqa: E402
from optical_engineering.models.chromatic_dispersion import calculate_dispersion  # noqa: E402
from optical_engineering.repeaters import calculate_repeater_plan  # noqa: E402
from optical_engineering.scenario import load_scenario  # noqa: E402

SCEN = REPO / "engineering/scenarios"
failures: list[str] = []


def fail(msg: str) -> None:
    failures.append(msg)
    print(f"  [FAIL] {msg}")


def ok(msg: str) -> None:
    print(f"  [OK ] {msg}")


def near(a, b, tol: float = 1e-9) -> bool:
    return a is not None and b is not None and math.isclose(a, b, rel_tol=tol)


def main() -> int:
    catalog = load_catalog()

    # ---- 6a. ambiguous FEC -> BOTH + warning + indeterminate ------------------
    for rel in ("exams/exam-b-pon-6km.yaml", "exams/exam-v-pon-6km.yaml"):
        scen = load_scenario(SCEN / rel)
        budget = calculate_power_budget(scen, catalog)
        tag = rel
        interps = {i.treatment: i for i in budget.fec_interpretations or ()}
        if set(interps) != {"coding_gain", "penalty"}:
            fail(f"{tag}: expected BOTH FEC interpretations, got {sorted(interps)}")
            continue
        gain = interps["coding_gain"]
        pen = interps["penalty"]
        if not near(gain.fec_effective_db, 2.0) or not near(
            gain.residual_margin_db, 4.2
        ):
            fail(
                f"{tag}: coding_gain interpretation wrong: eff={gain.fec_effective_db}, res={gain.residual_margin_db} (want +2.0 / 4.2)"
            )
            continue
        if not near(pen.fec_effective_db, -2.0) or not near(
            pen.residual_margin_db, 0.2
        ):
            fail(
                f"{tag}: penalty interpretation wrong: eff={pen.fec_effective_db}, res={pen.residual_margin_db} (want -2.0 / 0.2)"
            )
            continue
        if budget.fec_effective_db is not None or budget.residual_margin_db is not None:
            fail(
                f"{tag}: single-valued fec_effective_db/residual_margin_db must stay null under ambiguity (got {budget.fec_effective_db}, {budget.residual_margin_db})"
            )
            continue
        if not any("fec_treatment_ambiguous" in w for w in budget.warnings):
            fail(f"{tag}: warning fec_treatment_ambiguous missing: {budget.warnings}")
            continue
        if budget.status != "indeterminate":
            fail(f"{tag}: status must be indeterminate, got {budget.status}")
            continue
        ok(
            f"{tag}: ambiguous FEC -> both interpretations (+2/-2 dB, residuals 4.2/0.2), warning fired, status indeterminate, single-valued fields null"
        )

    # ---- 6b. PMD without threshold -> not_evaluated, never pass ---------------
    pmd_files = sorted(SCEN.rglob("*.yaml"))
    checked = 0
    for path in pmd_files:
        scen = load_scenario(path)
        if scen.pmd is None:
            continue
        threshold = (scen.pmd or {}).get("allowable_delay_ps")
        result = pmd_model.calculate_pmd(scen, catalog)
        checked += 1
        if threshold is None:
            if result.feasibility != "not_evaluated":
                fail(
                    f"{path.name}: PMD feasibility without threshold must be not_evaluated, got {result.feasibility!r}"
                )
            if result.status == "feasible":
                fail(
                    f"{path.name}: PMD result status must never be feasible without a threshold"
                )
        else:
            if result.feasibility != "evaluated":
                fail(
                    f"{path.name}: PMD with declared threshold must be evaluated, got {result.feasibility!r}"
                )
    if checked == 0:
        fail("no scenarios with a pmd block found")
    else:
        ok(
            f"{checked} scenarios with pmd blocks: all threshold-less PMD results not_evaluated (never pass/feasible)"
        )

    # informational delay at the attenuation reach (A0-5: edge lengths null ->
    # scenario-level delay is a semantic null; the informational figure is the
    # pure core evaluated at the hand-derived reach, DERIVATION.md §7):
    for rel, coeff, reach in (
        ("exams/exam-b-10g-g652b-1310.yaml", 0.2, 33.191489361702125),
        ("exams/exam-b-10g-g655-1550.yaml", 0.1, 42.16216216216216),
    ):
        scen = load_scenario(SCEN / rel)
        result = pmd_model.calculate_pmd(scen, catalog)
        if result.pmd_delay_ps is not None:
            fail(
                f"{rel}: null edge lengths must yield semantic-null route delay, got {result.pmd_delay_ps}"
            )
            continue
        expected_delay = coeff * math.sqrt(reach)  # hand-derived
        if not near(pmd_delay_ps(coeff, reach), expected_delay, 1e-12):
            fail(
                f"{rel}: pure-core PMD delay at reach wrong: {pmd_delay_ps(coeff, reach)} vs {expected_delay}"
            )
        else:
            ok(
                f"{rel}: route delay semantic null (A0-5); informational delay at hand-derived reach = {expected_delay:.6f} ps"
            )

    # ---- 6c. splice policy per-scenario, echoed, never switched ---------------
    p2 = load_scenario(SCEN / "course/t23-p2-g653-50km.yaml")
    p4 = load_scenario(SCEN / "course/t23-p4-g655-700km.yaml")
    e652 = load_scenario(SCEN / "exams/exam-b-10g-g652b-1310.yaml")
    if p2.splices["policy"] != "discrete_reel_count":
        fail("P2 must pin discrete_reel_count")
    if p4.splices["policy"] != "course_reel_rate":
        fail("P4 must pin course_reel_rate")
    b2 = calculate_power_budget(p2, catalog)
    b4 = calculate_power_budget(p4, catalog)
    be = calculate_power_budget(e652, catalog)
    if b2.splice_policy != "discrete_reel_count" or not near(b2.splice_loss_db, 2.4):
        fail(
            f"P2 result must echo discrete policy + 2.4 dB, got {b2.splice_policy} / {b2.splice_loss_db}"
        )
    if b4.splice_policy != "course_reel_rate" or not near(b4.splice_loss_db, 35.0):
        fail(
            f"P4 result must echo course_reel_rate + 35.0 dB (0.05*700), got {b4.splice_policy} / {b4.splice_loss_db}"
        )
    # exam-b arms: null edge lengths (A0-5) -> course_reel_rate splice loss is
    # a semantic null with the missing input named, never invented as 0.0.
    if be.splice_policy != "course_reel_rate":
        fail(f"exam-b G.652B result must echo course_reel_rate, got {be.splice_policy}")
    if be.splice_loss_db is not None:
        fail(
            f"exam-b G.652B splice loss must be semantic null (A0-5 null lengths), got {be.splice_loss_db}"
        )
    if not any("length" in r for r in be.status_reasons):
        fail(f"exam-b G.652B must name the missing length input: {be.status_reasons}")
    ok(
        "splice policy echoed per scenario: P2 discrete 2.4 dB; P4 continuous 35.0 dB; exam-b null-length semantic null — no silent switching"
    )

    # ---- 6d. 135.9 dB flagged claim, never derived ----------------------------
    for rel in ("course/t23-p4-g655-700km.yaml", "exams/exam-v-g655-700km.yaml"):
        scen = load_scenario(SCEN / rel)
        plan = calculate_repeater_plan(scen, catalog)
        if plan.course_required_gain_db != 135.9:
            fail(
                f"{rel}: declared course claim must echo 135.9 exactly, got {plan.course_required_gain_db!r}"
            )
            continue
        if plan.engine_required_gain_db is not None:
            fail(
                f"{rel}: engine-required gain must be null (unanchored repeaters), got {plan.engine_required_gain_db}"
            )
        if plan.requirement_divergence_db is not None:
            fail(f"{rel}: divergence must be null when engine requirement is null")
        if not near(plan.proposed_gain_db_sum, 135.0):
            fail(f"{rel}: proposed sum must be 135.0, got {plan.proposed_gain_db_sum}")
        if not near(plan.shortfall_db, 0.9, 1e-8):
            fail(f"{rel}: shortfall vs claim must be 0.9, got {plan.shortfall_db}")
        if plan.status == "feasible" or "sufficient" in str(plan.status):
            fail(
                f"{rel}: proposed amplifier set must NEVER be marked sufficient, status={plan.status}"
            )
        if not any(
            ("unanchored" in r or "no route node" in r) for r in plan.status_reasons
        ):
            fail(
                f"{rel}: missing-input reason for unanchored repeaters absent: {plan.status_reasons}"
            )
        ok(
            f"{rel}: 135.9 echoed as declared claim; engine requirement null; 0.9 dB shortfall flagged; status {plan.status} (never sufficient)"
        )

    # ---- 6e. 60-vs-50 km discrepancy preserved --------------------------------
    text = (SCEN / "course/t23-p1b-50km.yaml").read_text()
    if "60 km" not in text or "50 km" not in text:
        fail(
            "t23-p1b-50km.yaml must mention BOTH the statement's 60 km and the worked 50 km"
        )
    else:
        ok("t23-p1b-50km.yaml preserves the 60/50 km discrepancy in assumptions")
    scen50 = load_scenario(SCEN / "course/t23-p1b-50km.yaml")
    if scen50.edges[0].length_km != 50.0:
        fail("worked-solution length must stay 50.0 in the landed file")
    scen60 = replace(
        scen50, edges=tuple(replace(e, length_km=60.0) for e in scen50.edges)
    )
    d50 = calculate_dispersion(scen50, catalog)
    d60 = calculate_dispersion(scen60, catalog)
    if not near(d50.max_bit_rate_gbps, 440.0 / 450.0, 1e-9):
        fail(f"50 km variant max bit rate wrong: {d50.max_bit_rate_gbps}")
    if not near(d60.max_bit_rate_gbps, 440.0 / 540.0, 1e-9):
        fail(f"60 km variant max bit rate wrong: {d60.max_bit_rate_gbps}")
    ok(
        f"60-vs-50 km: B_max(50km)={d50.max_bit_rate_gbps:.6f} Gbps, B_max(60km)={d60.max_bit_rate_gbps:.6f} Gbps — both visible, YAML never edited"
    )

    if failures:
        print(f"\nCHECK 6: {len(failures)} FAILURE(S)")
        return 1
    print("\nCHECK 6: PASS — all ambiguity-handling behaviors hold")
    return 0


if __name__ == "__main__":
    sys.exit(main())
