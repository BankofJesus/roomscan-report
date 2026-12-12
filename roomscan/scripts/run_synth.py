#!/usr/bin/env python3
"""Run the synthetic benchmark end to end and write machine-readable results.

    python3 scripts/run_synth.py            # 10 cases
    python3 scripts/run_synth.py --n 30     # more (noisier extremes too)
    python3 scripts/run_synth.py --strict   # exit 1 if any case FAILs

Everything is written under data/eval/results/ so the viewer and the report can
cite exact case files. Numbers are the deliverable; PASS/FAIL is the gate.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from roomscan.eval import evaluate, grade
from roomscan.pipeline import build_floorplan
from roomscan.schema import polygon_area
from roomscan.synth import make_case

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--shape", default="rect", choices=["rect", "l"])
    ap.add_argument("--hard", action="store_true", help="clutter + 8cm noise + 5% outliers")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    tag = args.shape + ("-hard" if args.hard else "")
    args.out = args.out or os.path.join(ROOT, "data/eval/results", tag)
    os.makedirs(os.path.join(args.out, "cases"), exist_ok=True)
    rows = []
    print(f"{'case':10} {'area_gt':>8} {'pred':>7} {'err%':>6} {'IoU':>6} "
          f"{'wall_cm':>7} {'corner_cm':>9}  verdict")
    for seed in range(1, args.n + 1):
        if args.hard:
            case = make_case(seed, noise_m=0.08, outlier_frac=0.05, drop_frac=0.25,
                             clutter=True, shape=args.shape)
        else:
            noise = 0.01 + 0.01 * (seed % 5)     # 1–5 cm capture noise
            outl = 0.01 * (seed % 3)             # 0–2 % outliers
            case = make_case(seed, noise_m=noise, outlier_frac=outl, shape=args.shape)
        fp = build_floorplan(case.points, case.gt.room_id,
                             ceiling_height_m=case.gt.ceiling_height_m,
                             method="synth")
        m = evaluate(fp.polygon, case.gt.polygon)
        verdict, fails = grade(m)
        row = {"room_id": case.gt.room_id, "verdict": verdict, "fails": fails,
               "metrics": m, "stages_ms": fp.stages_ms,
               "pred": fp.to_dict(), "gt": {
                   "polygon": case.gt.polygon,
                   "area_m2": round(polygon_area(case.gt.polygon), 3)}}
        with open(os.path.join(args.out, "cases", f"{seed:03d}.json"), "w") as f:
            json.dump(row, f, ensure_ascii=False, indent=1)
        rows.append(row)
        print(f"{case.gt.room_id:10} {m['area_gt_m2']:8.2f} {m['area_pred_m2']:7.2f} "
              f"{m['area_err_pct']:6.1f} {m['iou']:6.3f} {m['wall_mean_cm']:7.1f} "
              f"{m['corner_mean_cm']:9.1f}  {verdict}")

    def agg(key):
        return round(statistics.median(r["metrics"][key] for r in rows), 2)

    counts = {k: sum(1 for r in rows if r["verdict"] == k) for k in ("PASS", "PROVISIONAL", "FAIL")}
    summary = {
        "schema": "roomscan.eval.v1",
        "cases": len(rows),
        "counts": counts,
        "median": {"area_err_pct": agg("area_err_pct"), "iou": agg("iou"),
                   "wall_mean_cm": agg("wall_mean_cm"), "corner_mean_cm": agg("corner_mean_cm")},
        "worst": max(rows, key=lambda r: r["metrics"]["wall_mean_cm"])["room_id"],
        "stage_ms_median": {
            s: round(statistics.median(r["stages_ms"].get(s, 0) for r in rows), 1)
            for s in ("ingest", "planes", "walls", "polygon")
        },
    }
    with open(os.path.join(args.out, "index.json"), "w") as f:
        json.dump({"cases": [{"room_id": r["room_id"], "verdict": r["verdict"],
                              "file": f"{i + 1:03d}.json"} for i, r in enumerate(rows)]}, f, indent=1)
    with open(os.path.join(args.out, "summary.json"), "w") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)

    print("\nPASS {PASS} / PROVISIONAL {PROVISIONAL} / FAIL {FAIL}".format(**counts))
    print("median:", json.dumps(summary["median"], ensure_ascii=False))
    print("written:", os.path.join(args.out, "summary.json"))
    return 1 if args.strict and counts["FAIL"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
