"""Plane -> wall segment, then wall segments -> ordered room polygon.

The polygon stage does the Manhattan part explicitly: wall directions are
clustered to 90 degrees, the best-supported line per direction survives, and
corners come from intersecting neighbours. That keeps the output rectilinear
the way real floorplans are, without needing a learned model.
"""
from __future__ import annotations

import math

import numpy as np

from .planes import Plane
from .schema import Vec2, Wall


def planes_to_walls(planes: list[Plane], *, max_walls: int = 8,
                    min_length: float = 0.8) -> list[Wall]:
    walls: list[Wall] = []
    for p in planes[:max_walls]:
        # line direction perpendicular to the plane normal
        tx, tz = -p.nz, p.nx
        proj = p.inliers[:, 0] * tx + p.inliers[:, 2] * tz
        if len(proj) < 20:
            continue
        a, b = np.percentile(proj, 2), np.percentile(proj, 98)
        if b - a < min_length:
            continue
        ax = p.nx * p.d + tx * a
        az = p.nz * p.d + tz * a
        bx = p.nx * p.d + tx * b
        bz = p.nz * p.d + tz * b
        walls.append(Wall(ax, az, bx, bz, support=p.support, plane=(p.nx, p.nz, p.d)))
    return walls


def _intersect(l1: Wall, l2: Wall) -> Vec2 | None:
    (n1x, n1z, d1), (n2x, n2z, d2) = l1.plane, l2.plane
    det = n1x * n2z - n2x * n1z
    if abs(det) < 1e-6:
        return None
    x = (d1 * n2z - d2 * n1z) / det
    z = (n1x * d2 - n2x * d1) / det
    if not (math.isfinite(x) and math.isfinite(z)):
        return None
    if max(abs(x), abs(z)) > 30.0:  # runaway corner
        return None
    return (float(x), float(z))


def _wall_angle(w: Wall) -> float:
    nx, nz = (w.plane[0], w.plane[1]) if w.plane else (-(w.y2 - w.y1), w.x2 - w.x1)
    return math.atan2(nz, nx) % (2 * math.pi)


def _ang_dist(a: float, b: float) -> float:
    d = abs(a - b) % (2 * math.pi)
    return min(d, 2 * math.pi - d)


def walls_to_polygon(walls: list[Wall], *, max_dirs: int = 4,
                    extent: tuple[float, float, float, float] | None = None) -> list[Vec2]:
    """Cluster by direction, keep the far wall per cluster, intersect neighbours.

    Clutter faces sit closer than room walls, so within a direction cluster the
    farthest well-supported plane wins. Missing directions are closed from the
    capture extent (camera is inside the room), which keeps a 3-wall scan from
    collapsing to half a room.
    """
    if not walls:
        return []
    cand = [w for w in walls if w.plane]
    if len(cand) < 2:
        return _hull_fallback(walls)

    groups: list[list[Wall]] = []
    for w in sorted(cand, key=lambda w: -w.support):
        for g in groups:
            if _ang_dist(_wall_angle(w), _wall_angle(g[0])) < math.radians(12):
                g.append(w)
                break
        else:
            groups.append([w])

    picked: list[Wall] = []
    for g in groups:
        top = max(x.support for x in g)
        strong = [x for x in g if x.support >= 0.5 * top]
        picked.append(max(strong, key=lambda x: x.plane[2]))  # farthest = room wall

    picked.sort(key=lambda w: -w.support)
    kept: list[Wall] = []
    for w in picked:
        if not kept:
            kept.append(w)
            continue
        gap = min(_ang_dist(_wall_angle(w), _wall_angle(k)) for k in kept)
        if gap >= math.radians(12) and len(kept) < max_dirs:
            kept.append(w)

    if len(kept) < 3:
        return _rect_fallback(walls, extent)
    kept.sort(key=_wall_angle)

    corners: list[Vec2] = []
    for i in range(len(kept)):
        c = _intersect(kept[i], kept[(i + 1) % len(kept)])
        if c is None:
            return _rect_fallback(walls, extent)
        corners.append(c)

    poly = _ccw(corners)
    if not _area_sane(poly, walls, extent):
        return _rect_fallback(walls, extent)
    return poly


def _area_sane(poly: list[Vec2], walls: list[Wall],
               extent: tuple[float, float, float, float] | None = None) -> bool:
    area = abs(sum(poly[i][0] * poly[(i + 1) % len(poly)][1]
                   - poly[(i + 1) % len(poly)][0] * poly[i][1]
                   for i in range(len(poly)))) / 2
    if extent:
        bbox = max(1e-6, (extent[1] - extent[0]) * (extent[3] - extent[2]))
    else:
        xs = [c for w in walls for c in (w.x1, w.x2)]
        zs = [c for w in walls for c in (w.y1, w.y2)]
        bbox = max(1e-6, (max(xs) - min(xs)) * (max(zs) - min(zs)))
    return 0.45 * bbox <= area <= 1.8 * bbox


def _rect_fallback(walls: list[Wall], extent: tuple[float, float, float, float] | None = None) -> list[Vec2]:
    if extent:
        x0, x1, z0, z1 = extent
    else:
        xs = [c for w in walls for c in (w.x1, w.x2)]
        zs = [c for w in walls for c in (w.y1, w.y2)]
        if not xs:
            return []
        x0, x1 = min(xs), max(xs)
        z0, z1 = min(zs), max(zs)
    x0, x1 = max(x0, -15.0), min(x1, 15.0)
    z0, z1 = max(z0, -15.0), min(z1, 15.0)
    if x1 - x0 < 0.5 or z1 - z0 < 0.5:
        return _hull_fallback(walls)
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]


def _ccw(poly: list[Vec2]) -> list[Vec2]:
    s = 0.0
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        s += x1 * y2 - x2 * y1
    return poly if s > 0 else list(reversed(poly))


def _hull_fallback(walls: list[Wall]) -> list[Vec2]:
    pts = [(w.x1, w.y1) for w in walls] + [(w.x2, w.y2) for w in walls]
    pts = sorted(set((round(x, 3), round(y, 3)) for x, y in pts))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]
