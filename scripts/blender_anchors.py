"""
blender_anchors.py — 3D-to-2D Screen-Space Anchor Exporter for Hybrid kinearc Overlays.

Import inside any headless Blender (`bpy`) scene script to project named 3D objects
directly into 1080x1920 pixel coordinates (`anchors_2d.json`) via `world_to_camera_view`.
Eliminates manual pixel guessing and visual retry loops when placing Hybrid C callout arrows.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class AnchorRecorder:
    """Samples named Blender object world positions into normalized & pixel 2D screen coordinates."""

    def __init__(self, width: int = 1080, height: int = 1920, fps: int = 60) -> None:
        self.width = int(width)
        self.height = int(height)
        self.fps = int(fps)
        self.tracks: dict[str, list[dict[str, Any]]] = {}

    def record(self, scene: Any, cam_obj: Any, t_sec: float, targets: dict[str, Any]) -> None:
        from bpy_extras.object_utils import world_to_camera_view  # type: ignore

        for name, obj in targets.items():
            if obj is None:
                continue
            world_pos = obj.matrix_world.translation
            ndc = world_to_camera_view(scene, cam_obj, world_pos)
            px = round(float(ndc.x) * self.width, 1)
            py = round((1.0 - float(ndc.y)) * self.height, 1)
            visible = bool(ndc.z > 0.0 and -0.1 <= ndc.x <= 1.1 and -0.1 <= ndc.y <= 1.1)
            self.tracks.setdefault(name, []).append(
                {"t": round(float(t_sec), 4), "x": px, "y": py, "visible": visible}
            )

    def save(self, out_path: str | Path) -> Path:
        p = Path(out_path).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "width": self.width,
            "height": self.height,
            "fps": self.fps,
            "tracks": self.tracks,
        }
        p.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return p
