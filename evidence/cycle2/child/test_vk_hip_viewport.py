import bpy
from mathutils import Vector
scene=bpy.context.scene
cp=bpy.context.preferences.addons['cycles'].preferences
cp.compute_device_type='HIP'
cp.get_devices()
for d in cp.devices: d.use = (d.type == 'HIP')
scene.render.engine='CYCLES'
scene.cycles.device='GPU'
scene.cycles.preview_samples=32
scene.cycles.use_preview_denoising=False
# Simple lit colored scene
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
for loc,color in [((-1.2,0,0),(1,0.1,0,1)),((1.2,0,0),(0.1,0.3,1,1))]:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, location=loc)
    o=bpy.context.object
    m=bpy.data.materials.new('Color'); m.diffuse_color=color; o.data.materials.append(m)
bpy.ops.mesh.primitive_plane_add(size=10, location=(0,0,-1.1))
bpy.ops.object.light_add(type='AREA', location=(0,-2,4)); bpy.context.object.data.energy=1200; bpy.context.object.data.shape='DISK'; bpy.context.object.data.size=5
bpy.ops.object.camera_add(location=(0,-8,2), rotation=(1.35,0,0)); scene.camera=bpy.context.object
for a in bpy.context.screen.areas:
    if a.type=='VIEW_3D': a.spaces.active.shading.type='RENDERED'
def finish():
    try: bpy.ops.screen.screenshot(filepath='/home/k/Projects/BlenderRX5700xt/evidence/cycle2/child/vk_viewport.png')
    except Exception: pass
    for a in bpy.context.screen.areas:
        if a.type=='VIEW_3D':
            bpy.context.window.workspace=bpy.data.workspaces.get('Layout') or bpy.context.window.workspace
    bpy.ops.wm.quit_blender()
bpy.app.timers.register(finish, first_interval=8.0)
