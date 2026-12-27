"""Scene 5: Deterministic CPU-vs-GPU correctness suite covering diverse Cycles features."""

import json
import math
import sys
from pathlib import Path
import numpy as np
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import parse_scene_args, reset_scene, configure_backend, render_and_record, set_bsdf_input

args = parse_scene_args()
scene = reset_scene()

# World
world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.04, 0.04, 0.05, 1.0)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.7

# Base floor (with shadow catcher patch separately)
bpy.ops.mesh.primitive_plane_add(size=12.0, location=(0, 0, 0))
floor = bpy.context.active_object
mf = bpy.data.materials.new("Floor")
mf.use_nodes = True
mf.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.42, 0.42, 0.44, 1.0)
mf.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
floor.data.materials.append(mf)

# Row 1 (bottom, z=0.65): diffuse RGB patches
for i, (name, col) in enumerate([("DiffR", (0.85, 0.08, 0.08)), ("DiffG", (0.08, 0.8, 0.12)), ("DiffB", (0.1, 0.25, 0.9))]):
    bpy.ops.mesh.primitive_cube_add(size=0.95, location=((i - 2.0) * 1.4, 0.0, 0.48))
    obj = bpy.context.active_object
    obj.name = name
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*col, 1.0)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
    obj.data.materials.append(m)

# Glossy metal
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.52, location=(1.4, 0.0, 0.52))
o = bpy.context.active_object
bpy.ops.object.shade_smooth()
m = bpy.data.materials.new("GlossMetal")
m.use_nodes = True
b = m.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (0.95, 0.85, 0.65, 1.0)
b.inputs["Metallic"].default_value = 1.0
b.inputs["Roughness"].default_value = 0.08
o.data.materials.append(m)

# Glass sphere
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.52, location=(2.8, 0.0, 0.52))
o = bpy.context.active_object
bpy.ops.object.shade_smooth()
m = bpy.data.materials.new("Glass")
m.use_nodes = True
b = m.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (0.95, 0.98, 1.0, 1.0)
b.inputs["Roughness"].default_value = 0.03
b.inputs["IOR"].default_value = 1.5
set_bsdf_input(b, ["Transmission Weight", "Transmission"], 1.0)
o.data.materials.append(m)

# Row 2 (top, z=2.0)
# Emissive panel
bpy.ops.mesh.primitive_plane_add(size=1.0, location=(-2.8, 0.5, 2.0), rotation=(math.pi / 2, 0.0, 0.0))
o = bpy.context.active_object
m = bpy.data.materials.new("Emissive")
m.use_nodes = True
b = m.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (1.0, 0.9, 0.6, 1.0)
set_bsdf_input(b, ["Emission Color", "Emission"], (1.0, 0.72, 0.25, 1.0))
set_bsdf_input(b, ["Emission Strength"], 6.0)
o.data.materials.append(m)

# Alpha-cutout checkerboard plane
img_alpha = bpy.data.images.new("AlphaChecker", width=64, height=64, alpha=True)
arr = np.zeros((64, 64, 4), dtype=np.float32)
yy, xx = np.mgrid[0:64, 0:64]
mask = ((xx // 16 + yy // 16) % 2) == 0
arr[mask] = (0.15, 0.9, 0.85, 1.0)
arr[~mask] = (0.0, 0.0, 0.0, 0.0)
img_alpha.pixels.foreach_set(arr.ravel())
img_alpha.pack()
bpy.ops.mesh.primitive_plane_add(size=1.05, location=(-1.4, 0.5, 2.0), rotation=(math.pi / 2, 0.0, 0.0))
o = bpy.context.active_object
m = bpy.data.materials.new("AlphaTex")
m.use_nodes = True
nt = m.node_tree
tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = img_alpha
nt.links.new(tex.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
nt.links.new(tex.outputs["Alpha"], nt.nodes["Principled BSDF"].inputs["Alpha"])
o.data.materials.append(m)

# Bump/normal sphere
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.52, location=(0.0, 0.5, 2.0))
o = bpy.context.active_object
bpy.ops.object.shade_smooth()
m = bpy.data.materials.new("BumpSphere")
m.use_nodes = True
nt = m.node_tree
b = nt.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (0.78, 0.72, 0.62, 1.0)
ns = nt.nodes.new("ShaderNodeTexNoise")
ns.inputs["Scale"].default_value = 12.0
bm = nt.nodes.new("ShaderNodeBump")
bm.inputs["Strength"].default_value = 0.55
nt.links.new(ns.outputs["Fac"], bm.inputs["Height"])
nt.links.new(bm.outputs["Normal"], b.inputs["Normal"])
o.data.materials.append(m)

# Volumetric scattering cube
bpy.ops.mesh.primitive_cube_add(size=1.05, location=(1.4, 0.5, 2.0))
o = bpy.context.active_object
m = bpy.data.materials.new("VolumeCube")
m.use_nodes = True
nt = m.node_tree
nt.nodes.clear()
out = nt.nodes.new("ShaderNodeOutputMaterial")
vs = nt.nodes.new("ShaderNodeVolumeScatter")
vs.inputs["Color"].default_value = (0.85, 0.9, 1.0, 1.0)
vs.inputs["Density"].default_value = 1.6
vs.inputs["Anisotropy"].default_value = 0.2
nt.links.new(vs.outputs["Volume"], out.inputs["Volume"])
o.data.materials.append(m)

# True Cycles hair/curves primitive object (tests native Cycles curve intersection kernels)
if hasattr(bpy.data, "hair_curves"):
    hc = bpy.data.hair_curves.new("TestHairCurves")
    num_strands = 36
    pts_per_strand = 6
    hc.add_curves([pts_per_strand] * num_strands)
    positions = []
    radii = []
    for k in range(num_strands):
        ox = (k % 6 - 2.5) * 0.16
        oy = (k // 6 - 2.5) * 0.16
        for j in range(pts_per_strand):
            t = j / (pts_per_strand - 1)
            positions.extend([ox + 0.06 * math.sin(t * math.pi + k * 0.5), oy, -0.45 + t * 0.95])
            radii.append(0.025 * (1.0 - 0.65 * t))
    hc.points.foreach_set("position", positions)
    if "radius" in hc.attributes:
        hc.attributes["radius"].data.foreach_set("value", radii)
    curve_obj = bpy.data.objects.new("HairCurves", hc)
    curve_obj.location = (2.8, 0.5, 2.0)
    bpy.context.collection.objects.link(curve_obj)
    m_hair = bpy.data.materials.new("HairMat")
    m_hair.use_nodes = True
    m_hair.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.65, 0.35, 0.14, 1.0)
    curve_obj.data.materials.append(m_hair)
else:
    curve_data = bpy.data.curves.new("TestStrands", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.025
    curve_data.bevel_resolution = 2
    for k in range(12):
        spline = curve_data.splines.new("POLY")
        spline.points.add(5)
        ox = (k % 4 - 1.5) * 0.22
        oy = (k // 4 - 1.0) * 0.22
        for j in range(6):
            t = j / 5.0
            spline.points[j].co = (ox + 0.08 * math.sin(t * math.pi + k), oy, -0.45 + t * 0.95, 1.0)
    curve_obj = bpy.data.objects.new("HairCurves", curve_data)
    curve_obj.location = (2.8, 0.5, 2.0)
    bpy.context.collection.objects.link(curve_obj)
    m_hair = bpy.data.materials.new("HairMat")
    m_hair.use_nodes = True
    m_hair.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.65, 0.35, 0.14, 1.0)
    curve_obj.data.materials.append(m_hair)

# Shadow catcher patch on right front
bpy.ops.mesh.primitive_plane_add(size=1.2, location=(0.0, -1.6, 0.02))
sc_obj = bpy.context.active_object
sc_obj.name = "ShadowCatcher"
sc_obj.is_shadow_catcher = True

# Main area light
bpy.ops.object.light_add(type="AREA", location=(1.5, -5.0, 5.2), rotation=(0.8, 0.0, 0.25))
l = bpy.context.active_object
l.data.energy = 750.0
l.data.size = 2.5

# Orthographic camera so regions map cleanly and deterministically
bpy.ops.object.camera_add(location=(0.0, -7.0, 1.35), rotation=(math.pi / 2, 0.0, 0.0))
cam = bpy.context.active_object
cam.data.type = "ORTHO"
cam.data.ortho_scale = 7.4
scene.camera = cam

# Save normalized image regions [x0, y0, x1, y1] (top-down image coords) for per-feature comparison
regions = {
    "emissive": [0.04, 0.24, 0.20, 0.45],
    "alpha_cutout": [0.22, 0.24, 0.38, 0.45],
    "bump_sphere": [0.42, 0.24, 0.58, 0.45],
    "volume_cube": [0.60, 0.24, 0.78, 0.45],
    "curves_hair": [0.80, 0.24, 0.96, 0.45],
    "diffuse_rgb": [0.04, 0.52, 0.58, 0.76],
    "glossy_metal": [0.60, 0.52, 0.78, 0.76],
    "glass_sphere": [0.80, 0.52, 0.96, 0.76],
}
regions_path = Path(args.output).with_suffix(".regions.json")
regions_path.write_text(json.dumps(regions, indent=2), encoding="utf-8")

info = configure_backend(scene, args.backend, args.samples, args.res)
render_and_record(scene, args, info, {"scene": "scene5_correctness_suite", "regions_path": str(regions_path)})
