"""Inspect a synthetic shape-key GLB using Blender's native importer (headless)."""
import bpy,json,sys
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[sys.argv.index("--")+1])
for obj in bpy.context.scene.objects:
    if obj.type=="MESH":
        keys=obj.data.shape_keys
        print("MESH",obj.name,"VERTICES",len(obj.data.vertices),"SHAPE_KEYS",json.dumps(list(keys.key_blocks.keys()) if keys else [],ensure_ascii=False))
        if keys:
            print("SHAPE_ACTION",keys.animation_data.action.name if keys.animation_data and keys.animation_data.action else None)
            for frame in (1,13,25):
                bpy.context.scene.frame_set(frame)
                print("FRAME",frame,json.dumps([float(k.value) for k in keys.key_blocks[1:]]))
