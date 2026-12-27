"""Scene 4: Texture + geometry memory-pressure scene (~1.5 GiB textures + ~1.2M triangles)."""

import math
import sys
from pathlib import Path
import numpy as np
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import parse_scene_args, reset_scene, configure_backend, render_and_record

args = parse_scene_args()
scene = reset_scene()

# World
world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.08, 0.09, 0.12, 1.0)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.8

# Generate 4x float32 4096x4096 (~1.0 GiB uncompressed RGBA32F) + 6x byte 4096x4096 (~384 MiB) textures
TEX_SIZE = 4096
yy = np.linspace(0.0, 1.0, TEX_SIZE, dtype=np.float32)[:, None]
xx = np.linspace(0.0, 1.0, TEX_SIZE, dtype=np.float32)[None, :]

images = []
for idx in range(6):
    img = bpy.data.images.new(f"MemTexByte_{idx}", width=TEX_SIZE, height=TEX_SIZE, alpha=True, float_buffer=False)
    arr = np.empty((TEX_SIZE, TEX_SIZE, 4), dtype=np.float32)
    arr[..., 0] = 0.5 + 0.5 * np.sin((xx * (4 + idx * 3) + yy * (2 + idx)) * 2.0 * math.pi)
    arr[..., 1] = 0.5 + 0.5 * np.cos((yy * (5 + idx * 2) - xx * (1 + idx)) * 2.0 * math.pi)
    arr[..., 2] = (idx / 5.0) * 0.8 + 0.2 * ((xx + yy) * 0.5)
    arr[..., 3] = 1.0
    img.pixels.foreach_set(arr.ravel())
    img.pack()
    images.append(img)
    del arr

for idx in range(4):
    img = bpy.data.images.new(f"MemTexFloat_{idx}", width=TEX_SIZE, height=TEX_SIZE, alpha=True, float_buffer=True)
    arr = np.empty((TEX_SIZE, TEX_SIZE, 4), dtype=np.float32)
    arr[..., 0] = 0.5 + 0.5 * np.sin((xx * (7 + idx * 4)) * 2.0 * math.pi)
    arr[..., 1] = 0.5 + 0.5 * np.cos((yy * (6 + idx * 3)) * 2.0 * math.pi)
    arr[..., 2] = 0.5 + 0.5 * np.sin(((xx - yy) * (3 + idx * 2)) * 2.0 * math.pi)
    arr[..., 3] = 1.0
    img.pixels.foreach_set(arr.ravel())
    img.pack()
    images.append(img)
    del arr

# Build 10 textured cards + 2 high-subdivision spheres (~1.2M triangles total)
total_tris = 0
for i, img in enumerate(images):
    col = i % 5
    row = i // 5
    bpy.ops.mesh.primitive_plane_add(size=1.1, location=((col - 2.0) * 1.35, 1.8, 0.8 + row * 1.35),
                                     rotation=(math.pi / 2, 0.0, 0.0))
    plane = bpy.context.active_object
    m = bpy.data.materials.new(f"TexMat_{i}")
    m.use_nodes = True
    nt = m.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    plane.data.materials.append(m)
    total_tris += 2

for sx, mat_col in [(-1.4, (0.8, 0.4, 0.2, 1.0)), (1.4, (0.2, 0.5, 0.85, 1.0))]:
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=7, radius=0.95, location=(sx, -0.8, 0.95))
    sph = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    m = bpy.data.materials.new(f"HiPolyMat_{sx}")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = mat_col
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.3
    sph.data.materials.append(m)
    total_tris += len(sph.data.polygons)

bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=7, radius=0.65, location=(0.0, -0.3, 0.65))
sph_mid = bpy.context.active_object
bpy.ops.object.shade_smooth()
mm = bpy.data.materials.new("HiPolyMat_mid")
mm.use_nodes = True
mm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.35, 0.85, 0.45, 1.0)
mm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.25
sph_mid.data.materials.append(mm)
total_tris += len(sph_mid.data.polygons)

bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=7, radius=0.55, location=(0.0, -1.6, 0.55))
sph_f = bpy.context.active_object
bpy.ops.object.shade_smooth()
mf_s = bpy.data.materials.new("HiPolyMat_front")
mf_s.use_nodes = True
mf_s.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.85, 0.75, 0.25, 1.0)
mf_s.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.35
sph_f.data.materials.append(mf_s)
total_tris += len(sph_f.data.polygons)

bpy.ops.mesh.primitive_plane_add(size=16.0, location=(0, 0, 0))
floor = bpy.context.active_object
mf = bpy.data.materials.new("Floor")
mf.use_nodes = True
mf.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.45, 0.45, 0.48, 1.0)
floor.data.materials.append(mf)

bpy.ops.object.light_add(type="AREA", location=(2.5, -4.5, 5.0), rotation=(0.8, 0.0, 0.45))
l = bpy.context.active_object
l.data.energy = 600.0
l.data.size = 3.0

bpy.ops.object.camera_add(location=(0.0, -7.8, 2.2), rotation=(math.radians(80), 0.0, 0.0))
scene.camera = bpy.context.active_object

# Wait: two subd=8 icospheres = 2.6M tris; let's print exact total_tris!
print(f"[audit] scene4 total_polys={total_tris}, textures=6x4096^2(byte)+4x4096^2(float32) (~1.375 GiB raw RGBA)")
info = configure_backend(scene, args.backend, args.samples, args.res)
render_and_record(scene, args, info, {"scene": "scene4_memory_pressure", "total_polys": total_tris, "est_texture_gib": 1.375})
