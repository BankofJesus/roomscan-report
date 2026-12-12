"""Monocular depth adapter (DA3 / DA2 outputs) — depth map -> point cloud.

Depth files are float32 `.npy` in metres (DA3METRIC-LARGE) or arbitrary scale
(relative models; caller must anchor the scale before trusting dimensions).
"""
from __future__ import annotations

import json
import os

import numpy as np


def _pinhole(depth: np.ndarray, intr: dict) -> np.ndarray:
    h, w = depth.shape
    fx, fy, cx, cy = intr["fx"], intr["fy"], intr["cx"], intr["cy"]
    u, v = np.meshgrid(np.arange(w), np.arange(h))
    x = (u - cx) / fx * depth
    y = -(v - cy) / fy * depth
    z = -depth
    return np.stack([x, y, z], -1).reshape(-1, 3)


def _equirect(depth: np.ndarray) -> np.ndarray:
    h, w = depth.shape
    az = np.linspace(-np.pi, np.pi, w, endpoint=False)[None, :].repeat(h, 0)
    el = np.linspace(-np.pi / 2, np.pi / 2, h)[:, None].repeat(w, 1)
    x = depth * np.cos(el) * np.sin(az)
    y = depth * np.sin(el)
    z = -depth * np.cos(el) * np.cos(az)
    return np.stack([x, y, z], -1).reshape(-1, 3)


def load_points(depth_path: str, meta_path: str | None = None,
                scale: float = 1.0) -> np.ndarray:
    depth = np.load(depth_path).astype(np.float64) * scale
    meta = json.load(open(meta_path)) if meta_path and os.path.exists(meta_path) else {}
    if meta.get("projection") == "equirect" or depth.shape[1] >= 2 * depth.shape[0]:
        pts = _equirect(depth)
    elif "fx" in meta:
        pts = _pinhole(depth, meta)
    else:
        raise ValueError("need meta with projection=equirect or pinhole intrinsics")
    return pts[np.isfinite(pts).all(axis=1)].astype(np.float32)
