> Record of version 0.3.0-alpha.1. Version 1.0.0 opened more of these files, for example with Draco, see its [report](THREEJS_V1_BENCHMARK_REPORT.md). What the importer reads now is in [ASSETS.md](ASSETS.md).

# Asset compatibility on the supplied reference archive

The December 15, 2026 run used the 378,711,180-byte ZIP in the [source audit](THREEJS_SOURCE_AUDIT.md).
Its SHA-256 was `a0c306829305cd4a2a38dea1e9befb10a5f95314274250894680e3f3005053a7`.
All 72 matching paths were included, including duplicate models in different directories.
No external model or texture bytes are redistributed.

| Source suffix | Files | Imported and instantiated | Also completed the exercise run | Unsupported at import | Invalid at import |
|---|---:|---:|---:|---:|---:|
| GLB | 47 | 28 | 28 | 18 | 1 |
| glTF JSON | 16 | 16 | 16 | 0 | 0 |
| OBJ | 9 | 9 | 8 | 0 | 0 |
| **All** | **72** | **53** | **52** | **18** | **1** |

The [import run](evidence/assets_static.json) loaded the default scene, resolved available
sidecars and evaluated world transforms. Across the 53 accepted files it counted 947,638
triangles in mesh resources. Instances do not multiply this count.

The [exercise run](evidence/assets_exercise.json) also decoded available encoded images once
per image index and file, sampled transform clips at their midpoint, sampled the first
applicable weight channel per morphing node, and applied local morphs before CPU skinning.
The 52 successful paths covered 134 image decodes across 24 files, 38 skinned primitives
across 13 files and 14 morphed primitives across 8 files. The `samples` field counts
transform clip applications and weight evaluations, which can both occur in one animation.
These checks do not compare rendered images or establish complete format support.
The inspector skips unresolved external images. Check warnings and texture counts before
assuming every referenced image was present.

## Selected checks

| Path suffix | Observed result |
|---|---|
| `DamagedHelmetGpuInstancing.gltf` | 64 mesh instances share one 15,452-triangle mesh. The exercise run decoded five images. |
| `RobotExpressive.glb` | 14 animations, two skins, four deformed primitives and three morphed primitives |
| `Soldier.glb` | Four animations and two skins. The importer tolerates a redundant animation byte stride when it exactly equals the packed element width. |
| `SheenChair.glb` | Seven images decoded. Texture coordinate transforms are imported. Optional sheen and material variant extensions produce warnings. |

## Rejections

- The first unsupported feature was Draco mesh compression in 13 files, meshopt compression
  in two, AVIF in one, Basis Universal in one and a line primitive in one. Several files
  require multiple unsupported extensions. Each file contributes to one category.
- `PrimaryIonDrive.glb` has duplicate key times. Independently reading little-endian
  float32 values from animation accessors 33 and 35 found 189 adjacent equal timestamp
  pairs in each. For example, keys 2 and 3 both contain approximately 0.05 seconds.
  The importer rejects non-increasing key times under
  [glTF section 5.8.1](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#animation-sampler-input).
- The mesh in `windmill_2/windmill.obj` loaded. Its MTL selects a TGA color map,
  outside the PNG/JPEG/WebP decoder subset. The exercise run records this additional
  unsupported path.

## Reproduce

Use the same ZIP and a local release build. The script creates temporary files with
generated names and selects referenced sidecars inside the archive. It does not run
code from the archive. Python 3.11 and the workspace Rust toolchain suffice.

```sh
cargo build --locked --release -p tria-assets --example inspect_asset
archive='/path/to/three.js-dev(1).zip'
python3 scripts/check_asset_archive.py "$archive" \
  --binary target/release/examples/inspect_asset \
  --baseline docs/evidence/assets_static.json
python3 scripts/check_asset_archive.py "$archive" \
  --binary target/release/examples/inspect_asset --exercise \
  --baseline docs/evidence/assets_exercise.json
```

A baseline comparison checks the archive digest, every individual outcome, warnings
and numeric fields. Success means the recorded results were reproduced, including
the explicit rejections. For a different archive, replace `--baseline PATH` with
`--report NEW_PATH`. Without a baseline the script exits nonzero on invalid input
or unexpected errors and still records the results. Unsupported features have their
own status.

See [the import guide](ASSETS.md) for API behavior, limits and the original fixtures.

## Rendering imported GLBs through the public API

A separate [screen test](evidence/screen.json) took all 28 successfully imported binary glTF paths from the static sweep. For every source, the probe loaded it through `Imported::glb`, centered a perspective camera on the evaluated bounds, drew the rest state, and sampled each clip at its midpoint. All 60 CPU frames at 192 × 144 contained pixels with positive alpha against a transparent clear. The probe exits with failure on empty output, a missing mesh, a broken pose, or a render error. Bounds are recomputed per pose. Nonempty output does not prove that every animation channel, light or surface matches another renderer.

```sh
cargo build --locked --release -p tria --example check_glb
python3 scripts/screen_corpus.py "/path/to/three.js-dev(1).zip" --report dist/screen.json
```

The OBJ exercise's TGA sidecar deserves a separate note. The diffuse file in the ZIP declares an uncompressed 2,048 × 2,048 image at 24 bits per pixel with no ID field or palette. Including the header and its existing 26-byte footer, that layout needs at least 12,582,956 bytes. The entry contains 12,582,499 bytes. Even a TGA decoder would need to address that short payload. The importer reports the unsupported encoding without attempting a repair.
