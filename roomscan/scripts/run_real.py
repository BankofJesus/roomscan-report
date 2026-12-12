#!/usr/bin/env python3
"""Evaluate one real capture (point cloud + measured ground truth).

    python3 scripts/run_real.py --points work/room01.npy --gt gt.json --id room01

`gt.json`: {"polygon": [[x,z], ...], "ceiling_height_m": 2.4}
Points are expected in the same coordinate frame as the GT polygon (scale-anchored).
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from roomscan.eval import evaluate, grade
from roomscan.pipeline import build_floorplan
from roomscan.schema import PointCloud


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--points", required=True)
    ap.add_argument("--gt", required=True)
    ap.add_argument("--id", default="real")
    ap.add_argument("--out", default="data/eval/results/real")
    a = ap.parse_args()

    xyz = np.load(a.points)
    gt = json.load(open(a.gt))
    fp = build_floorplan(PointCloud(xyz=xyz, source=a.points), a.id,
                         ceiling_height_m=gt.get("ceiling_height_m", 2.5),
                         method="photo_photogrammetry")
    m = evaluate(fp.polygon, [tuple(p) for p in gt["polygon"]])
    verdict, fails = grade(m)
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, f"{a.id}.json"), "w") as f:
        json.dump({"room_id": a.id, "verdict": verdict, "fails": fails,
                   "metrics": m, "pred": fp.to_dict(), "gt": gt}, f, ensure_ascii=False, indent=1)
    print(json.dumps(m, ensure_ascii=False))
    print(verdict, fails)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
