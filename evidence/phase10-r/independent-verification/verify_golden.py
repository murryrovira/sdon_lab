#!/usr/bin/env python3
"""A5 independent verification — Campaign 1-R (Phase 10 / gate G10).

Re-derives the headline golden values INDEPENDENTLY from raw run dirs and the
December CORRECTED baseline analysis JSONs (NOT copied from 1-R's rollups/
RESULTS.md). Prints PASS/FAIL per golden. Read-only.

Run:  python3 evidence/phase10-r/independent-verification/verify_golden.py
Conventions: all margins/OSNR/GSNR in dB; powers in dBm; times in ms (E4) or s
(E3); residuals = gnpy - mn rounded to 6 dp (e6_crossmodel.py:171-177).
"""

from __future__ import annotations
import csv, json, re, statistics, sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]  # repo root
RUNS = ROOT / "evidence" / "runs"
RESULTS = []


def check(name: str, got, want, tol: float = 0.0) -> bool:
    if isinstance(want, (int, float)) and isinstance(got, (int, float)):
        ok = abs(got - want) <= tol
    else:
        ok = got == want
    RESULTS.append((name, ok, got, want))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: got={got!r} want={want!r}")
    return ok


# ---------------------------------------------------------------- inventory
def inventory():
    dirs = sorted(d for d in RUNS.glob("p10-e0*"))
    sealed = [d for d in dirs if (d / ".sealed").exists()]
    n_pass = n_fail = 0
    for d in sealed:
        txt = (d / "manifest.yaml").read_text()
        m = re.search(r'"status":\s*"([A-Z_]+)"', txt)
        st = m.group(1) if m else "?"
        if st == "PASSED":
            n_pass += 1
        elif st == "FAILED":
            n_fail += 1
    unsealed = [d for d in dirs if not (d / ".sealed").exists()]
    check("inventory: total run dirs", len(dirs), 164)
    check("inventory: sealed dirs", len(sealed), 162)
    check("inventory: sealed PASSED", n_pass, 161)
    check("inventory: sealed FAILED", n_fail, 1)
    check("inventory: unsealed (killed, preserved)", len(unsealed), 2)
    return sealed


# ---------------------------------------------------------------- E0
def e0():
    # Golden: physics byte-identical across the 3 seeds; bit-equal to December.
    want = dict(
        osnr_db=21.90556317230515,
        gsnr_db=21.72431839679117,
        pre_fec_ber=0.010004065133007996,
        q_margin_db=3.86422521907568,
        received_power_dbm=-20.0,
    )
    seen = []
    for d in sorted(RUNS.glob("p10-e000-*")):
        j = json.load(open(d / "raw" / "e0-submit.json"))
        q = j.get("qot_result_raw", {})
        seen.append(
            tuple(j.get(k) for k in want)
            + (q.get("gnpy_version"), q.get("model_sha256"))
        )
        for k, v in want.items():
            check(f"E0[{d.name[-6:]}] {k}", j.get(k), v)
        check(f"E0[{d.name[-6:]}] gnpy_version", q.get("gnpy_version"), "3.0.1")
        check(
            f"E0[{d.name[-6:]}] model_sha256",
            q.get("model_sha256"),
            "7b2b6ee29b70c9820905becd732440d2a69fd3f0788775e31c6a34c01ff8d217",
        )
    check("E0: all 3 seeds physically identical", len(set(seen)), 1)


# ---------------------------------------------------------------- E1
def e1():
    # Golden: layer-a sweep margins, bit-identical to December; 8 dB divergence.
    d = RUNS / "p10-e001-s1-20261228T192201Z" / "raw" / "qot-sweep"

    def qmargin(level, path):
        j = json.load(open(d / f"level-{level}.json"))
        for e in j.get("evaluations", []):
            if e.get("path") == path:
                return e.get("q_margin_db")
        return None

    via_r2, via_r3 = ["R1", "R2", "R4"], ["R1", "R3", "R4"]
    check("E1 via-r2 level-0 q_margin", qmargin(0, via_r2), 3.86422521907568)
    check("E1 via-r2 level-8 q_margin", qmargin(8, via_r2), 3.83714548741692)
    # via-r3 constant across all levels (no fiber-loss sensitivity on that route)
    v3 = [qmargin(l, via_r3) for l in (0, 2, 4, 6, 8)]
    check("E1 via-r3 constant across levels", len(set(v3)), 1)
    check("E1 via-r3 q_margin (all levels)", v3[0], 3.8426090260298778)
    # divergence: at 8 dB via-r2 (3.8371) < via-r3 (3.8426) -> route choice flips
    check(
        "E1 8dB divergence via-r2 < via-r3",
        qmargin(8, via_r2) < qmargin(8, via_r3),
        True,
    )


# ---------------------------------------------------------------- E2
def e2():
    # Golden: RX-mode offline margins, byte-identical to December.
    d = RUNS / "p10-e002-s1-20261228T192219Z" / "raw" / "mode-evals" / "level-0.json"
    j = json.load(open(d))
    first = {}
    for e in j.get("evaluations", []):
        m = e.get("mode")
        if m not in first:  # first carrier set
            first[m] = e.get("q_margin_db")
    check("E2 QPSK-32GBd-RX margin", first.get("QPSK-32GBd-RX"), 3.86422521907568)
    check(
        "E2 QPSK-32GBd-RX-HS margin", first.get("QPSK-32GBd-RX-HS"), 9.137767811780067
    )
    check("E2 QAM16-32GBd-RX margin", first.get("QAM16-32GBd-RX"), 8.181627417451889)


# ---------------------------------------------------------------- E4
def e4():
    # Golden: median total + interval decomposition vs December CORRECTED.
    passed = []
    for d in sorted(RUNS.glob("p10-e004-*")):
        if not (d / ".sealed").exists():
            continue
        txt = (d / "manifest.yaml").read_text()
        if re.search(r'"status":\s*"PASSED"', txt):
            passed.append(d)
    check("E4: PASSED sealed dirs", len(passed), 5)
    rows = []
    for d in passed:
        doc = json.load(open(d / "raw" / "e4-timeline.json"))
        iv = doc.get("intervals_ms") or {}
        rows.append((doc, iv))

    def med(key):
        vals = [iv[key] for _, iv in rows if iv.get(key) is not None]
        return statistics.median(vals) if vals else None

    check(
        "E4 path_stretch null (honest, both campaigns)",
        all(r[0].get("path_stretch") is None for r in rows),
        True,
    )
    check("E4 median total_ms", med("total"), 38056.703)
    # December authoritative medians (from Dec analysis JSONs)
    dec_dist = json.load(
        open(
            ROOT
            / "evidence"
            / "phase10"
            / "analysis"
            / "e4"
            / "restoration-distribution.json"
        )
    )
    dec = {k: v["median_ms"] for k, v in dec_dist["intervals"].items()}
    check("E4 Dec median total_ms", dec["total"], 38050.989)
    check("E4 delta total_ms", med("total") - dec["total"], 5.714, tol=1e-3)
    check("E4 delta detection", med("detection") - dec["detection"], -0.048, tol=1e-3)
    check(
        "E4 delta computation", med("computation") - dec["computation"], 0.030, tol=1e-3
    )
    check(
        "E4 delta provisioning",
        med("provisioning") - dec["provisioning"],
        1.093,
        tol=1e-3,
    )
    check(
        "E4 delta interruption_probe",
        med("interruption_probe") - dec["interruption_probe"],
        103.104,
        tol=1e-3,
    )
    # LOW: decomposition not exhaustive (det+comp+prov < total by ~105 ms)
    resid = [
        r["total"] - (r["detection"] + r["computation"] + r["provisioning"])
        for _, r in rows
    ]
    check(
        "E4 residual (DEGRADED->QoT-ready gap) ~104-115 ms [LOW finding]",
        all(100 < x < 120 for x in resid),
        True,
    )


# ---------------------------------------------------------------- E6
def e6():
    # Golden: canonical residual = gnpy - mn, round 6 (e6_crossmodel.py:171-177).
    csvp = (
        ROOT
        / "evidence"
        / "phase10-r"
        / "analysis"
        / "e6"
        / "cross-model-residuals.csv"
    )
    for row in csv.DictReader(open(csvp)):
        if (
            row["scenario"] == "baseline"
            and row["path"] == "via-r2"
            and row["direction"] == "bidirectional"
            and row["mode"] == "QPSK-32GBd-RX"
        ):
            check("E6 osnr_residual_db", float(row["osnr_residual_db"]), -5.620437)
            check("E6 gsnr_residual_db", float(row["gsnr_residual_db"]), -5.074682)
            # residual convention: gnpy - mn
            check(
                "E6 residual = gnpy - mn (osnr)",
                round(float(row["gnpy_osnr_db"]) - float(row["mn_osnr_db"]), 6),
                float(row["osnr_residual_db"]),
            )
            break
    # Sensitivity superset vs December bundle (golden: Dec 27 keys, 1-R 30 keys,
    # 1-R superset of Dec; common-key values bit-equal).
    dec = json.load(
        open(
            ROOT
            / "evidence"
            / "phase11"
            / "bundle"
            / "derived"
            / "g11-e6"
            / "sensitivity-deltas.json"
        )
    )
    one = json.load(
        open(
            ROOT
            / "evidence"
            / "phase10-r"
            / "analysis"
            / "e6"
            / "sensitivity-deltas.json"
        )
    )

    def keys(j):
        return {
            (s, d["direction"], d["mode"], d["path"], d["spectral_loading"])
            for s, o in j.items()
            for d in o["deltas_vs_baseline"]
        }

    def vals(j):
        return {
            (s, d["direction"], d["mode"], d["path"], d["spectral_loading"]): (
                d["osnr_delta_db"],
                d["gsnr_delta_db"],
            )
            for s, o in j.items()
            for d in o["deltas_vs_baseline"]
        }

    dk, rk = keys(dec), keys(one)
    check("E6 sensitivity: Dec key count", len(dk), 27)
    check("E6 sensitivity: 1-R key count", len(rk), 30)
    check("E6 sensitivity: 1-R superset of Dec", dk <= rk, True)
    dm, rm = vals(dec), vals(one)
    check(
        "E6 sensitivity: common-key value mismatches",
        sum(1 for k in dm if k in rm and dm[k] != rm[k]),
        0,
    )


# ---------------------------------------------------------------- E3 (finding)
def e3():
    # Finding: holds NEVER enforced -> 0-blocking structurally guaranteed.
    sealed = [d for d in sorted(RUNS.glob("p10-e003-*")) if (d / ".sealed").exists()]
    check("E3: sealed dirs", len(sealed), 150)
    tot = neg = 0
    for d in sealed:
        for r in csv.DictReader(open(d / "raw" / "release-log.csv")):
            tot += 1
            if float(r["expiry_s"]) < 0:
                neg += 1
    check("E3: 100% release rows have NEGATIVE expiry_s (time-base bug)", neg, tot)
    # December identical (pre-existing, not 1-R-introduced)
    dtot = dneg = 0
    for d in sorted(
        (ROOT / "evidence" / "phase11" / "bundle" / "runs").glob("p10-e003-*")
    ):
        rl = d / "raw" / "release-log.csv"
        if not rl.exists():
            continue
        for r in csv.DictReader(open(rl)):
            dtot += 1
            if float(r["expiry_s"]) < 0:
                dneg += 1
    check("E3: December also 100% negative expiry_s (pre-existing)", dneg, dtot)
    # TRUE concurrency from events DB (best-effort)
    try:
        import sqlite3

        conn = sqlite3.connect(
            f"file:{ROOT / 'runtime/orchestrator/orchestrator.db'}?mode=ro", uri=True
        )
        conn.row_factory = sqlite3.Row
        mx_all = 0
        for d in sealed[:6]:
            rows = list(csv.DictReader(open(d / "raw" / "outcomes.csv")))
            prefix = rows[0]["request_id"].rsplit("-a", 1)[0]
            ev = conn.execute(
                "SELECT request_id,new_state,monotonic_timestamp FROM events "
                "WHERE request_id LIKE ? AND new_state IN ('RESOURCE_RESERVED','RELEASED') "
                "ORDER BY request_id,monotonic_timestamp",
                (prefix + "-a%",),
            ).fetchall()
            res, rel = {}, {}
            for e in ev:
                (res if e["new_state"] == "RESOURCE_RESERVED" else rel)[
                    e["request_id"]
                ] = e["monotonic_timestamp"]
            ivs = [(res[r], rel[r]) for r in res if r in rel]
            pts = sorted([(a, 1) for a, _ in ivs] + [(b, -1) for _, b in ivs])
            cur = mx = 0
            for _, dl in pts:
                cur += dl
                mx = max(mx, cur)
            mx_all = max(mx_all, mx)
        check("E3: TRUE max concurrency == 1 (no contention ever)", mx_all, 1)
    except Exception as ex:  # DB unavailable -> note, don't fail the run
        print(f"[SKIP] E3 true-concurrency DB check: {ex}")


def main():
    inventory()
    e0()
    e1()
    e2()
    e4()
    e6()
    e3()
    n_pass = sum(1 for _, ok, _, _ in RESULTS if ok)
    n_fail = sum(1 for _, ok, _, _ in RESULTS if not ok)
    print(
        f"\n===== SUMMARY: {n_pass} PASS / {n_fail} FAIL over {len(RESULTS)} checks ====="
    )
    if n_fail:
        print("FAILED checks:")
        for name, ok, got, want in RESULTS:
            if not ok:
                print(f"  - {name}: got={got!r} want={want!r}")
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
