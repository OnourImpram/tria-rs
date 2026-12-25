"""Build a synthetic animated shape-key GLB with Blender 4.5 LTS.

Run: blender --background --factory-startup --python build_blender_shape_keys.py -- out.glb
No input assets or external data are read.
"""
import bpy, json, pathlib, sys
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.fps=24
scene.frame_start=1
scene.frame_end=25
mesh=bpy.data.meshes.new("ShapeStudy")
mesh.from_pydata([(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)], [], [(0,1,2),(0,2,3)])
mesh.update()
obj=bpy.data.objects.new("FaceRig",mesh)
scene.collection.objects.link(obj)
bpy.context.view_layer.objects.active=obj
obj.select_set(True)
base=obj.shape_key_add(name="Basis")
a=obj.shape_key_add(name='Gülümse "wide"')
a.data[2].co.z=0.8
b=obj.shape_key_add(name="Blink.L")
b.data[1].co.y=-0.4
for frame,x,y in [(1,0.0,0.0),(13,0.8,0.2),(25,0.2,1.0)]:
    a.value=x
    b.value=y
    a.keyframe_insert(data_path="value",frame=frame)
    b.keyframe_insert(data_path="value",frame=frame)
# Ensure an actual artist-authored weight clip, not a static pose.
scene.frame_set(1)
path=pathlib.Path(sys.argv[sys.argv.index("--")+1])
bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', export_animations=True, export_morph=True, export_morph_normal=True)
keys=list(obj.data.shape_keys.key_blocks.keys())
print("SOURCE_KEYS",json.dumps(keys,ensure_ascii=False))
print("BLENDER_VERSION",bpy.app.version_string)
