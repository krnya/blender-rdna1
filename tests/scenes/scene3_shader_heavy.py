"""Scene 3: Shader-heavy procedural Principled BSDF + glass + SSS + coat + anisotropy + bump."""

import math
import sys
from pathlib import Path
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import parse_scene_args, reset_scene, configure_backend, render_and_record, set_bsdf_input

args = parse_scene_args()
scene = reset_scene()

# Procedural sky world
world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
wn = world.node_tree.nodes
wl = world.node_tree.links
wn.clear()
out = wn.new("ShaderNodeOutputWorld")
bg = wn.new("ShaderNodeBackground")
sky = wn.new("ShaderNodeTexSky")
sky.sky_type = "HOSEK_WILKIE" if "HOSEK_WILKIE" in [i.identifier for i in sky.bl_rna.properties["sky_type"].enum_items] else "PREETHAM"
sky.sun_elevation = math.radians(28)
sky.sun_rotation = math.radians(35)
bg.inputs["Strength"].default_value = 0.25
wl.new(sky.outputs["Color"], bg.inputs["Color"])
wl.new(bg.outputs["Background"], out.inputs["Surface"])

# Floor with procedural Voronoi/Noise bump
bpy.ops.mesh.primitive_plane_add(size=16.0, location=(0, 0, 0))
floor = bpy.context.active_object
mf = bpy.data.materials.new("ProcFloor")
mf.use_nodes = True
nt = mf.node_tree
bsdf = nt.nodes["Principled BSDF"]
tex_coord = nt.nodes.new("ShaderNodeTexCoord")
vor = nt.nodes.new("ShaderNodeTexVoronoi")
vor.inputs["Scale"].default_value = 8.0
noise = nt.nodes.new("ShaderNodeTexNoise")
noise.inputs["Scale"].default_value = 18.0
noise.inputs["Detail"].default_value = 8.0
mix = nt.nodes.new("ShaderNodeMix")
mix.data_type = "RGBA"
mix.inputs["Factor"].default_value = 0.45
mix.inputs["A"].default_value = (0.18, 0.19, 0.22, 1.0)
mix.inputs["B"].default_value = (0.48, 0.42, 0.35, 1.0)
bump = nt.nodes.new("ShaderNodeBump")
bump.inputs["Strength"].default_value = 0.25
nt.links.new(tex_coord.outputs["Object"], vor.inputs["Vector"])
nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
nt.links.new(noise.outputs["Fac"], mix.inputs["Factor"])
nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
nt.links.new(vor.outputs["Distance"], bump.inputs["Height"])
nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
bsdf.inputs["Roughness"].default_value = 0.35
floor.data.materials.append(mf)

# 1. Subsurface + Wave bump torus knot/sphere
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=0.85, location=(-2.0, 0.3, 0.85))
o_sss = bpy.context.active_object
bpy.ops.object.shade_smooth()
m_sss = bpy.data.materials.new("SSS_Wax")
m_sss.use_nodes = True
nt = m_sss.node_tree
b = nt.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (0.85, 0.32, 0.24, 1.0)
set_bsdf_input(b, ["Subsurface Weight", "Subsurface"], 0.85)
set_bsdf_input(b, ["Subsurface Scale"], 0.08)
set_bsdf_input(b, ["Coat Weight", "Clearcoat"], 0.7)
set_bsdf_input(b, ["Coat Roughness", "Clearcoat Roughness"], 0.08)
b.inputs["Roughness"].default_value = 0.28
wave = nt.nodes.new("ShaderNodeTexWave")
wave.inputs["Scale"].default_value = 6.0
wave.inputs["Distortion"].default_value = 5.0
bump = nt.nodes.new("ShaderNodeBump")
bump.inputs["Strength"].default_value = 0.2
nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
o_sss.data.materials.append(m_sss)

# 2. Glass/transmission monkey
bpy.ops.mesh.primitive_monkey_add(size=1.55, location=(0.0, 0.0, 1.0), rotation=(0.0, 0.0, 0.25))
o_glass = bpy.context.active_object
bpy.ops.object.shade_smooth()
m_glass = bpy.data.materials.new("Glass")
m_glass.use_nodes = True
b = m_glass.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (0.88, 0.96, 1.0, 1.0)
b.inputs["Roughness"].default_value = 0.04
b.inputs["IOR"].default_value = 1.52
set_bsdf_input(b, ["Transmission Weight", "Transmission"], 0.98)
o_glass.data.materials.append(m_glass)

# 3. Anisotropic brushed metal torus
bpy.ops.mesh.primitive_torus_add(major_segments=64, minor_segments=32, major_radius=0.75, minor_radius=0.28,
                                 location=(2.0, 0.2, 0.95), rotation=(math.radians(65), 0.2, -0.3))
o_metal = bpy.context.active_object
bpy.ops.object.shade_smooth()
m_metal = bpy.data.materials.new("AnisoMetal")
m_metal.use_nodes = True
nt = m_metal.node_tree
b = nt.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (0.92, 0.78, 0.45, 1.0)
b.inputs["Metallic"].default_value = 1.0
b.inputs["Roughness"].default_value = 0.22
set_bsdf_input(b, ["Anisotropic"], 0.85)
ns = nt.nodes.new("ShaderNodeTexNoise")
ns.inputs["Scale"].default_value = 40.0
ns.inputs["Detail"].default_value = 10.0
bm = nt.nodes.new("ShaderNodeBump")
bm.inputs["Strength"].default_value = 0.12
nt.links.new(ns.outputs["Fac"], bm.inputs["Height"])
nt.links.new(bm.outputs["Normal"], b.inputs["Normal"])
o_metal.data.materials.append(m_metal)

# Multi-light setup
for loc, rot, energy, col in [
    ((3.5, -3.5, 4.5), (0.8, 0.0, 0.75), 350.0, (1.0, 0.95, 0.88)),
    ((-4.0, -2.5, 3.0), (1.0, 0.0, -0.9), 220.0, (0.75, 0.88, 1.0)),
    ((0.0, 4.0, 3.5), (0.9, 0.0, math.pi), 200.0, (1.0, 0.8, 0.7)),
]:
    bpy.ops.object.light_add(type="AREA", location=loc, rotation=rot)
    l = bpy.context.active_object
    l.data.energy = energy
    l.data.size = 1.8
    l.data.color = col

bpy.ops.object.camera_add(location=(0.0, -6.4, 2.35), rotation=(math.radians(74), 0.0, 0.0))
scene.camera = bpy.context.active_object

info = configure_backend(scene, args.backend, args.samples, args.res)
render_and_record(scene, args, info, {"scene": "scene3_shader_heavy"})
