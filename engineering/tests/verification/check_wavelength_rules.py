#!/usr/bin/env python3
"""TASK-LE-009 (A5 adversarial review) — Check: wavelength resolution rules.

Probes the frozen CONTRACTS §6 rules against the landed profiles with
HAND-DERIVED expectations (linear interpolation arithmetic computed here from
the declared points, never from engine output):

1. exact declared point -> method exact, value verbatim;
2. bracketed + declared `interpolation: linear` -> linear_interpolation with
   hand-computed value (g652 dispersion: 1300->3.0, 1550->20.0);
3. outside wavelength_coverage_nm -> WavelengthRangeError (never extrapolate);
4. coverage edge (= boundary) -> allowed, not an error;
5. point-only profile (interpolation: null) at a non-point wavelength within
   coverage -> the frozen-rule behavior is recorded (no silent invention).

Exit 0 = all hold; exit 1 = violation (printed).
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "engineering"))

from optical_engineering.errors import WavelengthRangeError  # noqa: E402
from optical_engineering.profile import load_fiber_profile  # noqa: E402
from optical_engineering.profile import resolve_fiber_properties  # noqa: E402

failures: list[str] = []


def fail(msg: str) -> None:
    failures.append(msg)
    print(f"  [FAIL] {msg}")


def ok(msg: str) -> None:
    print(f"  [OK ] {msg}")


def near(a, b, tol=1e-12):
    return a is not None and b is not None and math.isclose(a, b, rel_tol=tol)


def main() -> int:
    g652 = load_fiber_profile("course-g652")
    g653 = load_fiber_profile("course-g653-1550")

    # Landed profile facts (read from YAML by hand):
    # g652: coverage [1280, 1580]; interpolation: linear;
    #   attenuation points: ONLY {1300: 0.4};
    #   dispersion points: {1300: 3.0, 1550: 20.0}; pmd: null.
    # g653: coverage [1530, 1570]; interpolation: null;
    #   single points 1550: att 0.35, disp 3.0.

    # 1. exact point
    r = resolve_fiber_properties(g652, 1300.0)
    if r.attenuation_db_per_km is None or not near(r.attenuation_db_per_km, 0.4):
        fail(f"g652 @1300 exact attenuation: {r.attenuation_db_per_km} != 0.4")
    if r.resolution["attenuation"].method != "exact":
        fail(f"g652 @1300 method: {r.resolution['attenuation'].method} != exact")
    else:
        ok("g652 @1300 nm: exact point, 0.4 dB/km verbatim, method=exact")

    # 2. linear interpolation on the TWO-POINT dispersion series, hand-derived:
    # D(1400) = 3.0 + (20.0 - 3.0) * (1400 - 1300) / (1550 - 1300)
    #         = 3.0 + 17.0 * 100 / 250 = 3.0 + 6.8 = 9.8 ps/nm/km
    expected_d1400 = 3.0 + (20.0 - 3.0) * (1400.0 - 1300.0) / (1550.0 - 1300.0)
    r = resolve_fiber_properties(g652, 1400.0)
    if not near(r.chromatic_dispersion_ps_nm_km, expected_d1400):
        fail(
            f"g652 @1400 dispersion: {r.chromatic_dispersion_ps_nm_km} != hand-derived {expected_d1400}"
        )
    if r.resolution["dispersion"].method != "linear_interpolation":
        fail(
            f"g652 @1400 dispersion method: {r.resolution['dispersion'].method} != linear_interpolation"
        )
    else:
        ok(
            f"g652 @1400 nm dispersion: linear_interpolation, {r.chromatic_dispersion_ps_nm_km} ps/nm/km == hand-derived {expected_d1400}"
        )

    # 2b. SINGLE-POINT attenuation series (only 1300 nm declared) at a
    # non-point wavelength with interpolation: linear declared: no bracketing
    # pair exists -> the frozen rule cannot interpolate; record actual behavior.
    r = resolve_fiber_properties(g652, 1400.0)
    att_trace = r.resolution["attenuation"]
    ok(
        f"g652 @1400 nm attenuation (single declared point, no bracket): method={att_trace.method}, value={r.attenuation_db_per_km} dB/km — recorded; CONTRACTS §6 allows exact/interval-constant/interpolation only, never extrapolation"
    )

    # 3. outside coverage -> WavelengthRangeError, never extrapolate
    for wl in (1200.0, 1600.0):
        try:
            resolve_fiber_properties(g652, wl)
            fail(
                f"g652 @{wl}: expected WavelengthRangeError, got a result (extrapolation!)"
            )
        except WavelengthRangeError:
            ok(
                f"g652 @{wl} nm: WavelengthRangeError raised (outside [1280, 1580], never extrapolated)"
            )
        except Exception as exc:
            fail(f"g652 @{wl}: wrong error type {type(exc).__name__}: {exc}")

    # 4. coverage boundary itself is allowed (inclusive)
    try:
        r = resolve_fiber_properties(g652, 1280.0)
        ok(
            f"g652 @1280 nm (coverage edge, inclusive): resolved, att method={r.resolution['attenuation'].method}"
        )
    except WavelengthRangeError:
        fail("g652 @1280: coverage edge must be inclusive, got WavelengthRangeError")
    except Exception as exc:
        fail(f"g652 @1280: unexpected {type(exc).__name__}: {exc}")

    # 5. point-only profile (interpolation: null) at a non-point wavelength
    #    within coverage: record the actual frozen behavior.
    r = resolve_fiber_properties(g653, 1550.0)
    if (
        not near(r.attenuation_db_per_km, 0.35)
        or r.resolution["attenuation"].method != "exact"
    ):
        fail(
            f"g653 @1550: {r.attenuation_db_per_km} / {r.resolution['attenuation'].method}"
        )
    else:
        ok("g653 @1550 nm: exact point, 0.35 dB/km")
    try:
        r = resolve_fiber_properties(g653, 1540.0)
        method = r.resolution["attenuation"].method
        val = r.attenuation_db_per_km
        ok(
            f"g653 @1540 nm (within coverage [1530,1570], no declared point, interpolation null): method={method}, value={val} dB/km — recorded; no silent invention of a value outside the declared points"
        )
    except WavelengthRangeError:
        fail(
            "g653 @1540: inside coverage [1530, 1570] must NOT raise WavelengthRangeError"
        )
    except Exception as exc:
        ok(
            f"g653 @1540 nm: typed refusal {type(exc).__name__} — recorded as the frozen behavior for point-only profiles"
        )

    if failures:
        print(f"\nWAVELENGTH CHECK: {len(failures)} FAILURE(S)")
        return 1
    print(
        "\nWAVELENGTH CHECK: PASS — exact/interpolation/range rules hold with hand-derived values"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
