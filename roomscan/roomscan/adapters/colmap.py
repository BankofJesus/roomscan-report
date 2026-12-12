"""COLMAP adapter — runs a clean-build binary as a separate process.

License notes for the production build (see the v3 report):
  * core is BSD-3, but the default build compiles AGPL-3 (LSD), GPL (CGAL) and
    UNC research-only (SiftGPU) code. Build with CUDA/OPENGL/GUI/LSD/CGAL off
    and use CPU SIFT.
  * keep COLMAP out of the app binary: call it via subprocess so the app stays
    closed-source and the GPL/AGPL surface is a separate program.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass

BUILD_FLAGS = [
    "-DCUDA_ENABLED=OFF", "-DOPENGL_ENABLED=OFF", "-DGUI_ENABLED=OFF",
    "-DLSD_ENABLED=OFF", "-DCGAL_ENABLED=OFF", "-DTESTS_ENABLED=OFF",
]


@dataclass
class ColmapResult:
    ok: bool
    sparse: str = ""
    log: str = ""
    reason: str = ""


def binary() -> str | None:
    return os.environ.get("COLMAP_BIN") or shutil.which("colmap")


def configure_cmd(src: str, build: str) -> list[str]:
    return ["cmake", "-S", src, "-B", build, "-DCMAKE_BUILD_TYPE=Release", *BUILD_FLAGS]


def reconstruct(images_dir: str, workdir: str, *, timeout: int = 900) -> ColmapResult:
    exe = binary()
    if not exe:
        return ColmapResult(False, reason="colmap binary not found (set COLMAP_BIN)")
    os.makedirs(workdir, exist_ok=True)
    cmd = [exe, "automatic_reconstructor",
           "--image_path", images_dir, "--workspace_path", workdir,
           "--data_type", "INDIVIDUAL", "--quality", "MEDIUM",
           "--SiftExtraction.use_gpu", "0", "--SiftMatching.use_gpu", "0"]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return ColmapResult(False, reason=f"timeout {timeout}s")
    sparse = os.path.join(workdir, "sparse")
    return ColmapResult(p.returncode == 0, sparse=sparse,
                        log=(p.stdout + p.stderr)[-4000:],
                        reason="" if p.returncode == 0 else f"exit {p.returncode}")
