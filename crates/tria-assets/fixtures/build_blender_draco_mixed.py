"""Original synthetic KHR_draco_mesh_compression fixtures; Blender 4.5.18 LTS.

Run: blender --background --factory-startup --python build_blender_draco_mixed.py
The additional streams are constant for every decoded point so Draco's
permitted vertex reordering does not change their correspondence.
"""
import json
import pathlib
import struct
import zlib
import bpy

HERE = pathlib.Path(__file__).resolve().parent


def export(name, coordinates, faces):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(coordinates, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    path = HERE / f"blender_draco_{name.lower()}.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(path), export_format="GLB",
        export_draco_mesh_compression_enable=True,
    )
    return path.read_bytes()


def append_view(doc, blob, payload, target=None):
    blob += b"\0" * (-len(blob) % 4)
    at = len(doc["bufferViews"])
    info = {"buffer": 0, "byteOffset": len(blob), "byteLength": len(payload)}
    if target is not None:
        info["target"] = target
    doc["bufferViews"].append(info)
    blob.extend(payload)
    return at


def add_floats(doc, blob, values, count, shape):
    accessor = len(doc["accessors"])
    data = struct.pack("<" + "f" * len(values), *values)
    doc["accessors"].append({
        "bufferView": append_view(doc, blob, data, 34962),
        "componentType": 5126, "count": count, "type": shape,
    })
    return accessor


def chunk(kind, payload):
    return (struct.pack(">I", len(payload)) + kind + payload
            + struct.pack(">I", zlib.crc32(kind + payload) & 0xffffffff))


def mix(source):
    size = struct.unpack_from("<I", source, 12)[0]
    doc = json.loads(source[20:20 + size])
    blob = bytearray(source[28 + size:][:doc["buffers"][0]["byteLength"]])
    primitive = doc["meshes"][0]["primitives"][0]
    count = doc["accessors"][primitive["attributes"]["POSITION"]]["count"]
    primitive["attributes"]["COLOR_0"] = add_floats(
        doc, blob, [1., .125, .25, 1.] * count, count, "VEC4")
    primitive["attributes"]["TEXCOORD_0"] = add_floats(
        doc, blob, [.25, .5] * count, count, "VEC2")
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes([
               0, 255,0,0,255, 0,255,0,255,
               0, 0,0,255,255, 255,255,255,255])))
           + chunk(b"IEND", b""))
    doc["images"] = [{"bufferView": append_view(doc, blob, png), "mimeType": "image/png"}]
    doc["textures"] = [{"source": 0}]
    doc["materials"] = [{"pbrMetallicRoughness": {
        "baseColorTexture": {"index": 0, "extensions": {
            "KHR_texture_transform": {"offset": [.125, 0]}}}}}]
    primitive["material"] = 0
    doc["extensionsUsed"].append("KHR_texture_transform")
    doc["buffers"][0]["byteLength"] = len(blob)
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    blob += b"\0" * (-len(blob) % 4)
    header = b"glTF" + struct.pack("<II", 2, 28 + len(text) + len(blob))
    (HERE / "draco_mixed_uv_color.glb").write_bytes(
        header + struct.pack("<I4s", len(text), b"JSON") + text
        + struct.pack("<I4s", len(blob), b"BIN\0") + blob)


src = export("Triangle", [(-1., -1., 0.), (1., -1., 0.), (0., 1., 0.)], [(0, 1, 2)])
export("Quad", [(-1., -1., 0.), (1., -1., 0.), (1., 1., 0.), (-1., 1., 0.)],
       [(0, 1, 2), (0, 2, 3)])
mix(src)
