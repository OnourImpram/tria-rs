"""Original, deterministic tiny local glTF material-lab GLB.

The public sample contains no remote dependencies. Test-only baked and legacy
solid-color variants are independent expected material interpretations; they
are not published as additional examples.
"""
import argparse
import binascii
import json
import struct
import sys
import zlib

PUBLIC_PATH = "examples/material-study.glb"
BASE = [0.75, 0.5, 0.875, 1.0]
TINTS = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [1.0, 1.0, 1.0]]
UPPER_X = [-1.05, -0.35, 0.35, 1.05]
UPPER_Y = 0.42
LOWER = [[-0.52, -0.38, 0.0], [0.52, -0.38, 0.0]]
POSITIONS = [[-0.25, -0.25, 0.25], [0.25, -0.25, 0.25],
             [0.25, 0.25, 0.25], [-0.25, 0.25, 0.25]]
UV = [0.4, 0.25]


def png_two_colors():
    """2x2 RGBA8 red/blue columns, same texel rows, no color profile."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(
            ">I", binascii.crc32(kind + data) & 0xffffffff)
    # Fixed filter-zero scanlines, deterministic level-zero zlib stored block.
    row = b"\0\xff\0\0\xff\0\0\xff\xff"
    payload = row * 2
    header = b"\x78\x01"
    stored = b"\x01" + struct.pack("<HH", len(payload), 0xffff ^ len(payload)) + payload
    compressed = header + stored + struct.pack(">I", zlib.adler32(payload) & 0xffffffff)
    assert zlib.decompress(compressed) == payload
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", compressed) + chunk(b"IEND", b""))


def build_material_lab(variant="sample"):
    """Return binary GLB; sample is the sole public deterministic asset."""
    if variant not in ("sample", "baked", "legacy"):
        raise ValueError("Unknown material lab variant")
    buf = bytearray()
    views, accessors = [], []

    def view(data, target=None):
        while len(buf) % 4:
            buf.append(0)
        row = {"buffer": 0, "byteOffset": len(buf), "byteLength": len(data)}
        if target:
            row["target"] = target
        views.append(row)
        buf.extend(data)
        return len(views) - 1

    def accessor(rows, kind, component=5126, target=None, bounds=None):
        width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[kind]
        flat = [v for row in rows for v in row]
        assert len(flat) == len(rows) * width
        payload = struct.pack("<" + ("f" if component == 5126 else "H") * len(flat), *flat)
        accessors.append({"bufferView": view(payload, target), "componentType": component,
                          "count": len(rows), "type": kind})
        if bounds:
            accessors[-1].update({"min": bounds[0], "max": bounds[1]})
        return len(accessors) - 1

    pos = accessor(POSITIONS, "VEC3", target=34962, bounds=([-0.25, -0.25, 0.25], [0.25, 0.25, 0.25]))
    normal = accessor([[0.0, 0.0, 1.0]] * 4, "VEC3", target=34962)
    uv = accessor([UV] * 4, "VEC2", target=34962)
    index = accessor([[0], [1], [2], [0], [2], [3]], "SCALAR", component=5123, target=34963)
    materials, meshes, nodes = [], [], []

    def material(label, color=None, texture=None):
        pbr = {"metallicFactor": 0.0, "roughnessFactor": 1.0}
        if color is not None:
            pbr["baseColorFactor"] = color
        if texture is not None:
            pbr["baseColorTexture"] = {"index": texture}
        materials.append({"name": label, "extensions": {"KHR_materials_unlit": {}},
                          "pbrMetallicRoughness": pbr})
        return len(materials) - 1

    def mesh(label, mat):
        meshes.append({"name": label, "primitives": [{"attributes": {"POSITION": pos, "NORMAL": normal,
                      "TEXCOORD_0": uv}, "indices": index, "material": mat}]})
        return len(meshes) - 1

    base_mesh = mesh("Shared swatch", material("Ordinary base", BASE))
    if variant == "sample":
        translation = accessor([[x, UPPER_Y, 0.0] for x in UPPER_X[:3]], "VEC3")
        color = accessor(TINTS, "VEC3")
        nodes.append({"name": "Instance RGB group", "mesh": base_mesh,
                      "extensions": {"EXT_mesh_gpu_instancing": {"attributes": {
                          "TRANSLATION": translation, "_COLOR_0": color}}}})
    else:
        # Independent analytic base-color multiplication, not a render-derived
        # color. The ordinary identity material stays shared and unchanged.
        # Legacy expected both missing tints and identity use ordinary base.
        tints = BASE[:3] if variant == "legacy" else None
        palette = [[BASE[0], 0.0, 0.0, 1.0], [0.0, BASE[1], 0.0, 1.0], BASE]
        for i, x in enumerate(UPPER_X[:3]):
            if tints is not None or i == 2:
                m = base_mesh
            else:
                m = mesh("Baked swatch " + str(i + 1), material("Baked tint " + str(i + 1), palette[i]))
            nodes.append({"name": "Baked instance " + str(i + 1), "mesh": m, "translation": [x, UPPER_Y, 0.0]})
    nodes.append({"name": "Ordinary material peer", "mesh": base_mesh, "translation": [UPPER_X[3], UPPER_Y, 0.0]})
    if variant == "sample":
        image_view = view(png_two_colors())
        textures = [{"source": 0, "sampler": i} for i in range(2)]
        samplers = [{"magFilter": 9728, "minFilter": 9728},
                    {"magFilter": 9729, "minFilter": 9729}]
        images = [{"bufferView": image_view, "mimeType": "image/png"}]
        low_mat = [material("Nearest level zero", texture=0), material("Linear level zero", texture=1)]
    else:
        # UV (0.4, 0.25): nearest picks pure red; linear mixes R/B .7/.3.
        # Legacy route ignores explicit filter pair: both are linear.
        first = [0.7, 0.0, 0.3, 1.0] if variant == "legacy" else [1.0, 0.0, 0.0, 1.0]
        low_mat = [material("Baked nearest", first), material("Baked linear", [0.7, 0.0, 0.3, 1.0])]
    for i, label in enumerate(("Nearest swatch", "Linear swatch")):
        nodes.append({"name": label, "mesh": mesh(label, low_mat[i]), "translation": LOWER[i]})
    doc = {"asset": {"version": "2.0", "generator": "Tria.rs original material study"},
           "extensionsUsed": ["KHR_materials_unlit"],
           "buffers": [{"byteLength": len(buf)}], "bufferViews": views, "accessors": accessors,
           "materials": materials, "meshes": meshes, "nodes": nodes,
           "scenes": [{"name": "Local material lab", "nodes": list(range(len(nodes)))}], "scene": 0}
    if variant == "sample":
        doc["extensionsUsed"].insert(0, "EXT_mesh_gpu_instancing")
        doc["extensionsRequired"] = ["EXT_mesh_gpu_instancing"]
        doc.update({"textures": textures, "images": images, "samplers": samplers})
    text = json.dumps(doc, ensure_ascii=True, separators=(",", ":"), sort_keys=True).encode("ascii")
    text += b" " * (-len(text) % 4)
    buf.extend(b"\0" * (-len(buf) % 4))
    total = 12 + 8 + len(text) + 8 + len(buf)
    return (struct.pack("<4sII", b"glTF", 2, total)
            + struct.pack("<I4s", len(text), b"JSON") + text
            + struct.pack("<I4s", len(buf), b"BIN\0") + bytes(buf))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=("sample", "baked", "legacy"), default="sample")
    args = parser.parse_args()
    sys.stdout.buffer.write(build_material_lab(args.variant))


if __name__ == "__main__":
    main()
