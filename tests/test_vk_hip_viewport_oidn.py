"""Unobstructed live Wayland Cycles HIP viewport GPU OIDN verification."""

import argparse
import math
import sys
import bpy

argv = sys.argv
argv = argv[argv.index("--") + 1 :] if "--" in argv else []
p = argparse.ArgumentParser()
p.add_argument("--output", required=True)
args = p.parse_args(argv)

# Hide splash screen and configure HIP-only Cycles
bpy.context.preferences.view.show_splash = False
cp = bpy.context.preferences.addons["cycles"].preferences
cp.compute_device_type = "HIP"
cp.refresh_devices()
hip_count = 0
for d in cp.devices:
    d.use = (d.type == "HIP")
    if d.use:
        hip_count += 1
if hip_count < 1:
    raise RuntimeError("No HIP device found")

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "GPU"
scene.cycles.preview_samples = 16
scene.cycles.use_preview_denoising = True
scene.cycles.preview_denoiser = "OPENIMAGEDENOISE"
scene.cycles.preview_denoising_use_gpu = True
scene.cycles.use_adaptive_sampling = False
scene.cycles.seed = 42

# Clear default objects
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

# World
world = scene.world or bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (0.04, 0.05, 0.08, 1.0)
bg.inputs["Strength"].default_value = 0.8

def make_mat(name, color, roughness=0.25, metallic=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return m

# Floor
bpy.ops.mesh.primitive_plane_add(size=12.0, location=(0.0, 0.0, 0.0))
floor = bpy.context.active_object
floor.data.materials.append(make_mat("Floor", (0.55, 0.56, 0.58), 0.7))

# Bright red diffuse sphere & blue metallic sphere
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.9, location=(-1.25, 0.0, 0.9))
red = bpy.context.active_object
bpy.ops.object.shade_smooth()
red.data.materials.append(make_mat("RedSphere", (0.9, 0.12, 0.08), 0.35))

bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.9, location=(1.25, 0.0, 0.9))
blue = bpy.context.active_object
bpy.ops.object.shade_smooth()
blue.data.materials.append(make_mat("BlueMetal", (0.12, 0.35, 0.95), 0.18, metallic=0.85))

# Bright area light
bpy.ops.object.light_add(type="AREA", location=(1.8, -2.8, 4.2), rotation=(0.75, 0.0, 0.5))
light = bpy.context.active_object
light.data.energy = 600.0
light.data.size = 3.0

# Camera framing both spheres
bpy.ops.object.camera_add(location=(0.0, -6.2, 2.0), rotation=(math.radians(78), 0.0, 0.0))
scene.camera = bpy.context.active_object

# Switch active VIEW_3D to unobstructed RENDERED camera view
for a in bpy.context.screen.areas:
    if a.type == "VIEW_3D":
        sp = a.spaces.active
        sp.shading.type = "RENDERED"
        sp.overlay.show_overlays = False
        sp.show_gizmo = False
        sp.region_3d.view_perspective = "CAMERA"

def finish():
    win = bpy.context.window_manager.windows[0]
    area = next((a for a in win.screen.areas if a.type == "VIEW_3D"), None)
    if area:
        with bpy.context.temp_override(window=win, screen=win.screen, area=area):
            bpy.ops.screen.screenshot_area(filepath=args.output)
    else:
        bpy.ops.screen.screenshot(filepath=args.output)
    print(f"[verify-vp] saved {args.output}")
    bpy.ops.wm.quit_blender()
    return None

bpy.app.timers.register(finish, first_interval=6.0)
