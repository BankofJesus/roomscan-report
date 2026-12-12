"""Measurement harness. Numbers first: no "looks right".

Metrics are symmetric and unit-explicit (centimetres / percent) because the
only useful question in this slice is "how far off, where, and does it pass".
"""
from __future__ import annotations

import math

import numpy as np

from .schema import Vec2, polygon_area

CELL = 0.02  # 2 cm raster


def _seg_dist(p: Vec2, a: Vec2, b: Vec2) -> float:
    ax, ay = a
    bx, by = b
    px, py = p
    dx, dy = bx - ax, by - ay
    denom = dx * dx + dy * dy
    t = 0.0 if denom == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / denom))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _boundary_dist(p: Vec2, poly: list[Vec2]) -> float:
    return min(_seg_dist(p, poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly)))


def _sample(poly: list[Vec2], per_edge: int = 40) -> list[Vec2]:
    out: list[Vec2] = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        for t in np.linspace(0, 1, per_edge, endpoint=False):
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def _raster(poly: list[Vec2], xs: np.ndarray, zs: np.ndarray) -> np.ndarray:
    """Even-odd point-in-polygon over a grid."""
    inside = np.zeros((len(zs), len(xs)), dtype=bool)
    xg, zg = np.meshgrid(xs, zs)
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, zi = poly[i]
        xj, zj = poly[j]
        cond = (zi > zg) != (zj > zg)
        with np.errstate(divide="ignore", invalid="ignore"):
            xint = (xj - xi) * (zg - zi) / (zj - zi + 1e-12) + xi
        inside ^= cond & (xg < xint)
        j = i
    return inside


def iou(pred: list[Vec2], gt: list[Vec2]) -> float:
    if len(pred) < 3 or len(gt) < 3:
        return 0.0
    allp = pred + gt
    xs0 = min(p[0] for p in allp) - 1
    xs1 = max(p[0] for p in allp) + 1
    zs0 = min(p[1] for p in allp) - 1
    zs1 = max(p[1] for p in allp) + 1
    xs = np.arange(xs0, xs1, CELL)
    zs = np.arange(zs0, zs1, CELL)
    a = _raster(pred, xs, zs)
    b = _raster(gt, xs, zs)
    union = np.logical_or(a, b).sum()
    return float(np.logical_and(a, b).sum() / union) if union else 0.0


def evaluate(pred_poly: list[Vec2], gt_poly: list[Vec2]) -> dict:
    pa, ga = polygon_area(pred_poly), polygon_area(gt_poly)
    if len(pred_poly) < 3 or len(gt_poly) < 3 or ga <= 0:
        return {
            "area_pred_m2": round(pa, 3), "area_gt_m2": round(ga, 3),
            "area_err_pct": 100.0, "iou": 0.0,
            "wall_mean_cm": 999.0, "wall_p95_cm": 999.0,
            "corner_mean_cm": 999.0, "scale_err_pct": 100.0,
        }
    gp = _sample(gt_poly)
    pp = _sample(pred_poly)
    d_gp = [_boundary_dist(p, pred_poly) for p in gp]
    d_pp = [_boundary_dist(p, gt_poly) for p in pp]
    both = d_gp + d_pp
    corner = [min(math.hypot(gx - px, gy - py) for px, py in pred_poly) for gx, gy in gt_poly]
    return {
        "area_pred_m2": round(pa, 3),
        "area_gt_m2": round(ga, 3),
        "area_err_pct": round(abs(pa - ga) / ga * 100, 2),
        "iou": round(iou(pred_poly, gt_poly), 4),
        "wall_mean_cm": round(100 * float(np.mean(both)), 1),
        "wall_p95_cm": round(100 * float(np.percentile(both, 95)), 1),
        "corner_mean_cm": round(100 * float(np.mean(corner)), 1),
        "scale_err_pct": round(abs(math.sqrt(pa / ga) - 1) * 100, 2),
    }


THRESHOLDS = {"area_err_pct": 8.0, "wall_mean_cm": 15.0, "corner_mean_cm": 25.0, "iou": 0.80}


def grade(m: dict) -> tuple[str, list[str]]:
    fails = [
        f"{k}>{THRESHOLDS[k]}" for k in THRESHOLDS
        if (m[k] < THRESHOLDS[k] if k == "iou" else m[k] > THRESHOLDS[k])
    ]
    if not fails:
        return "PASS", []
    if m["iou"] >= 0.5 and m["area_err_pct"] <= 25:
        return "PROVISIONAL", fails
    return "FAIL", fails
