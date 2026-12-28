#!/usr/bin/env python3
"""pilot-variance-review.py — E3 pilot variance review (PROTOCOL.md §6.1).

Inputs: sealed E3 pilot run dirs under evidence/runs (seeds 1001-1003 x 5
arms). Outputs a JSON review record + human summary. Red flags (December
lesson F-A7-4 — the review must be able to DETECT the original E3 error):

  R1  missing/unsealed pilot cell (a cell counts iff manifest run.status ==
      PASSED — manifest-authoritative, sealed_cells.py semantics)
  R2  identity-chain mismatch: raw/cell.json (seed, offered_load_erlangs,
      routing_policy, spectrum_policy) vs the run-dir name vs the manifest
      (run.random_seed, experiment_id) — the chain that, if broken, lets a
      run's results be attributed to the wrong cell
  R3  leak-check not clean (raw/leak-check.json clean != true or
      live_remaining != 0)
  R4  warmup exclusion missing (n_warmup_excluded == 0 in the measured rows)
  R5  manifest status != PASSED or failure_reason set

Usage:
  python3 evidence/phase10-r/tools/pilot-variance-review.py \
      [--runs-root evidence/runs] [--out evidence/phase10-r/e3-pilot-review.json]
"""

import argparse
import csv
import json
import re
import sys
from pathlib import Path

# (arm_key, expected level Erlangs, routing, spectrum) — CATALOG v2 arms
ARMS = [
    ("6 qot_aware_k first_fit", 6.0, "qot_aware_k", "first_fit"),
    ("9 qot_aware_k first_fit", 9.0, "qot_aware_k", "first_fit"),
    ("9 qot_aware_k least_loaded", 9.0, "qot_aware_k", "least_loaded"),
    ("9 shortest_path first_fit", 9.0, "shortest_path", "first_fit"),
    ("9 shortest_path least_loaded", 9.0, "shortest_path", "least_loaded"),
]
SEEDS = [1001, 1002, 1003]

# run-dir name pattern: p10-e003-s<seed>-a<level>-<routing>-<spectrum>-<stamp>
DIR_RE = re.compile(
    r"^p10-e003-s(?P<seed>\d+)-a(?P<level>\d+)-"
    r"(?P<routing>qot-aware-k|shortest-path)-(?P<spectrum>first-fit|least-loaded)-"
    r"(?P<stamp>\d{8}T\d{6}Z)$"
)


def norm_arm_dir(level: float, routing: str, spectrum: str):
    return (
        f"a{int(level)}",
        routing.replace("_", "-"),
        spectrum.replace("_", "-"),
    )


def find_run_dir(runs_root: Path, seed: int, level: float, routing: str, spectrum: str):
    a, r, s = norm_arm_dir(level, routing, spectrum)
    matches = sorted(
        d
        for d in runs_root.glob(f"p10-e003-s{seed}-{a}-{r}-{s}-*")
        if DIR_RE.match(d.name)
    )
    return matches  # may be >1 (duplicate sealed runs are fine; newest wins)


def read_manifest(run_dir: Path):
    try:
        import yaml

        return yaml.safe_load((run_dir / "manifest.yaml").read_text())
    except Exception:
        return None


def review_cell(runs_root: Path, seed: int, arm, red_flags: list):
    key, level, routing, spectrum = arm
    label = f"e003 {seed} {key}"
    dirs = find_run_dir(runs_root, seed, level, routing, spectrum)
    sealed = [d for d in dirs if (d / ".sealed").exists()]
    passed = []
    for d in sealed:
        m = read_manifest(d)
        if m and m.get("run", {}).get("status") == "PASSED":
            passed.append((d, m))
    if not passed:
        red_flags.append(
            f"R1/R5 {label}: no sealed PASSED run dir (dirs={len(dirs)}, sealed={len(sealed)})"
        )
        return None
    run_dir, manifest = passed[-1]  # newest sealed PASSED
    # R2: identity chain
    cell = json.loads((run_dir / "raw" / "cell.json").read_text())
    problems = []
    if cell.get("seed") != seed:
        problems.append(f"cell.seed={cell.get('seed')} != {seed}")
    if abs(float(cell.get("offered_load_erlangs", -1)) - level) > 1e-9:
        problems.append(f"cell.offered={cell.get('offered_load_erlangs')} != {level}")
    if cell.get("routing_policy") != routing:
        problems.append(f"cell.routing={cell.get('routing_policy')} != {routing}")
    if cell.get("spectrum_policy") != spectrum:
        problems.append(f"cell.spectrum={cell.get('spectrum_policy')} != {spectrum}")
    mr = manifest.get("run", {})
    if str(mr.get("random_seed")) not in (str(seed), "None"):
        problems.append(f"manifest.random_seed={mr.get('random_seed')} != {seed}")
    if mr.get("experiment_id") != "EXP-P10-003":
        problems.append(f"manifest.experiment_id={mr.get('experiment_id')}")
    # R2b: dir-name identity
    m = DIR_RE.match(run_dir.name)
    if not m or int(m.group("seed")) != seed:
        problems.append(f"dir-name identity broken: {run_dir.name}")
    # R3: leak check
    leak_p = run_dir / "raw" / "leak-check.json"
    if leak_p.exists():
        leak = json.loads(leak_p.read_text())
        if not leak.get("clean") or leak.get("live_remaining") != 0:
            problems.append(f"R3 leak-check: {leak}")
    else:
        problems.append("R3 leak-check.json missing")
    # R4: warmup exclusion
    breakdown_p = run_dir / "derived" / "blocking-breakdown.csv"
    rows = []
    if breakdown_p.exists():
        with open(breakdown_p) as fh:
            rows = [r for r in csv.DictReader(fh) if r["run_dir"] == run_dir.name]
    if not rows:
        problems.append("blocking-breakdown.csv: no row for this run_dir")
    elif int(rows[0].get("n_warmup_excluded", 0)) == 0:
        problems.append("R4 n_warmup_excluded == 0")
    if problems:
        red_flags.extend(f"R2 {label}: {p}" for p in problems)
    return {
        "label": label,
        "run_dir": run_dir.name,
        "cell": cell,
        "breakdown": rows[0] if rows else None,
        "manifest_status": mr.get("status"),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs-root", default="evidence/runs")
    ap.add_argument("--out", default="evidence/phase10-r/e3-pilot-review.json")
    args = ap.parse_args()
    runs_root = Path(args.runs_root)

    red_flags: list = []
    cells = []
    for seed in SEEDS:
        for arm in ARMS:
            c = review_cell(runs_root, seed, arm, red_flags)
            if c:
                cells.append(c)

    # per-arm aggregation across the 3 seeds
    arms_summary = {}
    for key, level, routing, spectrum in ARMS:
        acells = [
            c
            for c in cells
            if c["label"].startswith(f"e003")
            and c["cell"]["seed"] in SEEDS
            and (
                abs(float(c["cell"]["offered_load_erlangs"]) - level) < 1e-9
                and c["cell"]["routing_policy"] == routing
                and c["cell"]["spectrum_policy"] == spectrum
            )
        ]
        if not acells:
            continue
        bp = [
            float(c["breakdown"]["blocking_probability"])
            for c in acells
            if c["breakdown"]
        ]
        arms_summary[key] = {
            "n_seeds": len(acells),
            "blocking_probability": {
                "mean": sum(bp) / len(bp) if bp else None,
                "min": min(bp) if bp else None,
                "max": max(bp) if bp else None,
                "per_seed": {
                    str(c["cell"]["seed"]): c["breakdown"]["blocking_probability"]
                    for c in acells
                    if c["breakdown"]
                },
            },
            "categories_total": {
                cat: sum(int(c["breakdown"][col]) for c in acells if c["breakdown"])
                for cat, col in (
                    ("qot", "qot"),
                    ("spectrum", "spectrum"),
                    ("no_route", "no_route"),
                    ("provisioning_failure", "provisioning_failure"),
                    ("invalid", "invalid"),
                    ("unknown", "unknown"),
                    ("total", "total_blocking"),
                )
            },
            "measured": sum(
                int(c["breakdown"]["n_measured"]) for c in acells if c["breakdown"]
            ),
        }

    review = {
        "protocol_ref": "PROTOCOL.md §6.1 (pilot variance review before full grid)",
        "red_flag_lesson": "F-A7-4 (December TASK-A6-006/A7): review must detect identity/attribution errors",
        "seeds": SEEDS,
        "arms": [a[0] for a in ARMS],
        "cells_found": len(cells),
        "cells_expected": len(SEEDS) * len(ARMS),
        "red_flags": red_flags,
        "verdict": "RED-FLAG HALT"
        if red_flags
        else ("COMPLETE" if len(cells) == len(SEEDS) * len(ARMS) else "INCOMPLETE"),
        "per_arm": arms_summary,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(review, indent=1) + "\n")
    print(json.dumps(review, indent=1))
    print(f"\nwrote {out}", file=sys.stderr)
    return 0 if review["verdict"] == "COMPLETE" else 1


if __name__ == "__main__":
    sys.exit(main())
