#!/usr/bin/env python3
"""Asynchronous Wayland Vulkan/HIP VIEW_3D interop and descriptor-FD stress probe."""
import argparse
import json
import os
import sys
from pathlib import Path

import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
parser = argparse.ArgumentParser()
parser.add_argument("--output", required=True)
parser.add_argument("--json", required=True)
parser.add_argument("--cycles", "--cycles-count", dest="cycles", type=int, default=5)
args = parser.parse_args(argv)

bpy.context.preferences.view.show_splash = False
cp = bpy.context.preferences.addons["cycles"].preferences
cp.compute_device_type = "HIP"
if hasattr(cp, "refresh_devices"):
    cp.refresh_devices()
hip = [d for d in cp.devices if d.type == "HIP"]
if not hip:
    raise RuntimeError("No HIP device found")
for device in cp.devices:
    device.use = device.type == "HIP"

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "GPU"
scene.cycles.preview_samples = 16
scene.cycles.use_preview_denoising = True
scene.cycles.preview_denoising_use_gpu = True
scene.cycles.preview_denoising_input_passes = 'RGB_ALBEDO_NORMAL'
scene.cycles.use_adaptive_sampling = False
scene.cycles.seed = 17
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
world = scene.world or bpy.data.worlds.new("InteropWorld")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.025, 0.035, 0.06, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.7

def material(name, color, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = 0.28
    return mat

bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, 0))
floor = bpy.context.object
floor.data.materials.append(material("Floor", (.34, .36, .4)))
for x, color, radius in [(-1.25, (.9, .06, .04), .88), (1.25, (.04, .2, .95), .88)]:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=radius, location=(x, 0, radius))
    obj = bpy.context.object
    bpy.ops.object.shade_smooth()
    obj.data.materials.append(material("Sphere" + str(x), color, .7 if x > 0 else .05))
bpy.ops.object.light_add(type="AREA", location=(1.5, -2.8, 4.5))
light = bpy.context.object
light.data.energy = 700
light.data.shape = "DISK"
light.data.size = 3
bpy.ops.object.camera_add(location=(0, -6.4, 2.1))
cam = bpy.context.object
scene.camera = cam
cam.rotation_euler = (1.32, 0.0, 0.0)

for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        space = area.spaces.active
        space.overlay.show_overlays = False
        space.show_gizmo = False
        space.show_region_ui = False
        space.show_region_toolbar = False
        space.region_3d.view_perspective = "CAMERA"

report = {
    "cycles": args.cycles,
    "hip_devices": [d.name for d in hip],
    "baseline_fd_count": None,
    "iterations": [],
    "final_fd_count": None,
    "distinct_area_sizes": [],
    "maximized": False,
}

def fd_count():
    try:
        return len(os.listdir("/proc/self/fd"))
    except OSError:
        return -1

def view_area():
    win = bpy.context.window_manager.windows[0]
    return win, next((a for a in win.screen.areas if a.type == "VIEW_3D"), None)

def timer_step():
    win, area = view_area()
    if area is None:
        raise RuntimeError("No VIEW_3D area")
    space = area.spaces.active
    state = report.get("state", "START_WARMUP")
    if state == "START_WARMUP":
        space.shading.type = "RENDERED"
        report["state"] = "RECORD_BASELINE"
        return 3.5
    if state == "RECORD_BASELINE":
        report["baseline_fd_count"] = fd_count()
        space.shading.type = "SOLID"
        report["cycle"] = 0
        report["state"] = "CYCLE_TO_RENDERED"
        return 0.6
    if state == "CYCLE_TO_RENDERED":
        cycle = report["cycle"]
        if cycle % 2 == 1:
            space.show_region_ui = not bool(space.show_region_ui)
            space.show_region_toolbar = not bool(space.show_region_toolbar)
            space.region_3d.view_distance = 5.2 + (0.35 if cycle % 4 else -0.35)
        # Toggle the actual VIEW_3D area once on every transition. This alternates
        # normal and maximized sizes and forces the Vulkan/HIP buffer re-import path.
        try:
            with bpy.context.temp_override(window=win, screen=win.screen, area=area):
                bpy.ops.screen.screen_full_area()
            report["maximized"] = not report["maximized"]
        except Exception:
            pass
        space.shading.type = "RENDERED"
        report["state"] = "CYCLE_RECORD"
        return 2.0
    if state == "CYCLE_RECORD":
        cycle = report["cycle"]
        region = next((r for r in area.regions if r.type == "WINDOW"), None)
        item = {
            "cycle": cycle + 1,
            "fd_count": fd_count(),
            "window": [win.width, win.height],
            "area": [area.width, area.height],
            "region": [region.width, region.height] if region else [0, 0],
            "ui_region": bool(space.show_region_ui),
            "toolbar_region": bool(space.show_region_toolbar),
            "samples": scene.cycles.preview_samples,
        }
        report["iterations"].append(item)
        size = [item["area"][0], item["area"][1]]
        if size not in report["distinct_area_sizes"]:
            report["distinct_area_sizes"].append(size)
        if cycle + 1 < args.cycles:
            space.shading.type = "SOLID"
            report["cycle"] = cycle + 1
            report["state"] = "CYCLE_TO_RENDERED"
            return 0.6
        space.show_region_ui = False
        space.show_region_toolbar = False
        space.region_3d.view_perspective = "CAMERA"
        if report.get("maximized"):
            try:
                with bpy.context.temp_override(window=win, screen=win.screen, area=area):
                    bpy.ops.screen.screen_full_area()
                report["maximized"] = False
            except Exception:
                pass
        report["state"] = "SCREENSHOT"
        return 1.0
    if state == "SCREENSHOT":
        with bpy.context.temp_override(window=win, screen=win.screen, area=area):
            bpy.ops.screen.screenshot_area(filepath=args.output)
        report["final_fd_count"] = fd_count()
        report["fd_delta_after_warmup"] = report["final_fd_count"] - report["baseline_fd_count"]
        report.pop("state", None)
        Path(args.json).write_text(json.dumps(report, indent=2), encoding="utf-8")
        print("[interop-stress] " + json.dumps(report), flush=True)
        bpy.ops.wm.quit_blender()
        return None
    raise RuntimeError("Unknown interop stress state " + state)

bpy.app.timers.register(timer_step, first_interval=0.2)
