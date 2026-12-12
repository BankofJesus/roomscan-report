"""Vertical-plane extraction with a plain RANSAC (no scipy/open3d).

Input is a point cloud from a capture. Output is a list of vertical planes
`(nx, nz, d)` in the floor plane, where `nx*x + nz*z = d`. Floor and ceiling
points are excluded by a height band; everything else is fair game for RANSAC.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

WALL_BAND_LOW = 0.30   # metres above floor
WALL_BAND_HIGH = 0.25  # metres below ceiling


@dataclass
class Plane:
    nx: float
    nz: float
    d: float
    support: int
    inliers: np.ndarray
    angle: float  # outward normal angle atan2(nz, nx) in [0, 2pi)


def _normal(p: np.ndarray) -> np.ndarray:
    n = np.cross(p[1] - p[0], p[2] - p[0])
    norm = np.linalg.norm(n)
    return n / norm if norm > 1e-9 else np.array([0.0, 0.0, 0.0])


def _refit(pts: np.ndarray) -> tuple[float, float, float]:
    """Least-squares plane normal pinned to the vertical direction (ny=0)."""
    xy = pts[:, [0, 2]]
    centre = xy.mean(axis=0)
    u, s, vt = np.linalg.svd(xy - centre, full_matrices=False)
    normal = vt[-1]
    norm = np.linalg.norm(normal)
    if not np.isfinite(norm) or norm < 1e-9:
        return float("nan"), float("nan"), float("nan")
    normal = normal / norm
    # Orient outward from the capture origin so opposite walls stay distinct.
    if float(normal @ centre) < 0:
        normal = -normal
    d = float(normal @ centre)
    return float(normal[0]), float(normal[1]), d


def find_vertical_planes(xyz: np.ndarray, *, max_planes: int = 8,
                         iterations: int = 500, thresh: float = 0.03,
                         min_support_frac: float = 0.02,
                         seed: int = 0) -> list[Plane]:
    if len(xyz) < 50:
        return []
    y = xyz[:, 1]
    lo, hi = np.percentile(y, 2), np.percentile(y, 98)
    band = xyz[(y > lo + WALL_BAND_LOW) & (y < hi - WALL_BAND_HIGH)]
    # fall back to everything if the room is very short
    pts = band if len(band) > 200 else xyz
    if len(pts) < 50:
        return []

    min_support = max(30, int(len(pts) * min_support_frac))
    rng = np.random.default_rng(seed)
    planes: list[Plane] = []
    remaining = pts

    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
      for _ in range(max_planes):
        if len(remaining) < min_support:
            break
        best_mask, best_count = None, 0
        for _ in range(iterations):
            idx = rng.choice(len(remaining), 3, replace=False)
            n = _normal(remaining[idx])
            if not np.isfinite(n).all():
                continue
            if abs(n[1]) > 0.18 or np.linalg.norm(n[[0, 2]]) < 0.9:
                continue
            d = float(n @ remaining[idx[0]])
            dist = np.abs(remaining @ n - d)
            mask = dist < thresh
            count = int(mask.sum())
            if count > best_count:
                best_mask, best_count = mask, count
        if best_count < min_support or best_mask is None:
            break

        nx, nz, d = _refit(remaining[best_mask])
        if not np.isfinite([nx, nz, d]).all():
            remaining = remaining[~best_mask]
            continue
        n = np.array([nx, 0.0, nz])
        mask = np.abs(remaining @ n - d) < thresh
        if int(mask.sum()) < min_support:
            break

        dup = any(
            (nx * p.nx + nz * p.nz) > 0.985 and abs(d - p.d) < 0.15
            for p in planes
        )
        if not dup:
            angle = math.atan2(nz, nx) % (2 * math.pi)
            planes.append(Plane(nx, nz, d, int(mask.sum()),
                                remaining[mask].copy(), angle))

        remaining = remaining[~mask]

    planes.sort(key=lambda p: -p.support)
    return planes
