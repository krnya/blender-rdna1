#!/usr/bin/env python3
"""Deterministic Cycles render followed by compositor OIDN denoising."""
import argparse, json, sys, time
from pathlib import Path
import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
p = argparse.ArgumentParser()
p.add_argument("--comp-device", choices=("GPU", "CPU"), required=True)
p.add_argument("--denoise-device", choices=("GPU", "CPU", "AUTO"), required=True)
p.add_argument("--res", type=int, default=1024)
p.add_argument("--samples", type=int, default=16)
p.add_argument("--output", required=True)
p.add_argument("--meta", required=True)
a = p.parse_args(argv)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.render.resolution_x = scene.render.resolution_y = a.res
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = a.output
scene.cycles.samples = a.samples
scene.cycles.seed = 123
scene.cycles.use_denoising = False
scene.view_layers[0].cycles.denoising_store_passes = True

prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "HIP"
if hasattr(prefs, "refresh_devices"):
    prefs.refresh_devices()
for d in prefs.devices:
    d.use = d.type == "HIP"
scene.cycles.device = "GPU"

def mat(name, color, metallic=0.0):
    m = bpy.data.materials.new(name); m.diffuse_color = (*color, 1); m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic; b.inputs["Roughness"].default_value = 0.3
    return m

bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0))
bpy.context.object.data.materials.append(mat("Floor", (0.25, 0.28, 0.32)))
for x, y, c, metal in [(-1.4, 0.2, (0.85, 0.08, 0.04), 0.05), (1.1, 0.3, (0.04, 0.2, 0.9), 0.8), (0, 1.5, (0.08, 0.75, 0.25), 0.2)]:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.8, location=(x, y, 0.8))
    bpy.ops.object.shade_smooth(); bpy.context.object.data.materials.append(mat("Sphere", c, metal))
bpy.ops.object.light_add(type="AREA", location=(-1.5, -3.0, 4.5))
bpy.context.object.data.energy = 900; bpy.context.object.data.shape = "DISK"; bpy.context.object.data.size = 3.5
bpy.ops.object.camera_add(location=(0, -6.5, 2.4))
cam = bpy.context.object; scene.camera = cam; cam.rotation_euler = (1.36, 0, 0); cam.data.lens = 48

ng = bpy.data.node_groups.new("CompTest", "CompositorNodeTree")
ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
rl = ng.nodes.new("CompositorNodeRLayers")
dn = ng.nodes.new("CompositorNodeDenoise")
if "Prefilter" in dn.inputs: dn.inputs["Prefilter"].default_value = "Accurate"
gl = ng.nodes.new("CompositorNodeGlare")
if "Type" in gl.inputs: gl.inputs["Type"].default_value = "Fog Glow"
if "Quality" in gl.inputs: gl.inputs["Quality"].default_value = "High"
if "Threshold" in gl.inputs: gl.inputs["Threshold"].default_value = 1.2
if "Size" in gl.inputs: gl.inputs["Size"].default_value = 6
out = ng.nodes.new("NodeGroupOutput")
for src, dst in (("Image", "Image"), ("Denoising Albedo", "Albedo"), ("Denoising Normal", "Normal")):
    assert src in rl.outputs and dst in dn.inputs, f"Missing compositor socket: {src} -> {dst}"
    ng.links.new(rl.outputs[src], dn.inputs[dst])
ng.links.new(dn.outputs["Image"], gl.inputs["Image"]); ng.links.new(gl.outputs["Image"], out.inputs["Image"])
scene.compositing_node_group = ng
scene.render.compositor_device = a.comp_device
scene.render.compositor_denoise_device = a.denoise_device

t0 = time.monotonic(); bpy.ops.render.render(write_still=True); elapsed = time.monotonic() - t0
meta = {"scene": "compositor_oidn", "compositor_device": a.comp_device, "denoise_device": a.denoise_device,
        "resolution": a.res, "samples": a.samples, "wall_time_s": elapsed,
        "cycles_device": scene.cycles.device, "devices": [{"name": d.name, "type": d.type, "use": d.use} for d in prefs.devices]}
Path(a.meta).write_text(json.dumps(meta, indent=2), encoding="utf-8")
