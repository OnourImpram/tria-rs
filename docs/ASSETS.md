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
`primitive.uv_sets` holds all original coordinates. `primitive.mesh.vertices()[i].uv` holds
the selected raw sampling set; each map applies its own `UvTransform` at sampling time.
When UV1 is selected and the asset also supplies UV0, `MeshData::source_uv0` retains the
inactive authored UV0. Direct GLB export restores both streams and writes compatible texture
slots with `texCoord: 1`. This metadata follows CPU morph/skin baking, weld and transform
operations. The weld key includes authored UV0, so its seams are not erased. Merging meshes
with different primary-UV conventions, rebuilding base geometry with smooth normals or
wireframes, or creating simplified LOD geometry (grid/QEM) drops inactive authored UV
metadata instead of inventing coordinates for the new geometry. Wireframes have no texture
coordinates; their base vertices have zero UVs.
QEM with an already-small mesh returns its unchanged clone.
Scene JSON snapshots report the inactive authored UV0 as left out; arbitrary rebuilt meshes
and higher UV sets still require the source Asset for full authoring fidelity. Interpret base-color and emissive RGB as sRGB,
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


## Round 5 asset correctness

- Implicit glTF materials use the format's default factors (metallic and roughness both 1),
  with one shared default resource appended as needed. Authored material indices are unchanged;
  the Wavefront default remains unchanged. Historical resource counts predate this explicit default.
- A default build without KTX2 decoding selects a provided core PNG/JPEG fallback rather than
  an optional Basis source. A texture with an optional AVIF alternative likewise selects the
  provided core source. Required-only unsupported KTX2 still fails before resource resolution;
  required AVIF decoding remains unsupported.
- GLB animation export preserves extended clip duration by holding the final key through the
  requested duration. Cubic extension preserves preceding Hermite segments and zeros the
  tangents on the newly inserted holding segment.
- CPU/GPU animation mode changes preserve draw lists, edited material bindings, layer masks,
  and palette slots owned by other draws. Validation failures leave the previous deformation,
  bindings, weights and palettes intact. App-added draws with the same imported mesh handle
  share its pose; other handles keep their own skin binding. The node's morph weights remain
  a node-wide setting as before.

The R4 red-team cases and added controls are reproduced by
`cargo test --locked -p tria --test red_assets_r4`.


## Native stage image limits and multipart OpenEXR

The explicit `Imported::glb_with_limits` and `Imported::gltf_with_limits` paths apply the
caller-provided image dimension and pixel limits to each decoded stage texture, not just to the parsed asset.
The separate decoded stage texture byte budget accounts for logical RGBA8 views in aggregate,
deduplicated by image, sampler wrapping, color space and opacity policy. Constructing a stage from an
already parsed asset with `Imported::from_asset_with_texture_budget` uses default per-image limits.

`decode_exr` selects the first flat RGB part using the decoder's own channel-selection
predicate, checks that part's dimensions and pixel count before allocating the output, and
does not crop to the dimensions of an earlier non-color part. Earlier depth-only parts and
later unused color parts are not decoded. The aggregate offset-table size of all parts must
fit the encoded input. Unsupported EXR encodings remain errors; these bounds do not promise a
total memory/CPU limit for arbitrary decoder internals.


## Round 7: export shape-key identity and animated weights

`GlbExport::clip` remains the transform-only API. Use `GlbExport::animation` with
`MorphWeightTrack` values to write a morph-only animation or combine weight and transform
channels in one glTF animation. Each track has a node, explicit increasing key times, a target
count, an interpolation mode and flattened scalar weights. CUBICSPLINE stores incoming tangent,
value and outgoing tangent blocks per key, all the same size as the target count.
Invalid/nonfinite keys, duplicate weight channels, nonexistent nodes and arity mismatches
return named export errors. Earlier-ending tracks hold their final value through the clip
duration; the exporter may add a terminal hold key but does not resample the curve.

For a parsed source animation, `Animation::morph_channels` exposes the original decoded
key streams as borrowed views, and `GlbExport::asset_animation(&animation, &nodes)`
binds selected transform and morph-weight channels to an authoring stage. This preserves
the decoded key values and interpolation, including morph-only animations.
The caller must attach unbaked meshes with their original targets, use authored mesh/node
weights, and explicitly bind skins when needed; a CPU-deformed `Imported` stage is not a
full-fidelity authoring snapshot. Missing mappings omit their channels rather than inventing
keys. An existing transform clip's name is unchanged; the combined API takes the desired
glTF animation name explicitly.

Morph target names are exported as the conventional mesh-level `extras.targetNames` array.
Unnamed slots are empty strings, which are read back as unnamed. All primitives of a node
must agree on names for the same target index when both provide a name. This preserves editable
shape-key identity in Blender and other importers that recognize this convention; Blender's
shape-key interface still only represents targets with POSITION changes.

The original synthetic Blender fixture `crates/tria-assets/fixtures/blender_shape_keys.glb`
contains two named position targets (including Unicode and quotes) and a morph-only animation.
A headless Blender 4.5.18 LTS import of the R7 round-trip retained both original target names,
the action name, and the exact sampled weights at frames 1, 13 and 25. The Rust regression
additionally checks raw key arrays and a mixed morph/skin transform clip from the ribbon fixture.

Reproduce using the checked fixture and a local executable (replace the output paths as needed):

```sh
blender --background --factory-startup --python crates/tria-assets/fixtures/build_blender_shape_keys.py -- /tmp/shape_source.glb
cargo run --locked -p tria --example shape_key_reexport -- /tmp/shape_source.glb /tmp/shape_roundtrip.glb
blender --background --factory-startup --python crates/tria-assets/fixtures/inspect_blender_shape_keys.py -- /tmp/shape_source.glb
blender --background --factory-startup --python crates/tria-assets/fixtures/inspect_blender_shape_keys.py -- /tmp/shape_roundtrip.glb
cargo test --locked -p tria --test red_shape_authoring_r7
```

The re-export example demonstrates the geometry and animation of this known unskinned,
untextured fixture, not a general-purpose material, extension or scene conversion pipeline.


## Round 8: immutable shared texture views

Native RGBA textures now share immutable level-zero bytes across cloned sampling views.
Wrapping, filtering, color-space interpretation and derived mipmaps remain independent.
glTF stage construction caches decoded CPU base images by source image and alpha policy,
rather than decoding separately for every wrap/color-space combination. A cached raw
(alpha-preserving) image can derive an opaque view without decoding again; a fully opaque
image can share its storage across both alpha policies. If only an opaque version of a
non-opaque image was retained, a later alpha-preserving request decodes the original bytes
again rather than fabricating discarded alpha.

The explicit image limits still govern each source decode. The aggregate texture-view byte
budget still charges the logical RGBA8 size of each distinct image/wrapping/color-space/alpha
variant (identical views are deduplicated). This is conservative: CPU base storage can now
be smaller than the budget, while GPU resources may still be separate. This change does
not claim reduced GPU residency, share derived mipmaps across views, or bound total process RSS.

The deterministic synthetic [R8 benchmark](evidence/r8_texture_view_benchmark.json)
uses one 1024 × 1024 PNG in nine sampler-wrap combinations. It measured 9 distinct live base
allocations (36 MiB) before and one (4 MiB) after, with the logical 36 MiB budget unchanged.
In six alternating single-view/nine-view imports after a warmup, stage-from-asset median time
for nine views was 468,347 µs before and 43,243 µs after in the debug build on the same shared
executor. These are measurements for this fixture and build, not a general release benchmark.

```sh
cargo run --locked -p tria --no-default-features --features assets --example texture_view_bench
cargo test --locked -p tria --test red_texture_views_r8
cargo test --locked -p tria-render --test shared_texture_views
```

## Round 9: shared GPU animation rest meshes

`Motion::sample_gpu` switches live destinations back to their immutable rest geometry.
Instances of the **same source primitive** now share one CPU rest allocation rather
than cloning every vertex/index/attribute/morph stream into each destination.
`Store::replace_shared` changes one independent live handle to an already-owned
allocation while preserving its provenance, generation, and older snapshots.
Per-node weights, palettes, draw bindings, layer masks and resource handles stay
independent; a CPU sample still bakes and replaces each destination independently.
Different source primitives are not merged merely because their vertices match.

The logical deformed-vertex and other import limits are unchanged. Shared CPU
stream storage is not a claim of reduced GPU upload/residency or render frame time.
In the [synthetic R9 benchmark](evidence/r9_rest_mesh_benchmark.json), one 2,145-vertex
skinned/morphed sphere source is referenced by 64 nodes with independent palettes.
The transition retained 64 rest mesh payload allocations before (14,029,824 bytes)
and one after (219,216 bytes), saving 13,810,608 bytes of unique CPU stream storage
(98.44%) while preserving all logical vertex data and 64 independent palettes.
Software-reference rendering of the two-instance CPU-baked and GPU-rest poses at
the same time was pixel-exact. Raw switch timings are included but noisy; no general
latency speedup is claimed.

```sh
cargo run --locked -p tria --no-default-features --features assets --example rest_mesh_bench
cargo test --locked -p tria --test red_rest_mesh_r9
cargo test --locked -p tria-render --lib store::tests
```
