# R11: mixed Draco and core glTF vertex streams

## Confirmed compatibility problem

The ratified [KHR_draco_mesh_compression conformance requirements](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_draco_mesh_compression/README.md#conformance)
permit the Draco map to describe only a subset of the primitive's
attributes; remaining attributes follow the ordinary core accessor path.
The post-decompression point order is the order used by those core streams.

The old Tria Draco path iterated the compressed map alone. In particular,
it silently discarded valid core `COLOR_0` and `TEXCOORD_n` attributes,
and a material referring to an additional UV stream could fail with a
missing UV error even though the stream was present.

Blender 4.5.18 LTS generated an original compressed triangle (three
vertices, three indices, 125-byte Draco bitstream) and shared-vertex quad
(four vertices, six indices, 116-byte bitstream). The triangle mutation adds
ordinary FLOAT color and UV accessors, an embedded 2×2 PNG and an offset
via KHR_texture_transform; the actual Draco data is unchanged.

| Fixture (GLB) | R10 baseline |
| --- | --- |
| Original compressed triangle (908 bytes) | Import passes |
| Additional core color (1,092 bytes) | Import success, but a native geometry re-export omits COLOR_0 |
| Additional core UV and texture transform (1,436 bytes) | Exit 3, UV transform references missing attribute |
| Additional core color, UV and texture transform (1,620 bytes) | Exit 3, same error |

The mixed source itself imports successfully into real Blender 4.5.18.
After the repair the public `Imported::glb` / `GlbExport::to_bytes`
roundtrip produces a 2,012-byte ordinary (decompressed) GLB containing the
same vertex positions, normals, UVs, colors, texture transform and unchanged
decoded image pixels. Blender imported this actual returned file as well.

Both Blender imports reported:

- 3 mesh vertices, 1 face, all UV corners (0.25, 0.5).
- Same linear RGBA vertex colors, including Blender's own color-storage
  quantization: approximately (1, 0.124772, 0.250158, 1) at every corner.
- Same texture mapping location (0.125, 0, 0), scale (1, 1, 1), zero rotation.
- Same 2×2 decoded image and first displayed pixel. Native regression compares
  every RGBA byte, not just the displayed first pixel.

SHA-256 of the measured roundtrip GLB:
`4fbead4a92b1993c88d8ce93de6623931aa454350170e7374d2865bfd6d1e330`.

## Repair boundaries

Read each standard supported vertex semantic from the source indicated by
the Draco map: compressed entries come from decoded point attributes;
additional entries use the same validated core accessors as non-Draco
primitives. A compressed attribute's core fallback data is not used when
decoding the extension. Validate that the compressed map is a subset of
the primitive declaration, all attribute counts match the decoded point
count, known semantic shape/component/normalization policies match core
reading, decoded attribute widths match their declarations, and declared
index counts/types agree with the decoded triangles. Non-Draco fallback
behavior, existing limits, flat-normal expansion and existing UV set
retention still apply. Unknown/custom semantics, Draco morph targets,
and existing topology limitations are not expanded by this change.

The regressions exercise real compressed geometry plus core RGB/RGBA,
UV, normal, tangent, JOINTS_0 and WEIGHTS_0 streams; the quad control
checks every expanded vertex against its actual source point index.
Malformed accessor declarations, truncated core payloads and insufficient
vertex budgets fail closed. An optional Draco version with valid core
fallback data works with the decoder enabled or disabled.

## Reproduction

The three original, small synthetic GLB inputs (no external model or
licensed texture) can be reconstructed with:

```sh
blender --background --factory-startup --python crates/tria-assets/fixtures/build_blender_draco_mixed.py
cargo test --locked --offline -p tria-assets --test draco_mixed
cargo test --locked --offline -p tria-assets --no-default-features --test draco_mixed
cargo test --locked --offline -p tria --no-default-features --features assets --test draco_mixed_roundtrip
```

Regenerated with the above Blender version, the three fixtures were
byte-identical to the committed inputs:

- `blender_draco_triangle.glb` (908 B): `02b56462fd51ce25d63ac4578a2a343ec98024595453e182accc98485fb76a3a`.
- `blender_draco_quad.glb` (888 B): `13a7099106060a3f4bf31ab39209e7b80c35f057fa39a7069e9487cf1e0056df`.
- `draco_mixed_uv_color.glb` (1,620 B): `5c23bc8cfa3f5465ac2d68b88c88a2873af588fe96becd519d056b8423fd7dca`.

To write the actual returned GLB for an independent importer, run the
public facade roundtrip used by the regression as a small example:

```rust
use tria::{Imported, export::GlbExport};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let bytes = std::fs::read("crates/tria-assets/fixtures/draco_mixed_uv_color.glb")?;
    let imported = Imported::glb(&bytes)?;
    let out = GlbExport::new(&imported.stage).to_bytes()?;
    std::fs::write("mixed-fixed-roundtrip.glb", out)?;
    Ok(())
}
```

Verification: all 65 default `tria-assets` tests and doctests passed;
five dedicated cases rerun after the final exact float fixture adjustment,
one no-Draco fallback and one minimal-assets facade GLB roundtrip passed.
Strict `cargo clippy --locked --offline -p tria-assets --all-targets -- -D warnings`,
strict Clippy for the minimal facade roundtrip target and workspace
formatting passed. The no-Draco build retains the pre-existing dead-field
warnings for disabled Draco metadata.
