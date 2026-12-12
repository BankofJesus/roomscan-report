"""Top-down occupancy fallback: points -> interior mask -> boundary polygon.

The plane fit is precise on boxes but collapses on concave rooms (L-shapes) and
over-segments on clutter. This stage is the topology backstop: rasterise the
wall band, close it, flood the outside, keep the largest interior blob, trace
its boundary and simplify. It is the same "density map -> polygon" idea the
literature uses, just without a learned decoder.
"""
from __future__ import annotations

import math
from collections import defaultdict, deque

import numpy as np

from .schema import Vec2

CELL = 0.06
MIN_AREA = 1.0


def _close(grid: np.ndarray) -> np.ndarray:
    def dilate(g):
        out = g.copy()
        for dz in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dz == 0 and dx == 0:
                    continue
                out[max(0, dz):g.shape[0] + min(0, dz), max(0, dx):g.shape[1] + min(0, dx)] |= \
                    g[max(0, -dz):g.shape[0] + min(0, -dz), max(0, -dx):g.shape[1] + min(0, -dx)]
        return out

    g = grid
    for _ in range(3):
        g = dilate(g)
    for _ in range(3):
        g = ~dilate(~g)  # erode
    return g


def _largest_blob(mask: np.ndarray) -> np.ndarray:
    seen = np.zeros_like(mask)
    best, best_n = None, 0
    h, w = mask.shape
    for sz in range(h):
        for sx in range(w):
            if not mask[sz, sx] or seen[sz, sx]:
                continue
            q = deque([(sz, sx)])
            seen[sz, sx] = True
            blob = []
            while q:
                z, x = q.popleft()
                blob.append((z, x))
                for dz, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nz, nx = z + dz, x + dx
                    if 0 <= nz < h and 0 <= nx < w and mask[nz, nx] and not seen[nz, nx]:
                        seen[nz, nx] = True
                        q.append((nz, nx))
            if len(blob) > best_n:
                best, best_n = blob, len(blob)
    out = np.zeros_like(mask)
    for z, x in best or []:
        out[z, x] = True
    return out


def _trace(mask: np.ndarray) -> list[tuple[float, float]]:
    """Cell corners around the blob, chained into the longest loop."""
    edges = defaultdict(list)
    h, w = mask.shape
    for z in range(h):
        for x in range(w):
            if not mask[z, x]:
                continue
            if z == 0 or not mask[z - 1, x]:
                edges[(x, z)].append((x + 1, z))
            if z == h - 1 or not mask[z + 1, x]:
                edges[(x + 1, z + 1)].append((x, z + 1))
            if x == 0 or not mask[z, x - 1]:
                edges[(x, z + 1)].append((x, z))
            if x == w - 1 or not mask[z, x + 1]:
                edges[(x + 1, z)].append((x + 1, z + 1))

    best: list[tuple[int, int]] = []
    for start in list(edges):
        loop = [start]
        cur = start
        prev = None
        while True:
            nxts = [n for n in edges.get(cur, []) if n != prev]
            if not nxts:
                break
            nxt = nxts[0]
            prev, cur = cur, nxt
            if cur == start:
                break
            loop.append(cur)
            if len(loop) > 20000:
                break
        if len(loop) > len(best):
            best = loop
    return [(float(x), float(z)) for x, z in best]


def _rdp(pts: list[Vec2], eps: float) -> list[Vec2]:
    if len(pts) < 3:
        return pts
    a, b = np.array(pts[0]), np.array(pts[-1])
    ab = b - a
    denom = np.linalg.norm(ab)
    best_i, best_d = -1, -1.0
    for i in range(1, len(pts) - 1):
        p = np.array(pts[i])
        d = np.linalg.norm(np.cross(ab, p - a)) / denom if denom else np.linalg.norm(p - a)
        if d > best_d:
            best_i, best_d = i, d
    if best_d <= eps:
        return [pts[0], pts[-1]]
    return _rdp(pts[: best_i + 1], eps)[:-1] + _rdp(pts[best_i:], eps)


def occupancy_polygon(xyz: np.ndarray, *, cell: float = CELL,
                      eps: float = 0.12) -> list[Vec2]:
    if len(xyz) < 200:
        return []
    y = xyz[:, 1]
    lo = np.percentile(y, 2)
    pts = xyz[(y > lo + 0.3) & (y < np.percentile(y, 98) - 0.2)]
    if len(pts) < 200:
        pts = xyz

    x0, z0 = pts[:, 0].min() - 0.5, pts[:, 2].min() - 0.5
    x1, z1 = pts[:, 0].max() + 0.5, pts[:, 2].max() + 0.5
    w = int(math.ceil((x1 - x0) / cell)) + 1
    h = int(math.ceil((z1 - z0) / cell)) + 1
    if w * h > 900_000:
        return []

    grid = np.zeros((h, w), dtype=bool)
    ix = ((pts[:, 0] - x0) / cell).astype(int)
    iz = ((pts[:, 2] - z0) / cell).astype(int)
    ok = (ix >= 0) & (ix < w) & (iz >= 0) & (iz < h)
    grid[iz[ok], ix[ok]] = True
    grid = _close(grid)

    free = ~grid
    outside = np.zeros_like(grid)
    outside[0, :] = free[0, :]
    outside[-1, :] = free[-1, :]
    outside[:, 0] = free[:, 0]
    outside[:, -1] = free[:, -1]
    while True:
        grown = outside.copy()
        grown[1:] |= outside[:-1]
        grown[:-1] |= outside[1:]
        grown[:, 1:] |= outside[:, :-1]
        grown[:, :-1] |= outside[:, 1:]
        grown &= free
        if np.array_equal(grown, outside):
            break
        outside = grown

    interior = free & ~outside
    if interior.sum() < 50:
        return []
    interior = _largest_blob(interior)
    if interior.sum() * cell * cell < MIN_AREA:
        return []

    loop = _trace(interior)
    if len(loop) < 5:
        return []
    # close the loop and simplify
    loop.append(loop[0])
    simple = _rdp(loop, eps / cell)
    if len(simple) > 1 and simple[0] == simple[-1]:
        simple = simple[:-1]
    poly = [(x0 + x * cell, z0 + z * cell) for x, z in simple]
    if len(poly) < 3:
        return []
    s = sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
            for i in range(len(poly)))
    return poly if s > 0 else list(reversed(poly))
