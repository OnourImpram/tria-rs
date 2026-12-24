# R10: inverse-bind accessor prefixes

## Format requirement and observed baseline

glTF 2.0 permits an inverse-bind matrix accessor to contain at least as many
matrices as joints, rather than exactly that number. See
[glTF 2.0, Skins and skin.inverseBindMatrices](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#skins).
The order of the first matrices still follows the skin joint list.

The R9 loader instead required exact accessor count equality for inverse
binds. This rejected valid overallocated/shared matrix accessors even though
only the prefix participates in skinning.

A deterministic GLB mutation of the checked-in synthetic four-triangle
`ribbon.glb` (6 vertices, 2 joints, one morph target and two animation
channels) demonstrated the issue using the real inspect-asset executable:

| GLB variant | Declared matrices | Joints | Baseline `inspect_asset --exercise` | Fixed |
| --- | ---: | ---: | --- | --- |
| Original (2,664 bytes) | 2 | 2 | Pass; 1 skinned primitive, 1 morphed primitive, 2 samples | Same |
| Extra identity (2,968 bytes) | 3 | 2 | Fail, exit 3, accessor shape/count | Pass, same counts as original |
| Too few (2,840 bytes) | 1 | 2 | Fail, exit 3 | Fail, inverse bind matrix count |
| Truncated extra (2,904 bytes) | 3 | 2 | Fail, exit 3 | Fail, accessor outside bufferView |

Blender 4.5.18 LTS, headless with factory settings, imported both the original
and the extra-matrix GLB successfully: each retained two armature bones, six
ribbon vertices and the same `Basis` / `target_0` shape keys. This is a
format compatibility case, not a new skinning algorithm.

## Repair and bounds

Charge the full declared matrix count to the existing cumulative
`Limits::max_samples` before decoding. Validate the full base and sparse
byte ranges, the sparse index order/bounds and every decoded finite value.
Allocate/retain only the first matrix per joint. The existing affine and
invertible-matrix checks still apply to every retained bind. Equal counts,
missing inverse binds (identity matrices), ordinary geometry/animation
accessors and the joint limit are unchanged.

The native regression uses the original ribbon and generates both longer
dense and sparse accessors. It checks the exact retained prefix and identical
skinned/morphed vertices at five sample times. Its exact cumulative budget
boundary is 17 samples; 16 fails. Short, truncated, nonfinite, oversized and
bad sparse data remain rejected.

A separate hypothesis that a native single-key cubic animation would export
nonconforming glTF was disproven: the existing exporter already emits an
equivalent STEP constant. An intentionally nonconforming source cubic
one-key animation was accepted and re-exported as STEP, matching the
existing compatibility behavior. The repair does not change that behavior.

## Reproduction

```sh
cargo test --locked -p tria-assets --test inverse_bind_accessors
```

To construct the actual longer GLB for another importer, run from the repository
root. This only appends an identity matrix and redirects the skin's accessor
to a new, tightly packed view; no other content changes.

```python
import json, struct, pathlib
src = pathlib.Path("crates/tria-assets/fixtures/ribbon.glb").read_bytes()
size = struct.unpack_from("<I", src, 12)[0]
doc = json.loads(src[20:20+size])
blob = bytearray(src[28+size:][:doc["buffers"][0]["byteLength"]])
skin = doc["skins"][0]
access = doc["accessors"][skin["inverseBindMatrices"]]
old = doc["bufferViews"][access["bufferView"]]
start, length = old["byteOffset"], old["byteLength"]
data = blob[start:start+length] + struct.pack("<16f",
    1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1)
skin["inverseBindMatrices"] = len(doc["accessors"])
doc["accessors"].append({"bufferView": len(doc["bufferViews"]),
    "type":"MAT4", "componentType":5126, "count":3})
doc["bufferViews"].append({"buffer":0, "byteOffset":len(blob),
    "byteLength":len(data)})
blob.extend(data)
doc["buffers"][0]["byteLength"] = len(blob)
j = json.dumps(doc, separators=(",", ":")).encode()
j += b" " * (-len(j) % 4)
blob += b"\0" * (-len(blob) % 4)
header = b"glTF" + struct.pack("<II", 2, 28+len(j)+len(blob))
pathlib.Path("ribbon-extra.glb").write_bytes(header
    + struct.pack("<I4s", len(j), b"JSON") + j
    + struct.pack("<I4s", len(blob), b"BIN\0") + blob)
```

```sh
cargo run --locked -p tria-assets --example inspect_asset -- ribbon-extra.glb --exercise
```

The fixed executable returned the same structural and deformation counts as
the original: 1 animation, 1 skin, 1 mesh instance, 4 nodes, 4 triangles,
6 vertices, 1 deformed primitive, 1 morphed primitive, 2 samples and no warnings.

Verification: 5 dedicated regressions; all 59 tests and doctests in
`cargo test --locked --offline -p tria-assets --no-default-features`;
`cargo clippy --locked --offline -p tria-assets --all-targets -- -D warnings`;
`cargo fmt --all -- --check`. The no-default-feature tests retain the
pre-existing unused Draco fields warnings; strict default-feature Clippy
passes.
