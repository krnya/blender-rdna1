"""Scene 2: Minimal Cycles Cornell-box-like scene."""

import math
import sys
from pathlib import Path
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import parse_scene_args, reset_scene, configure_backend, render_and_record

args = parse_scene_args()
scene = reset_scene()

def make_mat(name, color, roughness=0.7, metallic=0.0, emission=None, emission_strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return m

world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.01, 0.01, 0.01, 1.0)

m_white = make_mat("White", (0.75, 0.75, 0.75), 0.85)
m_red = make_mat("Red", (0.75, 0.12, 0.12), 0.85)
m_green = make_mat("Green", (0.12, 0.72, 0.18), 0.85)
m_gloss = make_mat("Gloss", (0.92, 0.88, 0.78), 0.12, metallic=0.9)
m_diff = make_mat("DiffuseSphere", (0.25, 0.45, 0.82), 0.65)
m_emit = make_mat("CeilingLight", (1, 1, 1), 0.5, emission=(1.0, 0.94, 0.85), emission_strength=18.0)

def add_wall(name, loc, rot, scale, mat):
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)

# Box size 4x4x4 centered around (0,0,2)
add_wall("Floor", (0, 0, 0), (0, 0, 0), (4, 4, 1), m_white)
add_wall("Ceiling", (0, 0, 4), (math.pi, 0, 0), (4, 4, 1), m_white)
add_wall("Back", (0, 2, 2), (math.pi / 2, 0, 0), (4, 4, 1), m_white)
add_wall("Left", (-2, 0, 2), (0, math.pi / 2, 0), (4, 4, 1), m_red)
add_wall("Right", (2, 0, 2), (0, -math.pi / 2, 0), (4, 4, 1), m_green)
add_wall("LightPanel", (0, 0, 3.98), (math.pi, 0, 0), (1.4, 1.4, 1), m_emit)

bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=0.8, location=(-0.75, 0.4, 0.8))
s1 = bpy.context.active_object
bpy.ops.object.shade_smooth()
s1.data.materials.append(m_gloss)

bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=0.7, location=(0.85, -0.35, 0.7))
s2 = bpy.context.active_object
bpy.ops.object.shade_smooth()
s2.data.materials.append(m_diff)

bpy.ops.object.camera_add(location=(0.0, -6.2, 2.0), rotation=(math.pi / 2, 0.0, 0.0))
cam = bpy.context.active_object
cam.data.lens = 45
scene.camera = cam

info = configure_backend(scene, args.backend, args.samples, args.res)
render_and_record(scene, args, info, {"scene": "scene2_minimal_cycles"})
