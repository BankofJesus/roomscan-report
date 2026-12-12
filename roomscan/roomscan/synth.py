"""Synthetic equirectangular depth renderer for benchmark cases.

Why equirect: it needs no intrinsics and matches the 360-panorama path in the
research. A pinhole renderer can be added for ARKit frames later; the rest of
the pipeline consumes point clouds, so it does not care.

Geometry: rectangular room centred on the origin, floor y=0, ceiling y=h,
camera at (0, 1.5, 0). Depth is exact ray/axis-plane intersection, then noise
and outliers are applied to the *points* (not the depth), like a real capture.
"""
from __future__ import annotations

import math

import numpy as np

from .schema import Case, GroundTruth, PointCloud, Vec2


def room_polygon(shape: str, width_m: float, depth_m: float) -> list[Vec2]:
    if shape == "rect":
        w, d = width_m / 2, depth_m / 2
        return [(-w, -d), (w, -d), (w, d), (-w, d)]
    if shape == "l":
        w, d, cut = width_m, depth_m, 0.45
        pts = [(0, 0), (w, 0), (w, d * cut), (w * cut, d * cut), (w * cut, d), (0, d)]
        cx = sum(p[0] for p in pts) / len(pts)
        cz = sum(p[1] for p in pts) / len(pts)
        return [(x - cx, z - cz) for x, z in pts]
    raise ValueError(shape)


def _inside(pt: Vec2, poly: list[Vec2]) -> bool:
    x, z = pt
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, zi = poly[i]
        xj, zj = poly[j]
        if (zi > z) != (zj > z):
            xint = (xj - xi) * (z - zi) / (zj - zi) + xi
            if x < xint:
                inside = not inside
        j = i
    return inside


def interior_point(poly: list[Vec2], step: float = 0.1) -> Vec2:
    """Pole-of-inaccessibility approximation: the inside point farthest from walls."""
    xs = [p[0] for p in poly]
    zs = [p[1] for p in poly]
    best, best_d = (0.0, 0.0), -1.0
    z = min(zs) + step
    while z < max(zs):
        x = min(xs) + step
        while x < max(xs):
            if _inside((x, z), poly):
                d = min(_seg(x, z, poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly)))
                if d > best_d:
                    best, best_d = (x, z), d
            x += step
        z += step
    return best


def _seg(px, pz, a, b) -> float:
    ax, az = a
    bx, bz = b
    dx, dz = bx - ax, bz - az
    den = dx * dx + dz * dz
    t = 0.0 if den == 0 else max(0.0, min(1.0, ((px - ax) * dx + (pz - az) * dz) / den))
    return math.hypot(px - (ax + t * dx), pz - (az + t * dz))


def render_depth(poly: list[Vec2], height_m: float, h: int = 96, w: int = 192,
                 cam_y: float = 1.5, max_el_deg: float = 32.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Exact ray cast against the room polygon's vertical walls, floor and ceiling."""
    az = np.linspace(-math.pi, math.pi, w, endpoint=False)[None, :].repeat(h, axis=0)
    el = np.linspace(-math.radians(max_el_deg), math.radians(max_el_deg), h)[:, None].repeat(w, axis=1)

    dx = np.cos(el) * np.sin(az)
    dz = -np.cos(el) * np.cos(az)
    dy = np.sin(el)

    t = np.full((h, w), np.inf)
    for i in range(len(poly)):
        ax, az_ = poly[i]
        bx, bz = poly[(i + 1) % len(poly)]
        ex, ez = bx - ax, bz - az_
        det = ex * dz - dx * ez
        with np.errstate(divide="ignore", invalid="ignore"):
            tt = (ex * az_ - ax * ez) / det
            u = (dx * az_ - dz * ax) / det
        ok = (np.abs(det) > 1e-12) & (tt > 1e-6) & (u >= 0) & (u <= 1)
        t = np.where(ok & (tt < t), tt, t)

    ty_floor = np.where(dy < -1e-9, (0 - cam_y) / dy, np.inf)
    ty_ceil = np.where(dy > 1e-9, (height_m - cam_y) / dy, np.inf)
    return np.minimum(t, np.minimum(ty_floor, ty_ceil)), az, el


def points_from_depth(depth: np.ndarray, az: np.ndarray, el: np.ndarray,
                      cam_y: float = 1.5) -> np.ndarray:
    dx = np.cos(el) * np.sin(az)
    dy = np.sin(el)
    dz = -np.cos(el) * np.cos(az)
    x = depth * dx
    y = cam_y + depth * dy
    z = depth * dz
    return np.stack([x, y, z], axis=-1).reshape(-1, 3).astype(np.float32)


def make_case(seed: int, width_m: float | None = None, depth_m: float | None = None,
              noise_m: float = 0.02, outlier_frac: float = 0.01,
              height_m: float = 2.5, drop_frac: float = 0.03,
              clutter: bool = False, shape: str = "rect") -> Case:
    rng = np.random.default_rng(seed)
    w = width_m if width_m is not None else float(rng.uniform(3.0, 6.0))
    d = depth_m if depth_m is not None else float(rng.uniform(3.0, 6.0))

    poly = room_polygon(shape, w, d)
    cam = interior_point(poly)
    poly = [(x - cam[0], z - cam[1]) for x, z in poly]
    depth, az, el = render_depth(poly, height_m)
    pts = points_from_depth(depth, az, el)

    keep = rng.random(len(pts)) > drop_frac
    pts = pts[keep]
    pts += rng.normal(0, noise_m, pts.shape).astype(np.float32)

    n_out = int(len(pts) * outlier_frac)
    if n_out:
        idx = rng.choice(len(pts), n_out, replace=False)
        pts[idx] += rng.normal(0, 0.6, (n_out, 3)).astype(np.float32)

    if clutter:
        # an interior box: its faces are planes but not room boundaries
        cx, cz = rng.uniform(-w / 5, w / 5), rng.uniform(-d / 5, d / 5)
        half, top = 0.4, 1.0
        n_per = 400
        for axis, sign in ((0, -1), (0, 1), (1, -1), (1, 1)):
            u = rng.uniform(-half, half, n_per)
            yy = rng.uniform(0.05, top, n_per)
            if axis == 0:
                xx, zz = np.full(n_per, cx + sign * half), cz + u
            else:
                xx, zz = cx + u, np.full(n_per, cz + sign * half)
            pts = np.concatenate([pts, np.stack([xx, yy, zz], axis=1).astype(np.float32)])

    gt = GroundTruth(room_id=f"synth-{seed:03d}", polygon=poly,
                     ceiling_height_m=height_m, width_m=w, depth_m=d)
    return Case(gt=gt, points=PointCloud(xyz=pts, source=f"synth:{seed}"))
