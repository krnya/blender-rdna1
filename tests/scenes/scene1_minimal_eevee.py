"""Scene 1: Minimal Eevee scene (also Cycles CPU reference)."""

import math
import sys
from pathlib import Path
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import parse_scene_args, reset_scene, configure_backend, render_and_record, set_bsdf_input

args = parse_scene_args()
scene = reset_scene()

# World
world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (0.04, 0.05, 0.08, 1.0)
bg.inputs["Strength"].default_value = 0.6

# Floor plane
bpy.ops.mesh.primitive_plane_add(size=10.0, location=(0, 0, 0))
plane = bpy.context.active_object
mat_plane = bpy.data.materials.new("PlaneMat")
mat_plane.use_nodes = True
bsdf = mat_plane.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.55, 0.55, 0.58, 1.0)
bsdf.inputs["Roughness"].default_value = 0.7
plane.data.materials.append(mat_plane)

# Monkey
bpy.ops.mesh.primitive_monkey_add(size=1.6, location=(-0.9, 0.0, 1.0), rotation=(0.0, 0.0, 0.4))
monkey = bpy.context.active_object
bpy.ops.object.shade_smooth()
mat_m = bpy.data.materials.new("MonkeyMat")
mat_m.use_nodes = True
bsdf = mat_m.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.8, 0.25, 0.12, 1.0)
bsdf.inputs["Roughness"].default_value = 0.35
monkey.data.materials.append(mat_m)

# Metallic sphere
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.85, location=(1.1, 0.3, 0.85))
sphere = bpy.context.active_object
bpy.ops.object.shade_smooth()
mat_s = bpy.data.materials.new("SphereMat")
mat_s.use_nodes = True
bsdf = mat_s.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.85, 0.88, 0.95, 1.0)
bsdf.inputs["Metallic"].default_value = 0.95
bsdf.inputs["Roughness"].default_value = 0.15
sphere.data.materials.append(mat_s)

# Soft area light
bpy.ops.object.light_add(type="AREA", location=(2.8, -2.5, 4.0), rotation=(0.8, 0.0, 0.7))
light = bpy.context.active_object
light.data.energy = 320.0
light.data.size = 2.0
light.data.color = (1.0, 0.96, 0.9)

# Rim light
bpy.ops.object.light_add(type="AREA", location=(-3.0, 2.5, 2.8), rotation=(1.0, 0.0, -2.3))
rim = bpy.context.active_object
rim.data.energy = 120.0
rim.data.size = 1.5
rim.data.color = (0.7, 0.85, 1.0)

# Camera
bpy.ops.object.camera_add(location=(0.0, -5.8, 2.3), rotation=(math.radians(72), 0.0, 0.0))
scene.camera = bpy.context.active_object

info = configure_backend(scene, args.backend, args.samples, args.res)
render_and_record(scene, args, info, {"scene": "scene1_minimal_eevee"})
