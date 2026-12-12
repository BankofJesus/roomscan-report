"""Data contracts for the room-scan vertical slice.

Everything the pipeline touches is JSON-serialisable so a capture client (iOS
ARKit/RoomPlan, Android ARCore, 360 pano) can produce the same shapes a
synthetic benchmark produces. Units are metres and degrees unless stated.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from typing import Any, Literal

Vec2 = tuple[float, float]

CAPTURE_SCHEMA = "roomscan.capture.v1"
RESULT_SCHEMA = "roomscan.result.v1"
EVAL_SCHEMA = "roomscan.eval.v1"


@dataclass
class PointCloud:
    """Back-projected capture. `xyz` is Nx3 float32, `rgb` optional Nx3 uint8."""

    xyz: Any
    rgb: Any | None = None
    source: str = "unknown"
    note: str = ""


@dataclass
class Wall:
    x1: float
    y1: float
    x2: float
    y2: float
    support: int = 0
    plane: tuple[float, float, float] | None = None  # (nx, nz, d)

    @property
    def length(self) -> float:
        return ((self.x2 - self.x1) ** 2 + (self.y2 - self.y1) ** 2) ** 0.5


@dataclass
class Floorplan:
    room_id: str
    polygon: list[Vec2]              # ordered corners, CCW or CW, metres
    walls: list[Wall]
    ceiling_height_m: float
    method: Literal["synth", "photo_photogrammetry", "lidar_scan"] = "photo_photogrammetry"
    confidence: float = 0.0
    stages_ms: dict[str, float] = field(default_factory=dict)
    schema: str = RESULT_SCHEMA

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class GroundTruth:
    room_id: str
    polygon: list[Vec2]
    ceiling_height_m: float
    width_m: float
    depth_m: float
    source: str = "synth"

    @property
    def area_m2(self) -> float:
        return polygon_area(self.polygon)


@dataclass
class Case:
    gt: GroundTruth
    points: PointCloud


def polygon_area(poly: list[Vec2]) -> float:
    """Absolute shoelace area."""
    n = len(poly)
    if n < 3:
        return 0.0
    s = 0.0
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return abs(s) / 2.0


def write_json(path: str, obj: dict) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def read_json(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)
