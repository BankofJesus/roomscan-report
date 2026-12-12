"""Capture -> floorplan orchestration.

Stage boundaries are explicit and timed so a reviewer can see *where* quality
is lost. Adapters (COLMAP / DA3) plug in at `points_from_capture`; the default
path takes an already back-projected point cloud.
"""
from __future__ import annotations

import time

import numpy as np

from .occupancy import occupancy_polygon
from .planes import find_vertical_planes
from .schema import Floorplan, PointCloud, polygon_area
from .walls import planes_to_walls, walls_to_polygon

MAX_WALLS = 8


def _timed(stages: dict, name: str, fn, *a, **kw):
    t = time.perf_counter()
    out = fn(*a, **kw)
    stages[name] = round((time.perf_counter() - t) * 1000, 1)
    return out


def points_from_capture(pc: PointCloud) -> np.ndarray:
    xyz = np.asarray(pc.xyz, dtype=np.float64).reshape(-1, 3)
    return xyz[np.isfinite(xyz).all(axis=1)]


def build_floorplan(pc: PointCloud, room_id: str, *, ceiling_height_m: float = 2.5,
                    method: str = "photo_photogrammetry",
                    confidence_cap: float = 0.6) -> Floorplan:
    stages: dict[str, float] = {}

    xyz = _timed(stages, "ingest", points_from_capture, pc)
    if len(xyz) < 50:
        return Floorplan(room_id=room_id, polygon=[], walls=[],
                         ceiling_height_m=ceiling_height_m, method=method,
                         confidence=0.0, stages_ms=stages)
    planes = _timed(stages, "planes", find_vertical_planes, xyz)
    xy = xyz[:, [0, 2]]
    lo, hi = np.percentile(xy, 2, axis=0), np.percentile(xy, 98, axis=0)
    extent = (float(lo[0]), float(hi[0]), float(lo[1]), float(hi[1]))

    walls = _timed(stages, "walls", planes_to_walls, planes, max_walls=MAX_WALLS)
    poly = _timed(stages, "polygon", walls_to_polygon, walls, max_dirs=4, extent=extent)
    if len(poly) < 4:
        occ = _timed(stages, "occupancy", occupancy_polygon, xyz)
        if len(occ) >= 4:
            poly = occ

    area = polygon_area(poly)
    support = sum(w.support for w in walls) or 1
    # Confidence: plane support share, clipped, then capped by the path contract.
    conf = min(confidence_cap, 0.25 + 0.35 * min(1.0, support / max(len(xyz), 1) * 8))
    if len(poly) < 3:
        conf = min(conf, 0.15)

    return Floorplan(room_id=room_id, polygon=poly, walls=walls,
                     ceiling_height_m=ceiling_height_m, method=method,
                     confidence=round(conf, 2), stages_ms=stages)
