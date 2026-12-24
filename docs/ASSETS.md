# Importing meshes, scenes and motion

Run these commands from the repository root. The inspector defaults to the original brass orrery.
Its JSON counts geometry once per mesh resource. The `mesh_instances` count describes the chosen
scene. Add `--exercise` to decode available images and sample animation and deformation.

```sh
cargo run --locked -p tria-assets --example inspect_asset -- --exercise
cargo run --locked -p tria-assets --example inspect_asset -- \
  crates/tria-assets/fixtures/ribbon.glb --exercise
cargo run --locked -p tria-assets --example inspect_asset -- \
  crates/tria-assets/fixtures/wayfinder.obj \
  wayfinder.mtl=crates/tria-assets/fixtures/wayfinder.mtl
```

## Choose a boundary

Use `tria::Imported::glb(bytes)`, `tria::Imported::gltf(json, resolver)` or
`tria::Imported::obj(text)` for a renderable stage.
Use `tria::assets` or the `tria-assets` crate directly to control resource resolution,
inspect a hierarchy, select a different scene, or defer image decoding. Pass a parsed asset
to `tria::Imported::from_asset(&asset)` when ready for the renderer.

```rust
use tria_assets::{AssetError, Limits, load_gltf_with};

fn load(bytes: &[u8], geometry: &[u8]) -> Result<tria_assets::Asset, AssetError> {
    let limits = Limits { max_vertices: 250_000, ..Limits::default() };
    load_gltf_with(bytes, limits, |uri| {
        (uri == "model.bin").then_some(geometry)
    })
}
```

Resolvers receive the exact source string. Match against an allowlist or a controlled asset
store. The parser opens no files, makes no requests and performs no path or URL normalization.
A missing geometry buffer is an error. An unresolved image stays an `Image::External` until
decoding is requested. A missing OBJ library leaves named slots with default factors and adds
a warning. In a browser, fetch allowed resources before entering the synchronous importer.

`asset.instantiate()` chooses the default glTF scene, then the first scene. When the source
declares no scenes, it uses the roots of the node forest. A file with geometry but no nodes
keeps the meshes available to applications without inventing scene nodes. Use
`asset.instantiate_scene(index)` to choose another scene. Each instance gets independent
node IDs. `instance.nodes` maps source indices to live IDs. `instance.bindings` pairs an ID
with a reusable mesh index. If the scene has moved into a stage, use
`animation.clip_for_nodes(&imported.nodes)` and `skin.bind_nodes(&imported.nodes)`.

## Supported import surface

| Input | What is preserved | Boundary |
|---|---|---|
| Wavefront OBJ | Objects/groups, material batches, positive and relative position/UV/normal indices, optional RGB(A), UV seams, explicit normals and smoothing groups | Polygon faces only. Each `o` or `g` starts a mesh and each `usemtl` starts a primitive. Smoothing spans UV seams within a batch. The fourth position weight is ignored. No continuation lines or free-form geometry. |
| OBJ polygons | Dominant-plane ear clipping for simple concave polygons. Face winding is preserved. Normals are generated when absent | Author planar, non-self-intersecting faces with at most 256 corners. Degenerate triangles can have a zero normal. |
| MTL | `newmtl`, `Kd`, `Ke`, `d`, `Tr`, `Pr`, `Pm` and unadorned `map_Kd` | Whitespace separates library names. Texture option strings, spectral colors and alternate lighting models are ignored. Map names are resolved verbatim. |
| glTF 2.0 / GLB 2 | JSON, BIN chunks, base64 data URIs and caller-supplied sidecars. Float, normalized and sparse accessors, packed or interleaved vertex data. Unsigned 8/16/32-bit indices | Triangle lists, strips and fans, lines and points. Draws without normals expand to per-face vertices, including aligned color, UV, skin and morph streams. Missing POSITION bounds are tolerated. |
| Nodes | TRS, decomposable column-major matrices, scene selection, shared mesh resources, instance TRS expansion | Sheared, projective or singular matrix decompositions fail. Instanced nodes generate child nodes sharing one mesh. This carries no guarantee about draw-call batching. Custom instance attributes are ignored. |
| Materials | Metallic-roughness, emissive, alpha mode/cutoff, unlit, double-sided flag, five texture slots with wrapping modes, and the factors of the material extensions below | Textures of the material extensions are not used. Those of `KHR_materials_specular` and `KHR_materials_anisotropy` give a warning. Filter modes of samplers are ignored, textures are always smooth. |
| Textures | PNG, JPEG, WebP and TGA to unpremultiplied RGBA8 on request. KTX2 with BasisLZ or UASTC with the feature `ktx2` of `tria-assets`. UV sets are retained, and every map keeps its own UV transform | No AVIF decoder. A file with `EXT_texture_avif` parses, but its textures fail to decode. No ICC profiles. The GPU renderer makes the mipmaps. |
| Lights | Directional, point and spot lights of `KHR_lights_punctual`. The first directional light becomes the sun | The lights take the place that their nodes have at import and do not follow them. |
| Environment images | `decode_hdr` for Radiance `.hdr` and `decode_exr` for OpenEXR give linear pixels for `IblData::from_equirectangular_hdr` | |
| Motion | Translation, rotation, scale and morph weights with STEP, LINEAR or CUBICSPLINE. Four joint indices and weights per vertex. Identity fallback for omitted inverse binds | Position and normal morph offsets only. The first influence set is normalized. Additional joint sets warn. The CPU skinning path needs an invertible palette. |

The importer reads these extensions within the limits above:

- Materials: `KHR_materials_unlit`, `_clearcoat`, `_sheen`, `_ior`, `_iridescence`, `_transmission`,
  `_emissive_strength`, `_specular` and `_anisotropy`
- Geometry: `KHR_mesh_quantization`, `EXT_mesh_gpu_instancing`, `EXT_meshopt_compression`, and
  `KHR_draco_mesh_compression` with the feature `draco`, which is on by default
- Textures and lights: `KHR_texture_transform`, `EXT_texture_webp`, `KHR_lights_punctual`, and
  `KHR_texture_basisu` with the feature `ktx2`, which is off by default

Unknown required extensions are rejected before sidecars are requested. Unknown optional extensions
add a warning. Cameras, custom attributes and extras have no destination here. A second UV set is kept in the
mesh. All maps of a drawable primitive are read with one UV set. A map on an incompatible or missing set is left out with a warning for that drawable; other instances of the material keep compatible maps. This importer checks
consumed data and references. Use a full glTF validator for conformance auditing.

Tria uses a right-handed, Y-up scene, column vectors and local translation × rotation × scale.
The importer converts glTF XYZW rotations to scalar-first quaternions. UVs start at the top
left. OBJ texture V is converted to `1 - v`. glTF texture V is unchanged. For glTF,
`primitive.uv_sets` holds original coordinates. `primitive.mesh.vertices()[i].uv` holds the original UV0 coordinates; the binding selects the supported raw UV set for a drawable. Each map applies its own `UvTransform` at sampling time, rather than baking transforms into shared vertices. Interpret base-color and emissive RGB as sRGB,
and normal, occlusion and metallic-roughness samples as data.

## Motion order and a numerical check

Bind the clip and skin once per selected scene. Apply transforms, evaluate morph weights
against the rest mesh, then deform the morphed vertices. Sampling an already deformed mesh
would accumulate errors across frames. The [ribbon integration test](../crates/tria-assets/tests/gallery.rs)
checks the following path at three times.

```rust
use tria_animation::Playback;
use tria_assets::load_glb;

fn ribbon(bytes: &[u8], t: f32) -> Result<tria_geometry::MeshData, Box<dyn std::error::Error>> {
    let asset = load_glb(bytes)?;
    let mut instance = asset.instantiate()?;
    let id = instance.nodes[1].ok_or("missing ribbon node")?;
    let source = &asset.meshes[0].primitives[0];
    let animation = &asset.animations[0];
    let clip = animation.clip(&instance)?.ok_or("missing transform track")?;
    let skin = asset.skins[0].bind(&instance)?;
    clip.apply(&mut instance.scene, t, Playback::Once)?;
    let weights = animation.weights_at(1, t, Playback::Once)?.ok_or("missing weights")?;
    let shape = source.morphed(&weights)?;
    let influences = source.influences.as_deref().ok_or("missing joints")?;
    Ok(skin.deform(&instance.scene, id, &shape, influences)?)
}
```

The fixture has a fixed left edge, an end joint moving one unit upward and a morph lifting
the middle column toward the camera. The middle vertex is influenced equally by both joints.

| Time in seconds | Vertex 0 | Vertex 4 | Vertex 5 |
|---|---|---|---|
| 0 | (−1, −0.5, 0) | (0, 0.5, 0) | (1, 0.5, 0) |
| 0.5 | (−1, −0.5, 0) | (0, 0.75, 0.5) | (1, 1, 0) |
| 1 | (−1, −0.5, 0) | (0, 1, 1) | (1, 1.5, 0) |

When no weight channel is active, use the node's authored override or the mesh's default
weights. `Animation::clip` returns `None` for morph-only animations. Weight sampling still
works. For repeated playback `weights_at` uses the same duration as the bound transform
clip, even when the longest source channel affects only weights.

## Resource budgets

| Default limit | Scope |
|---|---|
| 64 MiB | Source bytes |
| 128 MiB | Sum of referenced buffers, MTL libraries and retained encoded images. An embedded image is charged again when copied out of a buffer. |
| 2,000,000 vertices | Cumulative output across primitives. glTF charges the greater of source and expanded counts per primitive. OBJ source tables also have this per-table limit. |
| 6,000,000 indices | Cumulative triangle indices after strip/fan conversion |
| 3,000,000 samples | Animation times and outputs, inverse binds, morph vertices and additional UV sets |
| 500,000 entries | JSON structural token budget, instance expansion budget and OBJ metadata budget |
| 8,192 per dimension and 16,777,216 pixels | Per-call image decoding limit. Use `decode_texture_with_limits` to override it independently of parsing. |

JSON nesting has a hard depth cap of 64. OBJ ear clipping also has a cumulative work cap.
The limits constrain specific data structures. They do not bound total process memory or
CPU time. Caller allocations, temporary arrays, decoder internals, scene instances and
renderer uploads add to the cost. For hostile public uploads, impose request, process
memory and time budgets outside the importer and keep each resolver restricted.

## Fixtures and reproducibility

The [fixtures directory](../crates/tria-assets/fixtures/) contains original models.
`build_gallery.py` generates an engraved brass orrery with a procedural 512 × 256 PNG.
The node named `Atlas` rotates around its own Y axis under a tilted parent.
`build_ribbon.py` creates the skin and morph check. Both use Python's standard library.
The Wayfinder OBJ and MTL exercise negative indices and a concave polygon.
The gallery has 12 nodes, 9 mesh resources, 7 materials and 36,552 triangles.

```sh
cargo test --locked -p tria-assets --all-targets
cargo test --locked -p tria-assets --doc
cargo clippy --locked -p tria-assets --all-targets -- -D warnings
```

See the [archive compatibility report](ASSET_CORPUS.md) of version 0.3 for per-file results on the
separate reference ZIP. No bytes from the third-party model collection are included.

## Format references

- [Khronos glTF 2.0 specification, sections 3–5](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html)
- [Texture transform extension](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_texture_transform/README.md)
- [Mesh instancing extension](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Vendor/EXT_mesh_gpu_instancing/README.md)
- [Wavefront OBJ reference](https://paulbourke.net/dataformats/obj/)

## Round 4 asset boundary

CPU tangent morphs preserve the tangent handedness, and GLB export scales the tangent delta with the base tangent normalization. A tangent morph requires a base tangent. Native nearest sampling exports a nearest sampler; the current glTF importer warns and uses linear sampling for non-default filters. A drawable still uses one UV set.
