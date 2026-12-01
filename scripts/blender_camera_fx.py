#!/usr/bin/env python3
"""
blender_camera_fx.py — Deterministic Camera Physics for Blender (bpy) & Procedural 3D Scenes.

Provides critically-damped spring interpolation, seeded handheld micro-breathing, and
exponential-decay impact recoil synced to `timeline.json` `keyword_events` so 3D cameras
feel physically weighted rather than linearly keyframed.
"""

from __future__ import annotations

import math
from typing import Iterable


def damped_spring(dt: float, *, stiffness: float = 220.0, damping: float = 18.0) -> float:
    """Deterministic spring progress in [0..~1.05] for elapsed time `dt >= 0`."""
    if dt <= 0.0:
        return 0.0
    w0 = math.sqrt(max(1.0, stiffness))
    zeta = damping / (2.0 * w0)
    if zeta < 1.0:
        wd = w0 * math.sqrt(1.0 - zeta * zeta)
        return 1.0 - math.exp(-zeta * w0 * dt) * (
            math.cos(wd * dt) + (zeta / math.sqrt(1.0 - zeta * zeta)) * math.sin(wd * dt)
        )
    return 1.0 - math.exp(-w0 * dt) * (1.0 + w0 * dt)


def compute_camera_offset(
    t: float,
    *,
    handheld: float = 0.25,
    seed: int = 19,
    impacts: Iterable[float] = (),
    recoil_strength: float = 0.14,
    recoil_decay: float = 9.0,
) -> tuple[tuple[float, float, float], tuple[float, float, float], float]:
    """
    Return `(loc_delta_xyz, target_delta_xyz, roll_rad)` at time `t` in world units.
    Pure deterministic math — zero external dependencies, safe to import inside headless `bpy`.
    """
    lx = ly = lz = 0.0
    tx = ty = tz = 0.0
    roll = 0.0

    if handheld > 0.0:
        s = float(seed) * 0.713
        lx += (math.sin(t * 1.29 + s) * 0.65 + math.sin(t * 2.71 + s * 1.4) * 0.35) * 0.045 * handheld
        ly += math.cos(t * 0.93 + s * 2.1) * 0.03 * handheld
        lz += (math.cos(t * 1.11 + s * 1.2) * 0.65 + math.sin(t * 2.33 + s * 0.5) * 0.35) * 0.04 * handheld
        tx += math.sin(t * 1.05 + s * 0.8) * 0.02 * handheld
        tz += math.cos(t * 0.88 + s * 1.6) * 0.02 * handheld
        roll += math.sin(t * 0.84 + s * 1.9) * 0.008 * handheld

    for idx, it_raw in enumerate(impacts):
        it = float(it_raw)
        dt = t - it
        if dt < 0.0 or dt > 0.65:
            continue
        env = math.exp(-dt * recoil_decay)
        osc = math.sin(dt * 46.0 + idx * 1.7)
        osc2 = math.cos(dt * 35.0 + idx * 2.3)
        lx += osc * recoil_strength * env
        lz += osc2 * recoil_strength * 0.75 * env
        ly -= math.exp(-dt * 12.0) * recoil_strength * 1.2 * math.sin(min(dt * 14.0, math.pi))
        roll += osc * 0.015 * env

    return (lx, ly, lz), (tx, ty, tz), roll


def apply_camera_physics(
    base_loc: tuple[float, float, float],
    base_target: tuple[float, float, float],
    t: float,
    *,
    handheld: float = 0.25,
    seed: int = 19,
    impacts: Iterable[float] = (),
    recoil_strength: float = 0.14,
) -> tuple[tuple[float, float, float], tuple[float, float, float], float]:
    """Return `(final_loc, final_target, roll_rad)` adding handheld breathing & impact recoil."""
    dl, dt_vec, roll = compute_camera_offset(
        t,
        handheld=handheld,
        seed=seed,
        impacts=impacts,
        recoil_strength=recoil_strength,
    )
    final_loc = (base_loc[0] + dl[0], base_loc[1] + dl[1], base_loc[2] + dl[2])
    final_target = (base_target[0] + dt_vec[0], base_target[1] + dt_vec[1], base_target[2] + dt_vec[2])
    return final_loc, final_target, roll
