"""
blender_elevator.py — Deterministic 3D Elevator Shaft Cutaway & Otis Brake Simulation (bpy 4.2 OPTIX).
Driven 100% by compiled `timeline.json` beat & spoken keyword timestamps.
"""

import json
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Vector

_REPO_SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
if str(_REPO_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_REPO_SCRIPTS))
import blender_camera_fx  # noqa: E402

# Parse config path passed after `--` (blender CLI) or as argv[1] (headless bpy)
argv = sys.argv
if "--" in argv:
    cfg_path = Path(argv[argv.index("--") + 1])
else:
    cfg_path = Path(argv[1])

cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
W = int(cfg.get("width", 1080))
H = int(cfg.get("height", 1920))
FPS = int(cfg.get("fps", 60))
SAMPLES = int(cfg.get("samples", 24))
ENGINE = str(cfg.get("engine", "CYCLES")).upper()
REQ_DEVICE = str(cfg.get("device", "GPU")).upper()
FRAMES_DIR = Path(cfg["frames_dir"])
STILL_TIMES = cfg.get("still_times")
EXPORT_GLB = cfg.get("export_glb")

timeline = {}
if cfg.get("timeline_json") and Path(cfg["timeline_json"]).is_file():
    timeline = json.loads(Path(cfg["timeline_json"]).read_text(encoding="utf-8"))

TOTAL_DUR = float(timeline.get("duration", 13.5))
BEATS = {b["id"]: b for b in timeline.get("beats", [])}
KW = timeline.get("keyword_events", {})

T_HOOK_END = float(BEATS.get("hook", {}).get("end", 2.8))
T_MECH_START = float(BEATS.get("mechanism", {}).get("start", T_HOOK_END))
T_MECH_END = float(BEATS.get("mechanism", {}).get("end", 7.2))
T_BRAKE_START = float(BEATS.get("brake", {}).get("start", T_MECH_END))
T_OUTRO_START = float(BEATS.get("outro", {}).get("start", 11.2))
T_SNAP = float(KW.get("cable_snap", T_BRAKE_START + 0.55))
T_LOCK = float(KW.get("brake_lock", T_BRAKE_START + 1.85))


def clamp01(x):
    return max(0.0, min(1.0, x))


def smoothstep(e0, e1, x):
    t = clamp01((x - e0) / max(1e-5, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_vec(a, b, t):
    return Vector((lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)))


# ---------- Reset Scene ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.resolution_x = W
scene.render.resolution_y = H
scene.render.resolution_percentage = 100
scene.render.fps = FPS
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"

if ENGINE == "CYCLES":
    scene.render.engine = "CYCLES"
    scene.cycles.samples = SAMPLES
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 4
    prefs = bpy.context.preferences.addons["cycles"].preferences
    if REQ_DEVICE == "GPU":
        for backend in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = backend
                prefs.refresh_devices()
                gpu_devs = [d for d in prefs.devices if d.type == backend]
                if gpu_devs:
                    for d in prefs.devices:
                        d.use = d.type == backend
                    scene.cycles.device = "GPU"
                    try:
                        scene.cycles.denoiser = "OPTIX" if backend == "OPTIX" else "OPENIMAGEDENOISE"
                    except Exception:
                        pass
                    print(f"[blender_elevator] Cycles GPU enabled: {backend} ({gpu_devs[0].name})")
                    break
            except Exception:
                continue
    else:
        scene.cycles.device = "CPU"
        try:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
        except Exception:
            pass
        print("[blender_elevator] Cycles CPU mode active")
else:
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    try:
        scene.eevee.taa_render_samples = max(4, min(32, SAMPLES))
        scene.eevee.use_raytracing = True
    except Exception:
        pass
    print(f"[blender_elevator] EEVEE Next active (samples={SAMPLES})")

# Color management (AgX cinematic contrast)
try:
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    scene.view_settings.view_transform = "Filmic"
scene.view_settings.exposure = 0.25

# Dark architectural atmosphere world
world = bpy.data.worlds.new("ShaftWorld")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (0.015, 0.022, 0.038, 1.0)
bg.inputs["Strength"].default_value = 0.45


# ---------- Material Helpers ----------
def make_pbr_mat(name, color, metallic=0.2, roughness=0.35, emission=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


mat_concrete = make_pbr_mat("ConcreteShaft", (0.07, 0.085, 0.115), metallic=0.05, roughness=0.72)
mat_rail = make_pbr_mat("SteelRail", (0.52, 0.58, 0.66), metallic=0.92, roughness=0.26)
mat_cabin_frame = make_pbr_mat("CabinTitanium", (0.20, 0.24, 0.30), metallic=0.88, roughness=0.28)
mat_cabin_panel = make_pbr_mat("CabinBrushed", (0.68, 0.72, 0.78), metallic=0.82, roughness=0.24)
mat_glass_glow = make_pbr_mat(
    "CabinWarmLight", (0.95, 0.90, 0.80), metallic=0.0, roughness=0.12, emission=(1.0, 0.88, 0.65), emission_strength=2.8
)
mat_cable = make_pbr_mat("BraidedCable", (0.72, 0.78, 0.86), metallic=0.95, roughness=0.22)
mat_cable_glow = make_pbr_mat(
    "CableHighlight", (0.22, 0.78, 1.0), metallic=0.6, roughness=0.2, emission=(0.15, 0.75, 1.0), emission_strength=4.5
)
mat_brake_red = make_pbr_mat(
    "OtisBrakeRed", (0.86, 0.12, 0.16), metallic=0.55, roughness=0.24, emission=(0.95, 0.12, 0.15), emission_strength=0.4
)
mat_emerald = make_pbr_mat(
    "SafeEmerald", (0.10, 0.85, 0.52), metallic=0.25, roughness=0.2, emission=(0.10, 0.90, 0.55), emission_strength=0.0
)
mat_spark = make_pbr_mat(
    "SparkGlow", (1.0, 0.75, 0.25), metallic=0.0, roughness=0.1, emission=(1.0, 0.65, 0.15), emission_strength=0.0
)


def add_box(name, loc, scale, mat, parent=None, bevel=0.02):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
    obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj


def add_cyl(name, loc, radius, depth, mat, parent=None, rot=(0, 0, 0), verts=24):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj


# ---------- 1. Architectural Shaft Cutaway + Guide Rails ----------
add_box("ShaftBackWall", (0, 2.35, 0.0), (5.8, 0.35, 22.0), mat_concrete, bevel=0.0)
# Horizontal floor slab ribs along shaft for strong motion/depth parallax
for z_rib in range(-8, 12, 2):
    add_box(f"ShaftRib_{z_rib}", (0, 2.05, float(z_rib)), (5.6, 0.35, 0.16), mat_cabin_frame, bevel=0.01)
    # Subtle side LED strip markers for speed sense
    add_box(f"RailBracketL_{z_rib}", (-1.92, 0.45, float(z_rib)), (0.35, 0.9, 0.12), mat_cabin_frame, bevel=0.01)
    add_box(f"RailBracketR_{z_rib}", (1.92, 0.45, float(z_rib)), (0.35, 0.9, 0.12), mat_cabin_frame, bevel=0.01)

# Twin vertical steel T-guide rails on left & right of cabin
add_box("GuideRail_L", (-1.78, 0.0, 0.0), (0.14, 0.22, 22.0), mat_rail, bevel=0.01)
add_box("GuideRail_R", (1.78, 0.0, 0.0), (0.14, 0.22, 22.0), mat_rail, bevel=0.01)

# Top hoist pulley sheave wheel
sheave = add_cyl("HoistSheave", (0.0, 0.0, 6.2), 1.05, 0.55, mat_rail, rot=(0.0, math.pi * 0.5, 0.0), verts=36)
add_cyl("SheaveAxle", (0.0, 0.0, 6.2), 0.28, 1.35, mat_cabin_frame, parent=sheave, rot=(0.0, 0.0, 0.0), verts=20)

# ---------- 2. Hero Elevator Cabin Assembly ----------
cabin_root = bpy.data.objects.new("CabinRoot", None)
scene.collection.objects.link(cabin_root)
cabin_root.location = (0.0, 0.0, 0.0)

# Structural steel chassis sling (top crosshead beam + side stiles + bottom safety plank)
add_box("TopCrosshead", (0.0, 0.0, 1.82), (3.35, 0.42, 0.26), mat_cabin_frame, parent=cabin_root, bevel=0.02)
add_box("BottomPlank", (0.0, 0.0, -1.72), (3.42, 0.54, 0.30), mat_cabin_frame, parent=cabin_root, bevel=0.02)
add_box("SideStile_L", (-1.56, 0.0, 0.05), (0.16, 0.30, 3.55), mat_cabin_frame, parent=cabin_root, bevel=0.015)
add_box("SideStile_R", (1.56, 0.0, 0.05), (0.16, 0.30, 3.55), mat_cabin_frame, parent=cabin_root, bevel=0.015)

# Cutaway brushed-aluminum elevator box (open front so interior glows crisply!)
add_box("CabinFloor", (0.0, 0.12, -1.48), (2.82, 2.2, 0.14), mat_cabin_panel, parent=cabin_root, bevel=0.02)
add_box("CabinRoof", (0.0, 0.12, 1.56), (2.82, 2.2, 0.14), mat_cabin_panel, parent=cabin_root, bevel=0.02)
add_box("CabinBack", (0.0, 1.16, 0.04), (2.82, 0.12, 3.04), mat_cabin_panel, parent=cabin_root, bevel=0.02)
add_box("CabinSide_L", (-1.36, 0.12, 0.04), (0.12, 2.2, 3.04), mat_cabin_panel, parent=cabin_root, bevel=0.02)
add_box("CabinSide_R", (1.36, 0.12, 0.04), (0.12, 2.2, 3.04), mat_cabin_panel, parent=cabin_root, bevel=0.02)
# Warm luminous interior ceiling strip + handrail
add_box("CabinCeilingLight", (0.0, 0.10, 1.46), (2.2, 1.4, 0.05), mat_glass_glow, parent=cabin_root, bevel=0.005)
add_box("CabinHandrail", (0.0, 0.98, -0.35), (2.3, 0.06, 0.07), mat_rail, parent=cabin_root, bevel=0.01)
# Status beacon strip on top crosshead (turns emerald in Outro!)
status_strip = add_box("StatusStrip", (0.0, -0.23, 1.82), (2.2, 0.04, 0.08), mat_emerald, parent=cabin_root, bevel=0.005)

# ---------- 3. Articulated Otis Safety Wedge Brake Clamps (Under Cabin!) ----------
brake_L = add_box("OtisBrake_L", (-1.36, -0.22, -1.72), (0.48, 0.72, 0.46), mat_brake_red, parent=cabin_root, bevel=0.03)
brake_R = add_box("OtisBrake_R", (1.36, -0.22, -1.72), (0.48, 0.72, 0.46), mat_brake_red, parent=cabin_root, bevel=0.03)

# Spark glow spheres positioned at rail contact points (flare on exact brake_lock millisecond!)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.14, location=(-1.68, -0.08, -1.72))
spark_L = bpy.context.active_object
spark_L.name = "Spark_L"
spark_L.data.materials.append(mat_spark)
spark_L.parent = cabin_root

bpy.ops.mesh.primitive_uv_sphere_add(radius=0.14, location=(1.68, -0.08, -1.72))
spark_R = bpy.context.active_object
spark_R.name = "Spark_R"
spark_R.data.materials.append(mat_spark)
spark_R.parent = cabin_root

# ---------- 4. Eight Steel Suspension Cables + Highlight Rings ----------
cables = []
cable_rings = []
for idx in range(8):
    cx = lerp(-0.98, 0.98, idx / 7.0)
    cab = add_cyl(f"SteelCable_{idx+1}", (cx, 0.0, 4.15), 0.036, 4.6, mat_cable, verts=14)
    cables.append((cab, cx))
    ring = add_cyl(f"CableRing_{idx+1}", (cx, 0.0, 2.3), 0.072, 0.14, mat_cable_glow, verts=16)
    cable_rings.append(ring)

# Export hero cabin + brakes as reusable `.glb` for Archetype A if requested!
if EXPORT_GLB:
    out_glb_p = Path(EXPORT_GLB)
    out_glb_p.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in list(scene.objects):
        if obj.parent == cabin_root or obj == cabin_root or obj.name.startswith("OtisBrake"):
            obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(out_glb_p), use_selection=True, export_format="GLB")
    print(f"[blender_elevator] Exported hero GLB -> {out_glb_p}")

# ---------- 5. 3-Point Dramatic Rim Lighting ----------
def add_area_light(name, loc, target, energy, size, color):
    ldata = bpy.data.lights.new(name, type="AREA")
    ldata.energy = energy
    ldata.size = size
    ldata.color = color
    lobj = bpy.data.objects.new(name, ldata)
    scene.collection.objects.link(lobj)
    lobj.location = loc
    direction = Vector(target) - Vector(loc)
    lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return lobj


key_light = add_area_light("KeyLight", (4.8, -6.5, 4.2), (0, 0, 0.4), 520.0, 3.2, (0.94, 0.97, 1.0))
rim_light = add_area_light("CyanRim", (-5.0, -2.5, 3.5), (0, 0, 1.0), 460.0, 2.6, (0.22, 0.72, 1.0))
brake_light = add_area_light("BrakeFill", (0.0, -5.0, -2.6), (0, 0, -1.7), 95.0, 2.2, (1.0, 0.34, 0.22))

# ---------- 6. Camera Rig ----------
cam_data = bpy.data.cameras.new("HeroCam")
cam_data.lens = 38.0
cam_obj = bpy.data.objects.new("HeroCam", cam_data)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj


def pose_scene_at(t: float) -> None:
    """Pure deterministic pose at time t (seconds) driven by timeline.json beats & keywords."""
    # Cabin vertical kinematics: smooth ascent -> snap drop -> hard lock!
    if t < T_SNAP:
        cabin_z = 0.25 * math.sin(t * 1.1)
    elif t < T_LOCK:
        p_fall = clamp01((t - T_SNAP) / max(0.15, T_LOCK - T_SNAP))
        cabin_z = 0.25 * math.sin(T_SNAP * 1.1) - 1.55 * (p_fall * p_fall)
    else:
        dt_lock = t - T_LOCK
        # Sharp mechanical damped bounce on clamp lock
        rebound = 0.14 * math.exp(-dt_lock * 14.0) * math.sin(dt_lock * 48.0)
        cabin_z = 0.25 * math.sin(T_SNAP * 1.1) - 1.55 + rebound
        # Gentle glide back up in final 1.2s for seamless loop feel
        if t > TOTAL_DUR - 1.2:
            p_loop = smoothstep(TOTAL_DUR - 1.2, TOTAL_DUR, t)
            cabin_z = lerp(cabin_z, 0.0, p_loop)

    cabin_root.location.z = cabin_z

    # Hoist sheave rotates smoothly until snap
    sheave_t = min(t, T_SNAP)
    sheave.rotation_euler = (sheave_t * 1.3, math.pi * 0.5, 0.0)

    # 8 steel cables: taut until snap, then whip/recoil upward dramatically!
    snap_p = smoothstep(T_SNAP, T_SNAP + 0.42, t)
    for idx, (cab, cx) in enumerate(cables):
        if snap_p <= 0.001:
            cab.location = (cx, 0.0, cabin_z + 4.15)
            cab.scale = (1.0, 1.0, 1.0)
            cab.rotation_euler = (0.0, 0.0, 0.0)
        else:
            recoil = snap_p * (2.6 + 0.35 * ((idx % 3) - 1))
            sway = math.sin(t * 18.0 + idx * 1.1) * 0.16 * snap_p * math.exp(-(t - T_SNAP) * 1.2)
            cab.location = (cx + sway, -0.15 * snap_p, cabin_z + 4.15 + recoil)
            cab.rotation_euler = (0.08 * snap_p, sway * 1.8, 0.0)
            cab.scale = (1.0, 1.0, lerp(1.0, 0.65, snap_p))

        # Highlight ring glides up cables during Beat 2 ("8 kabel baja")
        ring = cable_rings[idx]
        if T_MECH_START <= t <= T_MECH_END:
            ring_p = clamp01((t - T_MECH_START - idx * 0.14) / 1.4)
            ring.scale = (1.0, 1.0, 1.0) if ring_p > 0.01 else (0.001, 0.001, 0.001)
            ring.location = (cx, 0.0, cabin_z + 2.0 + ring_p * 3.2)
        else:
            ring.scale = (0.001, 0.001, 0.001)

    # Otis red wedge brake calipers SLAM outward onto steel guide rails at T_LOCK!
    lock_p = smoothstep(T_LOCK - 0.04, T_LOCK + 0.07, t)
    jaw_x = lerp(1.36, 1.62, lock_p)
    brake_L.location.x = -jaw_x
    brake_R.location.x = jaw_x

    # Spark flash + brake fill intensity at exact lock impact
    spark_env = math.exp(-abs(t - (T_LOCK + 0.05)) * 18.0) if t >= T_LOCK - 0.02 else 0.0
    spark_bsdf = mat_spark.node_tree.nodes.get("Principled BSDF")
    spark_bsdf.inputs["Emission Strength"].default_value = 14.0 * spark_env
    s_sc = 0.001 + 1.35 * spark_env
    spark_L.scale = (s_sc, s_sc, s_sc)
    spark_R.scale = (s_sc, s_sc, s_sc)
    brake_light.data.energy = 95.0 + 185.0 * spark_env + 90.0 * lock_p

    # Emerald safety glow in Outro
    outro_p = smoothstep(T_OUTRO_START, T_OUTRO_START + 0.5, t)
    em_bsdf = mat_emerald.node_tree.nodes.get("Principled BSDF")
    em_bsdf.inputs["Emission Strength"].default_value = 9.0 * outro_p

    # Camera choreography across the 4 viral beats
    p1 = smoothstep(0.0, T_HOOK_END, t)
    p2 = smoothstep(T_MECH_START, T_MECH_END, t)
    p3 = smoothstep(T_BRAKE_START, T_OUTRO_START, t)
    p4 = smoothstep(T_OUTRO_START, TOTAL_DUR, t)

    # Key camera positions & look targets (vertical 9:16 framing keeping rails & brakes inside safe core)
    pos_hook = lerp_vec((1.8, -10.8, 1.3), (0.35, -9.6, 0.7), p1)
    tgt_hook = Vector((0.0, 0.0, cabin_z + 0.3))

    pos_mech = lerp_vec((0.35, -9.6, 0.7), (-1.2, -7.2, 3.2), smoothstep(0.0, 0.55, p2))
    tgt_mech = Vector((0.0, 0.0, cabin_z + 2.5))

    pos_brake = lerp_vec((-1.2, -7.2, 3.2), (0.75, -8.8, cabin_z - 1.15), smoothstep(0.0, 0.45, p3))
    tgt_brake = Vector((0.0, 0.0, cabin_z - 1.35))

    pos_outro = lerp_vec((0.75, -8.8, cabin_z - 1.15), (1.7, -10.6, 0.9), p4)
    tgt_outro = Vector((0.0, 0.0, cabin_z + 0.2))

    # Blend smoothly across beat boundaries
    w2 = smoothstep(T_MECH_START - 0.15, T_MECH_START + 0.45, t)
    w3 = smoothstep(T_BRAKE_START - 0.15, T_BRAKE_START + 0.45, t)
    w4 = smoothstep(T_OUTRO_START - 0.15, T_OUTRO_START + 0.55, t)

    cam_pos = lerp_vec(pos_hook, pos_mech, w2)
    cam_pos = lerp_vec(cam_pos, pos_brake, w3)
    cam_pos = lerp_vec(cam_pos, pos_outro, w4)

    cam_tgt = lerp_vec(tgt_hook, tgt_mech, w2)
    cam_tgt = lerp_vec(cam_tgt, tgt_brake, w3)
    cam_tgt = lerp_vec(cam_tgt, tgt_outro, w4)

    # Deterministic handheld breathing + damped impact recoil on cable snap & brake lock
    adj_loc, adj_tgt, _roll = blender_camera_fx.apply_camera_physics(
        (cam_pos.x, cam_pos.y, cam_pos.z),
        (cam_tgt.x, cam_tgt.y, cam_tgt.z),
        t,
        handheld=0.22,
        impacts=(T_SNAP, T_LOCK),
        recoil_strength=0.14,
    )
    cam_pos = Vector(adj_loc)
    cam_tgt = Vector(adj_tgt)

    cam_obj.location = cam_pos
    cam_obj.rotation_euler = (cam_tgt - cam_pos).to_track_quat("-Z", "Y").to_euler()


FRAMES_DIR.mkdir(parents=True, exist_ok=True)
if STILL_TIMES:
    for idx, t_val in enumerate(STILL_TIMES):
        pose_scene_at(float(t_val))
        scene.render.filepath = str(FRAMES_DIR / f"still_{idx:02d}_{float(t_val):.2f}s.png")
        bpy.ops.render.render(write_still=True)
    print(f"[blender_elevator] Rendered {len(STILL_TIMES)} stills -> {FRAMES_DIR}")
else:
    total_frames = max(1, int(round(TOTAL_DUR * FPS)))
    for f in range(total_frames):
        t_val = f / float(FPS)
        pose_scene_at(t_val)
        scene.render.filepath = str(FRAMES_DIR / f"frame_{f:05d}.png")
        bpy.ops.render.render(write_still=True)
        if (f + 1) % 30 == 0 or (f + 1) == total_frames:
            print(f"[blender_elevator] Frame {f + 1}/{total_frames}", flush=True)

sys.stdout.flush()
sys.stderr.flush()
os._exit(0)
