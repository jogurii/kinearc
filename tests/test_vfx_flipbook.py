import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np


REPO_ROOT = Path(__file__).resolve().parent.parent
CLI = REPO_ROOT / "scripts" / "kinearc_cli.py"


def _make_glow_clip(out_mp4: Path, frames: int = 24, size: int = 128) -> None:
    tmp_dir = out_mp4.parent / "frames"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    cx = cy = size / 2.0
    for i in range(frames):
        t = i / max(frames - 1, 1)
        rad = 8.0 + 26.0 * np.sin(t * np.pi)
        dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
        glow = np.clip(1.0 - dist / max(rad, 1.0), 0.0, 1.0) ** 1.6
        rgb = np.zeros((size, size, 3), dtype=np.uint8)
        rgb[..., 2] = np.clip(glow * 255.0, 0, 255).astype(np.uint8)
        rgb[..., 1] = np.clip(glow * 180.0, 0, 255).astype(np.uint8)
        rgb[..., 0] = np.clip(glow * 90.0, 0, 255).astype(np.uint8)
        cv2.imwrite(str(tmp_dir / f"f_{i:03d}.png"), rgb)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-framerate",
            "24",
            "-i",
            str(tmp_dir / "f_%03d.png"),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(out_mp4),
        ],
        check=True,
    )


def _run_cli(*args: str) -> dict:
    proc = subprocess.run(
        [sys.executable, str(CLI), "vfx-flipbook", *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def test_vfx_flipbook_pipeline(tmp_path: Path) -> None:
    clip = tmp_path / "burst.mp4"
    sheet = tmp_path / "burst_4x4.png"
    graded = tmp_path / "burst_4x4_fire.png"
    contact = tmp_path / "contact.jpg"
    _make_glow_clip(clip)

    res_fb = _run_cli("flipbook", str(clip), str(sheet), "--cols", "4", "--rows", "4", "--cell", "64", "--contact", str(contact))
    assert res_fb["ok"] is True
    assert res_fb["sheet_size"] == [256, 256]
    assert sheet.is_file()
    assert contact.is_file()

    img = cv2.imread(str(sheet), cv2.IMREAD_UNCHANGED)
    assert img is not None and img.shape == (256, 256, 4)

    res_gr = _run_cli("grade", str(sheet), str(graded), "--element", "fire", "--cols", "4", "--rows", "4", "--fade-tail", "0.25", "--cool-tail", "0.4")
    assert res_gr["ok"] is True
    assert graded.is_file()

    res_au = _run_cli("audit", str(graded), "--cols", "4", "--rows", "4", "--strict")
    assert res_au["ok"] is True
    assert res_au["border_cells"] == []


def test_vfx_audit_flags_border_touch(tmp_path: Path) -> None:
    bad = tmp_path / "bad.png"
    rgba = np.full((64, 64, 4), 255, dtype=np.uint8)
    cv2.imwrite(str(bad), rgba)

    proc = subprocess.run(
        [sys.executable, str(CLI), "vfx-flipbook", "audit", str(bad), "--strict"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 1
    data = json.loads(proc.stdout)
    assert data["ok"] is False
    assert data["metrics"]["touches_border"] is True
