#!/usr/bin/env python3
"""grade_forge.py: kinearc colour grading. Bakes look JSON into .cube LUTs, applies them to
video or stills with FFmpeg, and matches a reference video's colour.

  python kinearc_cli.py grade build assets/looks/*.json             # look.json -> look.cube (33^3)
  python kinearc_cli.py grade apply look.json in.mp4 out.mp4 [--no-optics] [--interp trilinear]
  python kinearc_cli.py grade match --ref ref.mp4 --src render.mp4 --out looks/match [--strength 0.8]
  python kinearc_cli.py grade stats a.mp4 b.mp4                      # CIELAB mean/std per video
  python kinearc_cli.py grade selftest

The colour pipeline works on display-referred sRGB (after tone mapping), the same place
assets/craft/kinearc-grade.js samples the LUT, so one .cube grades both the browser render
and any footage. Full guide: references/grading.md
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

LUMA = np.array([0.2126, 0.7152, 0.0722])


def srgb_to_linear(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(x):
    x = np.clip(x, 0.0, None)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def s_curve(x, contrast, pivot):
    """Contrast around a pivot that keeps 0 and 1 fixed, so nothing clips hard."""
    if contrast == 1.0:
        return x
    x = np.clip(x, 0.0, 1.0)
    lo = pivot * np.power(np.clip(x / pivot, 0, None), contrast)
    hi = 1 - (1 - pivot) * np.power(np.clip((1 - x) / (1 - pivot), 0, None), contrast)
    return np.where(x < pivot, lo, hi)


def apply_color(rgb, c):
    """rgb: (..., 3) display sRGB in [0, 1]. c: the look's "color" block."""
    lin = srgb_to_linear(np.clip(rgb, 0, 1))
    lin = lin * (2.0 ** c.get("exposure", 0.0))
    t, g = c.get("temperature", 0.0), c.get("tint", 0.0)
    wb = np.array([1 + 0.18 * t, 1 - 0.12 * g, 1 - 0.18 * t])
    wb = wb / (wb @ LUMA)
    lin = lin * wb
    x = linear_to_srgb(lin)

    x = s_curve(x, c.get("contrast", 1.0), c.get("pivot", 0.45))

    cdl = c.get("cdl", {})
    slope = np.array(cdl.get("slope", [1, 1, 1]), dtype=float)
    offset = np.array(cdl.get("offset", [0, 0, 0]), dtype=float)
    power = np.array(cdl.get("power", [1, 1, 1]), dtype=float)
    x = np.power(np.clip(x * slope + offset, 0, 1), power)

    sat = c.get("saturation", 1.0)
    lum = (x @ LUMA)[..., None]
    x = lum + (x - lum) * sat

    split = c.get("split")
    if split:
        lum = np.clip(x @ LUMA, 0, 1)[..., None]
        bal = split.get("balance", 0.0)
        ws = np.clip(1 - lum - bal, 0, 1) ** 2
        wh = np.clip(lum - bal, 0, 1) ** 2
        sh = np.array(split["shadows"], dtype=float)
        hi = np.array(split["highlights"], dtype=float)
        amt = split.get("amount", 0.2)
        x = x + amt * (ws * (sh - sh @ LUMA) + wh * (hi - hi @ LUMA))

    fade = c.get("fade", 0.0)
    roll = c.get("highlight_rolloff", 0.0)
    x = fade + x * (1 - fade - roll)
    return np.clip(x, 0, 1)


def identity_grid(n):
    r = np.linspace(0, 1, n)
    b, g, rr = np.meshgrid(r, r, r, indexing="ij")
    return np.stack([rr, g, b], axis=-1).reshape(-1, 3)


def write_cube(path, table, n, title):
    lines = [f'TITLE "{title}"', f"LUT_3D_SIZE {n}", "DOMAIN_MIN 0.0 0.0 0.0", "DOMAIN_MAX 1.0 1.0 1.0"]
    lines += [f"{r:.6f} {g:.6f} {b:.6f}" for r, g, b in table]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def build(look_path, n=33):
    """Bake the look's "color" block. Looks without one (e.g. from `match`) keep their existing .cube."""
    look = json.loads(Path(look_path).read_text(encoding="utf-8"))
    out = Path(look_path).with_suffix(".cube")
    if "color" not in look:
        if not out.exists():
            raise FileNotFoundError(f"{look_path} has no 'color' block and {out} does not exist")
        return out, look
    write_cube(out, apply_color(identity_grid(n), look.get("color", {})), n, look.get("name", out.stem))
    return out, look


def ffmpeg_optics(look):
    o = look.get("optics", {})
    f = []
    if o.get("vignette", 0) > 0:
        f.append(f"vignette=angle={0.35 + 0.6 * o['vignette']:.3f}")
    if o.get("grain", 0) > 0:
        f.append(f"noise=alls={int(o['grain'] * 260)}:allf=t")
    return f


def apply(look_path, src, dst, optics=True, interp="tetrahedral"):
    cube, look = build(look_path)
    # Run FFmpeg next to the .cube so the filter gets a bare file name (no drive-letter escaping).
    vf = [f"lut3d=file={cube.name}:interp={interp}"]
    if optics:
        vf += ffmpeg_optics(look)
    is_image = Path(dst).suffix.lower() in (".png", ".jpg", ".tif", ".tiff")
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-vf", ",".join(vf)]
    if not is_image:
        cmd += ["-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "copy"]
    cmd[cmd.index("-i") + 1] = str(Path(src).resolve())
    subprocess.run(cmd + [str(Path(dst).resolve())], check=True, cwd=cube.parent)
    return dst


def sample_frames(video, count=12, width=270):
    with tempfile.TemporaryDirectory() as td:
        dur = float(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
            capture_output=True, text=True, check=True).stdout.strip())
        pix = []
        for i in range(count):
            t = dur * (i + 0.5) / count
            raw = subprocess.run(
                ["ffmpeg", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
                 "-vf", f"scale={width}:-2", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                capture_output=True, check=True).stdout
            pix.append(np.frombuffer(raw, np.uint8).reshape(-1, 3))
        return np.concatenate(pix).astype(np.float64) / 255.0


M_RGB2XYZ = np.array([[0.4124564, 0.3575761, 0.1804375],
                      [0.2126729, 0.7151522, 0.0721750],
                      [0.0193339, 0.1191920, 0.9503041]])
M_XYZ2RGB = np.linalg.inv(M_RGB2XYZ)
D65 = np.array([0.95047, 1.0, 1.08883])


def to_lab(rgb):
    """sRGB [0,1] -> CIELAB (D65)."""
    xyz = (srgb_to_linear(np.clip(rgb, 0, 1)) @ M_RGB2XYZ.T) / D65
    f = np.where(xyz > (6 / 29) ** 3, np.cbrt(xyz), xyz / (3 * (6 / 29) ** 2) + 4 / 29)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def from_lab(lab):
    fy = (lab[..., 0] + 16) / 116
    f = np.stack([fy + lab[..., 1] / 500, fy, fy - lab[..., 2] / 200], -1)
    xyz = np.where(f > 6 / 29, f ** 3, 3 * (6 / 29) ** 2 * (f - 4 / 29)) * D65
    return np.clip(linear_to_srgb(xyz @ M_XYZ2RGB.T), 0, 1)


def match(ref, src, out_stem, strength=0.8, n=33):
    """Mean/std colour transfer in CIELAB (Reinhard-style), baked into a LUT."""
    ref_lab, src_lab = to_lab(sample_frames(ref)), to_lab(sample_frames(src))
    mu_r, sd_r = ref_lab.mean(0), ref_lab.std(0)
    mu_s, sd_s = src_lab.mean(0), src_lab.std(0)
    scale = np.clip(sd_r / np.maximum(sd_s, 1e-6), 0.5, 2.0)
    grid = identity_grid(n)
    lab = to_lab(grid)
    moved = (lab - mu_s) * scale + mu_r
    table = grid + strength * (from_lab(moved) - grid)
    out_stem = Path(out_stem)
    write_cube(out_stem.with_suffix(".cube"), np.clip(table, 0, 1), n, f"match {Path(ref).name}")
    out_stem.with_suffix(".json").write_text(json.dumps({
        "name": f"match {Path(ref).name}", "source": "match", "strength": strength,
        "optics": {"grain": 0.0, "vignette": 0.0},
    }, indent=2), encoding="utf-8")
    return {"ref_mean_lab": mu_r.round(3).tolist(), "src_mean_lab": mu_s.round(3).tolist(),
            "ref_std_lab": sd_r.round(3).tolist(), "src_std_lab": sd_s.round(3).tolist()}


def lab_stats(video):
    lab = to_lab(sample_frames(video))
    return {"mean": lab.mean(0).round(3).tolist(), "std": lab.std(0).round(3).tolist()}


def selftest():
    grid = identity_grid(17)
    assert np.allclose(apply_color(grid, {}), grid, atol=1e-9), "empty look must be identity"
    assert np.allclose(from_lab(to_lab(grid)), grid, atol=1e-6), "lab round trip"
    warm = apply_color(np.array([[0.5, 0.5, 0.5]]), {"temperature": 0.5})[0]
    assert warm[0] > warm[2], "positive temperature must warm"
    with tempfile.TemporaryDirectory() as td:
        cube = Path(td) / "m.cube"
        cube.write_text("LUT_3D_SIZE 2\nkeep\n", encoding="utf-8")
        (Path(td) / "m.json").write_text('{"name": "m", "source": "match"}', encoding="utf-8")
        build(Path(td) / "m.json")
        assert "keep" in cube.read_text(encoding="utf-8"), "build must not overwrite a match LUT"
    print(json.dumps({"selftest": "ok"}))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build"); b.add_argument("looks", nargs="+")
    a = sub.add_parser("apply"); a.add_argument("look"); a.add_argument("src"); a.add_argument("dst")
    a.add_argument("--no-optics", action="store_true"); a.add_argument("--interp", default="tetrahedral")
    m = sub.add_parser("match"); m.add_argument("--ref", required=True); m.add_argument("--src", required=True)
    m.add_argument("--out", required=True); m.add_argument("--strength", type=float, default=0.8)
    s = sub.add_parser("stats"); s.add_argument("videos", nargs="+")
    sub.add_parser("selftest")
    args = ap.parse_args()
    if args.cmd == "build":
        print(json.dumps({"built": [str(build(p)[0]) for p in args.looks]}))
    elif args.cmd == "apply":
        apply(args.look, args.src, args.dst, optics=not args.no_optics, interp=args.interp)
        print(json.dumps({"out": args.dst}))
    elif args.cmd == "match":
        print(json.dumps(match(args.ref, args.src, args.out, args.strength)))
    elif args.cmd == "stats":
        print(json.dumps({Path(v).name: lab_stats(v) for v in args.videos}))
    else:
        selftest()


if __name__ == "__main__":
    sys.exit(main())
