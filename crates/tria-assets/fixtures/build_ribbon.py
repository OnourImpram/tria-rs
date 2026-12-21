"""Build the Tria skin-plus-morph test fixture with Python's standard library."""
import json
from pathlib import Path
from struct import pack


def build():
    data = bytearray()
    views, accessors = [], []

    def accessor(shape, values, kind=5126, **properties):
        data.extend(bytes(-len(data) % 4))
        size = {"SCALAR": 1, "VEC3": 3, "VEC4": 4, "MAT4": 16}[shape]
        assert len(values) % size == 0
        block = pack("<" + {5126: "f", 5121: "B"}[kind]*len(values), *values)
        views.append(dict(buffer=0, byteOffset=len(data), byteLength=len(block)))
        data.extend(block)
        accessors.append(dict(bufferView=len(views)-1, type=shape, componentType=kind,
                              count=len(values)//size, **properties))
        return len(accessors)-1

    points = [c for y in (-.5, .5) for x in (-1, 0, 1) for c in (x, y, 0)]
    attributes = dict(
        POSITION=accessor("VEC3", points, min=[-1, -.5, 0], max=[1, .5, 0]),
        NORMAL=accessor("VEC3", [0, 0, 1] * 6),
        JOINTS_0=accessor("VEC4", [0, 1, 0, 0] * 6, 5121),
        WEIGHTS_0=accessor("VEC4", [1, 0, 0, 0, .5, .5, 0, 0, 0, 1, 0, 0] * 2),
    )
    displacement = accessor("VEC3", [0, 0, 0, 0, 0, 1, 0, 0, 0]*2,
                            min=[0, 0, 0], max=[0, 0, 1])
    faces = accessor("SCALAR", [0, 1, 3, 3, 1, 4, 1, 2, 4, 4, 2, 5], 5121)
    primitive = dict(attributes=attributes, indices=faces, material=0, targets=[{"POSITION": displacement}])
    binds = accessor("MAT4", [float(i%5 == 0) for i in range(16)] * 2)
    times = accessor("SCALAR", [0, 1], min=[0], max=[1])
    lift = accessor("VEC3", [0, 0, 0, 0, 1, 0])
    weight = accessor("SCALAR", [0, 1])
    animation = dict(name="Lift and billow",
                     samplers=[dict(input=times, output=i, interpolation="LINEAR") for i in (lift, weight)],
                     channels=[dict(sampler=0, target=dict(node=3, path="translation")),
                               dict(sampler=1, target=dict(node=1, path="weights"))])
    material = dict(name="Vermilion silk", doubleSided=True,
                    pbrMetallicRoughness=dict(baseColorFactor=[.86, .13, .04, 1], metallicFactor=.1))
    doc = dict(asset={"version": "2.0", "generator": "Tria ribbon test"},
               buffers=[dict(byteLength=len(data))], bufferViews=views, accessors=accessors,
               materials=[material], meshes=[dict(name="Ribbon", primitives=[primitive], weights=[0])],
               scenes=[dict(nodes=[0])], scene=0, animations=[animation],
               nodes=[dict(name="Rig", children=[1, 2]), dict(name="Ribbon", mesh=0, skin=0),
                      dict(name="Pinned", children=[3]), dict(name="Lift")],
               skins=[dict(name="Two joints", joints=[2, 3], skeleton=2, inverseBindMatrices=binds)])
    text = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    text += b" "*(-len(text) % 4)
    data.extend(bytes(-len(data) % 4))
    header = pack("<4sIII4s", b"glTF", 2, 28+len(text)+len(data), len(text), b"JSON")
    return header + text + pack("<I4s", len(data), b"BIN\0") + data


if __name__ == "__main__":
    Path(__file__).with_name("ribbon.glb").write_bytes(build())
