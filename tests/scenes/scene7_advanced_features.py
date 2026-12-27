#!/usr/bin/env python3
"""Scene 7 combines SSS, motion blur, volume and true displacement."""
import math, sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import parse_scene_args, reset_scene, configure_backend, render_and_record

args = parse_scene_args(); scene = reset_scene(); scene.frame_set(1)
def look(obj, target): obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()
def make_mat(name, color, rough=.45):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value=(*color,1); b.inputs['Roughness'].default_value=rough
    return m

scene.world=bpy.data.worlds.new('Scene7World'); scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs['Color'].default_value=(0.015,0.02,0.04,1)
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.35
bpy.ops.mesh.primitive_plane_add(size=16); floor=bpy.context.object; floor.data.materials.append(make_mat('Floor',(.24,.27,.3),.65))

# Random Walk SSS sphere with subdivision and motion blur.
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1.0, location=(-1.5,0,1.05)); sss=bpy.context.object
sss.name='RandomWalkSSS'; sss.data.materials.append(make_mat('Skin',(.72,.18,.12),.38)); b=sss.data.materials[0].node_tree.nodes['Principled BSDF']
if 'Subsurface Weight' in b.inputs: b.inputs['Subsurface Weight'].default_value=.55
if 'Subsurface Radius' in b.inputs: b.inputs['Subsurface Radius'].default_value=(1.0,.35,.2)
sub=sss.modifiers.new('Subdivision','SUBSURF'); sub.levels=2; sub.render_levels=2
sss.location.x=-1.5; sss.keyframe_insert('location',frame=1,index=0); sss.location.x=-.8; sss.keyframe_insert('location',frame=2,index=0)
scene.render.use_motion_blur=True
try: bpy.context.preferences.system.use_gpu_subdivision=True
except Exception: pass

# Volumetric cube.
bpy.ops.mesh.primitive_cube_add(size=2.3, location=(1.45,1.0,1.2)); vol=bpy.context.object; vol.name='VolumeCube'
vm=bpy.data.materials.new('VolumeMaterial'); vm.use_nodes=True; nt=vm.node_tree; nt.nodes.clear(); out=nt.nodes.new('ShaderNodeOutputMaterial'); pv=nt.nodes.new('ShaderNodeVolumePrincipled'); pv.inputs['Density'].default_value=1.5; pv.inputs['Color'].default_value=(.24,.38,1,1); pv.inputs['Anisotropy'].default_value=.15
if 'Emission Color' in pv.inputs: pv.inputs['Emission Color'].default_value=(.02,.04,.12,1); pv.inputs['Emission Strength'].default_value=.15
nt.links.new(pv.outputs['Volume'],out.inputs['Volume']); vol.data.materials.append(vm)

# True displacement icosphere.
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1.0, location=(1.45,-1.0,1.0)); disp=bpy.context.object; disp.name='TrueDisplacement'; dm=make_mat('Displaced',(.1,.55,.3),.48); disp.data.materials.append(dm)
try: dm.surface_render_method='DITHERED'
except Exception: pass
if hasattr(dm,'displacement_method'): dm.displacement_method='BOTH'
nt=dm.node_tree; bs=nt.nodes['Principled BSDF']; tex=nt.nodes.new('ShaderNodeTexNoise'); tex.inputs['Scale'].default_value=3.0; tex.inputs['Detail'].default_value=5.0; d=nt.nodes.new('ShaderNodeDisplacement'); d.inputs['Scale'].default_value=.18; d.inputs['Midlevel'].default_value=.5; nt.links.new(tex.outputs['Fac'],d.inputs['Height']); nt.links.new(d.outputs['Displacement'],nt.nodes['Material Output'].inputs['Displacement'])

bpy.ops.object.light_add(type='AREA', location=(-2.5,-3.0,5.5)); light=bpy.context.object; light.data.energy=1100; light.data.shape='DISK'; light.data.size=4
bpy.ops.object.camera_add(location=(0,-7.5,3.0)); cam=bpy.context.object; scene.camera=cam; cam.data.lens=48; look(cam,(0,0,1.2))
info=configure_backend(scene,args.backend,args.samples,args.res)
if args.backend in ('cpu','hip'):
    scene.cycles.use_adaptive_sampling=True; scene.cycles.adaptive_threshold=.02; scene.cycles.use_light_tree=True; scene.cycles.use_denoising=True; scene.cycles.denoiser='OPENIMAGEDENOISE'; scene.cycles.denoising_use_gpu=args.backend=='hip'
elif hasattr(scene,'eevee'):
    if hasattr(scene.eevee,'use_raytracing'): scene.eevee.use_raytracing=True
    if hasattr(scene.eevee,'use_shadows'): scene.eevee.use_shadows=True
render_and_record(scene,args,info,{"scene":"scene7_advanced_features","motion_blur":True,"volume_density":1.5,"true_displacement":True})
