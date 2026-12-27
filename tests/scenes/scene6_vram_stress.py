"""Scene 6: deterministic high-VRAM Cycles stress scene for the RX 5700 XT."""
import gc, math, sys
from pathlib import Path
import numpy as np
import bpy
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import parse_scene_args, reset_scene, configure_backend, render_and_record
args = parse_scene_args(); scene = reset_scene(); SIZE = 4096
world = bpy.data.worlds.new("VRAMWorld"); scene.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (.015,.02,.03,1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = .5
images = []
# Each image is generated, copied into Blender, then its temporary array is released.
for idx in range(10):
    img = bpy.data.images.new(f"VRAMFloat_{idx:02d}", SIZE, SIZE, alpha=True, float_buffer=True)
    arr = np.empty((SIZE, SIZE, 4), dtype=np.float32)
    y = np.linspace(0, 1, SIZE, dtype=np.float32)[:, None]; x = np.linspace(0, 1, SIZE, dtype=np.float32)[None, :]
    arr[...,0] = (x * (idx+1) + y * .13) % 1; arr[...,1] = (y * (idx+2) + x * .07) % 1; arr[...,2] = ((x+y)*(idx+3)*.17) % 1; arr[...,3] = 1
    img.pixels.foreach_set(arr.ravel()); img.pack(); images.append(img)
    del arr, x, y; gc.collect()
for idx in range(4):
    img = bpy.data.images.new(f"VRAMByte_{idx:02d}", SIZE, SIZE, alpha=True, float_buffer=False)
    arr = np.empty((SIZE, SIZE, 4), dtype=np.float32); arr[...,0]=idx/4; arr[...,1]=.25+idx*.1; arr[...,2]=.75-idx*.1; arr[...,3]=1
    img.pixels.foreach_set(arr.ravel()); img.pack(); images.append(img)
    del arr; gc.collect()

def material(name, image):
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree; bs=nt.nodes.get("Principled BSDF"); tex=nt.nodes.new("ShaderNodeTexImage"); tex.image=image; nt.links.new(tex.outputs["Color"], bs.inputs["Base Color"]); bs.inputs["Roughness"].default_value=.38; return m
# Four visible, subdivided cards hold all image references in active shader graphs.
for i,img in enumerate(images):
    x=(i%4-1.5)*2.5; y=(i//4)*1.8+.2
    bpy.ops.mesh.primitive_plane_add(size=2.1, location=(x,y,1.3), rotation=(math.pi/2,0,0)); o=bpy.context.object; o.data.materials.append(material("VRAMMat"+str(i),img))
# Four grids add exactly 4 * (405-1)^2 * 2 = 326,432 triangles each, about 1.31M total.
triangles=0
for i in range(4):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=406, y_subdivisions=406, size=2.0, location=((i%2)*3-1.5, (i//2)*2.5, .15))
    o=bpy.context.object; o.name="VRAMGrid_%d"%i; o.data.materials.append(material("GridMat"+str(i), images[i])); triangles += 2*405*405
bpy.ops.mesh.primitive_plane_add(size=14, location=(0,0,-.02)); floor=bpy.context.object; floor.data.materials.append(material("Floor",images[13]))
bpy.ops.object.light_add(type="AREA", location=(0,-3,7)); bpy.context.object.data.energy=1300; bpy.context.object.data.size=5
bpy.ops.object.camera_add(location=(0,-10,5.2)); cam=bpy.context.object; scene.camera=cam; cam.rotation_euler=(math.radians(67),0,0)
info=configure_backend(scene,args.backend,args.samples,args.res)
extra={"scene":"scene6_vram_stress","texture_count":len(images),"texture_size":[SIZE,SIZE],"float32_texture_count":10,"byte_texture_count":4,"estimated_raw_texture_gib":3.5,"triangle_count":triangles}
print("[audit] scene6 stats",extra)
render_and_record(scene,args,info,extra)
