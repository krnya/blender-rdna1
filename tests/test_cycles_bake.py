"""Deterministic Cycles combined bake used by the Cycle 6 acceptance suite."""
import argparse
import json
import sys
import time
from pathlib import Path
import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
ap = argparse.ArgumentParser()
ap.add_argument("--backend", choices=("cpu", "hip"), required=True)
ap.add_argument("--res", type=int, default=512)
ap.add_argument("--samples", type=int, default=32)
ap.add_argument("--output", required=True)
ap.add_argument("--meta", required=True)
args = ap.parse_args(argv)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = args.samples
scene.cycles.seed = 42
scene.cycles.use_animated_seed = False
scene.cycles.use_adaptive_sampling = False
scene.cycles.use_denoising = False

devices_seen = []
prefs = bpy.context.preferences.addons["cycles"].preferences
if args.backend == "hip":
    prefs.compute_device_type = "HIP"
    if hasattr(prefs, "refresh_devices"):
        prefs.refresh_devices()
    else:
        prefs.get_devices()
    hip_enabled = 0
    for d in prefs.devices:
        is_hip = d.type == "HIP"
        d.use = is_hip
        devices_seen.append({"name": d.name, "type": d.type, "id": d.id, "use": d.use})
        if is_hip:
            hip_enabled += 1
    if hip_enabled < 1:
        raise RuntimeError("No HIP device available for Cycles bake")
    scene.cycles.device = "GPU"
else:
    prefs.compute_device_type = "NONE"
    if hasattr(prefs, "refresh_devices"):
        prefs.refresh_devices()
    else:
        prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == "CPU"
        devices_seen.append({"name": d.name, "type": d.type, "id": d.id, "use": d.use})
    scene.cycles.device = "CPU"

bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1.0, location=(0, 0, 1))
obj = bpy.context.active_object
obj.name = "BakeSphere"
bpy.ops.object.shade_smooth()

mat = bpy.data.materials.new("BakeMat")
mat.use_nodes = True
nt = mat.node_tree
bsdf = nt.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.7, 0.25, 0.1, 1.0)
bsdf.inputs["Roughness"].default_value = 0.35

img = bpy.data.images.new("BakeTarget", width=args.res, height=args.res)
tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = img
nt.nodes.active = tex
tex.select = True
obj.data.materials.append(mat)

bpy.ops.object.light_add(type="AREA", location=(2, -2, 4))
bpy.context.object.data.energy = 600
bpy.ops.object.select_all(action="DESELECT")
obj.select_set(True)
bpy.context.view_layer.objects.active = obj

scene.render.bake.margin = 16
scene.render.bake.use_clear = True

t0 = time.perf_counter()
bpy.ops.object.bake(type="COMBINED")
wall = time.perf_counter() - t0

img.filepath_raw = args.output
img.file_format = "PNG"
img.save()

Path(args.meta).write_text(
    json.dumps(
        {
            "backend": args.backend,
            "active_device": scene.cycles.device,
            "resolution": args.res,
            "samples": args.samples,
            "seed": 42,
            "wall_time_s": wall,
            "devices_seen": devices_seen,
        },
        indent=2,
    ),
    encoding="utf-8",
)
print(f"[bake] backend={args.backend} device={scene.cycles.device} wall={wall:.4f}s output={args.output}", flush=True)
