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
inspect a hierarchy, select a different scene, or defer image decoding. A parsed
`Asset` retains source indices and decoded geometry; a live `Imported` stage
selects rendering resources, decodes referenced supported stage textures, and may bake deformation.
Pass a parsed asset to `tria::Imported::from_asset(&asset)` when ready for the
renderer. Use the lower-level Asset rather than the renderer's live snapshot
when preserving authoring data is the objective.

`Imported::glb` expects a standalone GLB with embedded resources. For a GLB or JSON
glTF with sidecars, `load_gltf_with` accepts borrowed resource bytes and
`load_gltf_from` accepts borrowed or owned bytes, using the caller's resolver.
The facade's `Imported::gltf` takes a JSON string and owned resolver bytes.
`Imported::obj` takes text alone; use the lower-level `load_obj_with` to resolve MTL
and image sidecars.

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
Embedded data URIs must use standard Base64. In glTF buffer and image URI bodies,
percent escapes with two hexadecimal digits (either case) are decoded once before
strict Base64 decoding. The cumulative decoded resource budget counts actual decoded
bytes, not the longer URI spelling, and is checked before allocating normalized text.
Malformed escapes, invalid Base64 including URL-safe substitutions or whitespace, and
recursive escaping are rejected. Header/media policy and exact external resolver strings
are unchanged. A missing geometry buffer is an error. An unresolved image stays an `Image::External` until
decoding is requested. A missing OBJ library leaves named slots with default factors and adds
a warning. In a browser, fetch allowed resources before entering the synchronous importer.

For applications that acquire dependencies asynchronously, first call
`tria_assets::inspect_gltf_dependencies(bytes, limits)` on JSON glTF or GLB bytes.
It shares the importer's source/metadata budgets and required-extension check, and returns
unique external URI strings in first-occurrence order (buffers, then images), with no
URI normalization or network access. Every external buffer needed by the importer
contributes to the logical byte lower bound even if its URI is repeated. A GLB's embedded
BIN buffer also contributes its declared length; its index, length and zero padding are
checked. Embedded resources are not listed or decoded. Parent buffer indices, declared
spans and stride agreement for meshopt are checked before resolving resources. The
`KHR_meshopt_compression` Release Candidate also validates declared compressed layouts
and fallback ownership. URI-less meshopt fallback placeholders are skipped, including
untagged placeholders used exclusively as compressed view parents when every applicable
extension namespace is required. A proven KHR-tagged external fallback is omitted from
the dependency list, while actual GLB BIN data remains subject to length, padding and
byte limits. The legacy EXT tagged-URI policy is unchanged. This metadata preflight is
not full validation; actual resource lengths, accessors and other import limits are still
checked on load, and image decoding has separate limits. The asset-enabled Web SDK's asynchronous `models.load(url)` uses this preflight for
both JSON glTF and GLB, including files with a mixture of embedded and external resources.
Direct synchronous `models.loadGlb(bytes)` remains a standalone import without a resolver.

`asset.instantiate()` chooses the default glTF scene, then the first scene. When the source
declares no scenes, it uses the roots of the node forest. A file with geometry but no nodes
keeps the meshes available to applications without inventing scene nodes. Use
`asset.instantiate_scene(index)` to choose another scene. Each instance gets independent
node IDs. `instance.nodes` maps source indices to live IDs. `instance.bindings` pairs an ID
with a reusable mesh index. If the scene has moved into a stage, use
`animation.clip_for_nodes(&imported.nodes)` and `skin.bind_nodes(&imported.nodes)`.

### Explicit authored glTF scene selection (load time)

For a multi-scene JSON glTF or GLB, select the renderer's initial hierarchy by
zero-based **source scene ordinal**, not by name. Duplicate and empty names and
an explicitly empty scene are legal choices. A file with no authored scenes has
no explicit ordinal, even though the existing default import can instantiate its
implicit root forest. Omitting selection preserves the existing default/first/
implicit behavior.

For memory-only standalone glTF or GLB bytes:

```rust
use tria::{Imported, assets};

fn choose_scene(bytes: &[u8], ordinal: usize) -> Result<Imported, Box<dyn std::error::Error>> {
    let parsed = assets::load_gltf_with_scene(bytes, assets::Limits::default(), ordinal, |_| None)?;
    Ok(Imported::from_parsed_gltf_scene(&parsed, ordinal)?)
}
```

Use `assets::inspect_gltf_dependencies_with_scene(bytes, limits, ordinal)` before
acquiring sidecars and supply borrowed or owned bytes through the loader's
resolver. The ordinal is checked against the source scene array before any
resolver runs. `ParsedGltf::authored_scene_count()` counts authored scenes only;
the complete parsed asset, its default scene, metadata and resource ordering
are retained. This includes the authored camera definitions in source order;
an excluded source camera node has no live node binding in the selected
instance. No camera is implicitly activated. The preflight returns the
existing complete document dependency list, not a selected-scene-only
download plan. All existing source, metadata,
resource and stage limits still apply. `Imported::from_parsed_gltf_scene`
instantiates the selected hierarchy without changing the parsed default and
rejects a `ParsedGltf` with an active material variant.

The asset-capable Web entry accepts `ModelOptions.sceneOrdinal` on
`models.loadGlb`, `models.loadGltf` and `models.load`. It must be a primitive
integer in the unsigned 32-bit range; an out-of-range authored ordinal is denied
by native preflight before sidecar reads. It cannot be combined with
`materialVariant` and is captured once before asynchronous source/dependency
I/O. A URL load may still fetch the source to learn its scene count and uses
the final retrieval URL for relative sidecars after redirects. The asset-free
entry has no model API; `loadGlb` remains standalone and OBJ has no glTF scene
ordinal option. Selected live model instances own independent stage resources
and can be removed independently under the existing ownership rules.

This is not runtime scene switching, excluded-resource pruning, or a new
skin/animation equivalence guarantee. Ordinary GLB export remains a snapshot of
the current stage, not a reconstruction of the original multi-scene document.
The scoped corrected evidence includes native debug/release core and asset-enabled
raw checks (eight healthy and twelve desired tests), eight actual Web tests in
both full source and installed suites with thirteen complete frame/GLB marker
rows, and independent exact same-host selected/reference and denial checks. The
pinned Three.js r188 comparison covers two ordinary authored-scene metadata,
root-order and transform references only, not malformed-file, skin, animation,
renderer or export-byte parity.

## Supported import surface

| Input | What is preserved | Boundary |
|---|---|---|
| Wavefront OBJ | Polygon faces, explicit polylines and point elements, objects/groups, material batches, positive and relative position/UV/normal indices, optional RGB(A), UV seams, explicit face normals and smoothing groups | Each `o` or `g` starts a mesh; each material or face/line/point topology change retires a primitive. Generated face smoothing spans UV seams, material and topology batches inside the same mesh (`o` or `g` boundary). The fourth position weight is ignored. Point elements are position-only references. Backslash immediately before LF or CRLF (outside comments) joins a logical statement. No implicit vertex-only point clouds or free-form geometry. |
| Binary and ASCII STL | Native `parse_stl` and Web `engine.geometries.fromStl(bytes)` retain indexed positions, flat/fallback normals and explicit Magics-style binary facet colors in linear RGBA when the header contains a complete `COLOR=RGBA` marker | Web source bytes limited to 8 MiB, independent static geometry only. Unmarked/partial-marker binary and ASCII files remain colorless. No inferred VisCAM/SolidView convention or automatic material blending; explicit bounded Magics-style export is described below. |
| Ordinary PCD v0.7 | Native `tria_geometry::parse_pcd(bytes)` reads bounded ASCII, uncompressed little-endian binary or LZF field-major `binary_compressed` ordered points with complete F32 xyz, optional complete F32 normals, and at most one packed color field: opaque U32/F32 `rgb` or U32 `rgba` with linear alpha | Entire file up to 8 MiB, ASCII header up to 16 KiB, 250,000 points, compressed decoded bytes up to 7,000,000 with exact size-prefix and token validation, scalar size 4/count 1, arbitrary admitted field order, positive WIDTH × HEIGHT = POINTS (checked), omitted or identity VIEWPOINT. Organized grids flatten in original row-major order; no grid metadata, nonidentity pose, unknown fields, mixed rgb/rgba fields, extra RGB high byte, automatic scene/URL/splat loading. Explicit bounded local PCD export is described below. |
| Ordinary headerless ASCII XYZ or XYZRGB | Native `tria_geometry::parse_xyz(bytes)` and Web `engine.geometries.fromXyz(bytes)` read finite decimal xyz or xyz plus opaque unsigned sRGB byte triples into owned ordered points. | Complete source up to 8 MiB, each physical line up to 4096 bytes excluding its LF/CRLF terminator, 1–250,000 data rows of uniform width 3 or 6. Space, tab, blank lines, full-line comments and final unterminated line only. Identity indices, no welding, zero normals/UVs, optional linear RGBA; no header, arbitrary attributes, implicit format/scene/URL/splat inference. |
| Ordinary legacy VTK 2.0/3.0 triangle POLYDATA | Native `tria_geometry::parse_vtk(bytes)` and Web `engine.geometries.fromVtk(bytes)` read ASCII or big-endian binary F32 positions, ordered indexed triangles, optional complete authored F32 normals and opaque point RGB. | Complete source up to 8 MiB, structural lines up to 4096 bytes, title up to 256 bytes, numeric tokens up to 64 bytes, 1–250,000 vertices and triangles each; exactly three indices per triangle. No welding, triangulation, XML, other cell types, arbitrary attributes, implicit scene/material/URL or format inference. |
| Ordinary single-model MagicaVoxel VOX 150/200 | Native `tria_geometry::parse_vox(bytes)` and both CPU-capable Web entries’ `engine.geometries.fromVox(bytes)` convert one explicit local model to owned centered Y-up exposed unit-face triangles with outward normals, zero UVs and opaque linear vertex RGBA. | Exact shallow `MAIN` / `SIZE` / `XYZI` and optional `RGBA`, 8 MiB source, dimensions 1–256, at most 4,194,304 cells, 250,000 unique occupied voxels and 62,500 exposed quads (250,000 vertices and 375,000 index items). No interior faces, greedy meshing, multi-model scene graph, palette remapping, material, animation, implicit node/material creation, URL or format inference. |
| Ordinary ASCII and binary PLY | Native `parse_ply`, opt-in `parse_ply_with_limits`, and Web `engine.geometries.fromPly(bytes)` retain supported geometry/topology, authored normals, UVs, linear vertex RGBA and face seams | Fixed Web 8 MiB exact source view plus separate logical header/record/scalar/index/vertex budgets; static geometry only. No automatic materials, texture lookup or Gaussian-splat inference. |
| Bounded ordinary local binary PLY export | Native `to_ply_bounded(mesh, max_bytes)` and both CPU-capable Web entries' `engine.geometries.exportPly(id, maxBytes)` return owned little-endian file bytes with stored positions, normals, file-oriented primary UV, optional float sRGB RGB/linear alpha, ordered nonempty triangle faces or exact identity-indexed nonempty points | Entire file up to 8 MiB, 250,000 stored vertices and 750,000 index items; checked/fallible file allocation. Reject lines, empty triangles, nonidentity point indices, tangent/extra UV/skin/morph streams and out-of-[0,1] linear RGBA rather than silently dropping/clamping. Historical native `to_ply` behavior stays unchanged. Local geometry only, no scene/material/pose, URL/download or arbitrary PLY round-trip parity. |
| Bounded explicit edge-only local binary PLY export | Native `to_ply_edges_bounded(mesh, max_bytes)` and both CPU-capable Web entries' `engine.geometries.exportPlyEdges(id, maxBytes)` return owned little-endian PLY with all stored positions, normals, file-oriented primary UV, optional float sRGB RGB/linear alpha and ordered uint `vertex1` / `vertex2` pairs including unused vertices, repeated/reversed pairs and self pairs. | Required complete file cap 0–8 MiB, at most 250,000 stored vertices and 750,000 index items, checked extent and fallible output reserve. Only nonempty LineList; no extra vertex streams, out-of-range linear RGBA, per-edge attributes, mixed topology, scene/material/pose or network/download. The existing ordinary PLY and STL writers still reject lines. |
| OBJ polygons | Dominant-plane ear clipping for simple concave polygons. Face winding is preserved. Normals are generated when absent | Proper crossings between nonadjacent boundary edges in the dominant-plane projection are rejected before ear clipping. At most 256 corners, separate cumulative pair and triangulation work budgets. Degenerate triangles can have a zero normal. Author planar, non-self-intersecting faces. |
| MTL | `newmtl`, `Kd`, `Ke`, `d`, `Tr`, `Pr`, `Pm`, and `map_Kd` / `map_Ke` / `norm` and standalone `map_d` with unadorned names or complete three-component `-s` / `-o` prefixes | Whitespace separates library names. Other map options, shorter option forms, scalar height bump maps, spectral colors and alternate lighting models are ignored. Accepted map-name remainders are resolved verbatim. Paired diffuse/dissolve maps retain prior diffuse behavior with the dissolve map omitted. |
| glTF 2.0 / GLB 2 | JSON, BIN chunks, standard Base64 data URIs (including once-percent-escaped bodies) and caller-supplied sidecars. Float, allowed normalized-integer and sparse accessors, packed or interleaved vertex data. Unsigned 8/16/32-bit indices | Triangle lists, strips and fans, line lists/loops/strips and points. Triangles without normals expand to per-face vertices, including aligned color, UV, skin and morph streams. Missing POSITION bounds are tolerated. |
| Nodes | TRS, decomposable column-major matrices, scene selection, shared mesh resources, instance TRS expansion | Sheared and projective matrices, and singular matrices without a valid surviving orthonormal basis, fail. Affine matrices with exact zero-scale columns are accepted when the remaining columns form a representable TRS; the missing directions have a deterministic rotation completion, since their original rotation/signs cannot be recovered. This preserves the local matrix within float tolerance, not new rendering of singular draws or singular camera/skin activation. Instanced nodes generate child nodes sharing one mesh; an explicit authored node-wide initial morph-weight override is retained on those children, and a shared authored morph animation is sampled without duplicating key data. Instanced skinning, independent per-instance weights and independent per-instance animation are not added. Renderer-aware glTF import retains the bounded FLOAT VEC3 linear RGB `_COLOR_0` convention for triangle groups; other custom instance attributes are ignored. This is import/playback support, not automatic EXT animation re-export. No draw-call batching guarantee. |
| Authored cameras | Native filter-aware glTF/GLB parse retains perspective and orthographic projection definitions, names and original node references (including shared/unbound resources) | Explicit finite native activation from a live selected scene node. Explicit native authored resource/binding GLB re-export; no automatic camera selection, Web camera API, infinite native perspective or sheared/singular pose activation. |
| Materials | Metallic-roughness, emissive, alpha mode/cutoff, unlit, double-sided flag, five texture slots with wrapping and per-slot UV transforms, bounded complementary UV0/UV1 sampling for triangle normal, metallic-roughness, AO and emissive slots, and the factors of the material extensions below | Extension textures are not rendered; specular and anisotropy extension textures warn. The stage uses the maximum iridescence thickness and approximates transmission, not full physical refraction. Filter-aware native and Web model imports preserve explicit NEAREST/NEAREST and LINEAR/LINEAR level-zero sampling. Other unsupported non-default, mixed or mip filter pairs warn and fall back to the existing linear policy. The wrapping-only Asset route still uses linear. |
| Textures | PNG, JPEG, WebP and supported TGA to RGBA8 on request. The native memory decoder also accepts ordinary Windows BMP24/BMP32 and single-level legacy DDS DXT1/BC1, DXT3/BC2, DXT5/BC3, or tightly packed BGR24/BGRA32; these are not glTF image extensions. Opt-in `ktx2` supports RGBA8, LDR BasisLZ/ETC1S and UASTC. Low-level assets retain UV coordinates and encoded images | No AVIF decoder in the asset crate (optional supported core fallback works). Explicit KTX2 orientation is normalized only for non-supercompressed, non-array 2D RGBA8; no general color-profile or KTX alpha normalization guarantee. See the texture path table below. |
| Lights | Directional, point and spot lights of `KHR_lights_punctual`. The first directional light becomes the sun | Lights take their nodes' world pose at import and do not follow animation. The native stage substitutes range 100 for an omitted point/spot range. |
| Environment images | `decode_hdr` for Radiance `.hdr` and `decode_exr` for OpenEXR give linear RGB `f32` pixels for `IblData::from_equirectangular_hdr` | HDR flat, bounded legacy whole-pixel repeat and adaptive-RLE scanlines with existing Y-major sign orientations; EXR first compatible flat RGB part only, no deep data or alpha output. |
| Motion | TRS and morph weights with STEP, LINEAR or CUBICSPLINE. Position, normal and tangent morph offsets; conventional `extras.targetNames` names. Four joint indices and weights per vertex. Omitted inverse binds use identity; a longer accessor uses its joint prefix | Tangent morphs require base tangents and are held on `Primitive::mesh.morph_targets()` alongside target names. First influence set normalized; additional joint sets warn. CPU skinning needs an invertible palette. |

### Native ordinary PCD point-cloud import

`tria_geometry::parse_pcd(&bytes)` reads an explicit bounded ordinary PCD v0.7
cloud from caller-owned bytes. The admitted header uses `VERSION .7` or
`0.7`, unique scalar `FIELDS`, `SIZE 4`, `TYPE F` for xyz and optional complete
`normal_x` / `normal_y` / `normal_z`, and either optional `rgb` of
`TYPE U` or `F`, or optional `rgba` of `TYPE U` only (not both),
`COUNT 1` (or omitted COUNT), positive `WIDTH`, `HEIGHT` and `POINTS` with
checked `WIDTH × HEIGHT = POINTS`, and an omitted or identity `VIEWPOINT`.
This admits both ordinary flat clouds and consistent organized grids (up to
250,000 points); zero dimensions, overflow, mismatched shapes and over-cap
counts are rejected before body decoding. Unknown fields and header declarations
are rejected instead of silently discarding them. The supported `DATA` values
are `ascii`, uncompressed little-endian `binary`, and LZF
`binary_compressed`. Complete ASCII field/row or binary byte counts are
required. Compressed input contains two little-endian U32 sizes followed by
exactly the declared encoded payload; the decoded extent must equal the
point count times the admitted scalar field stride. The bounded LZF token
stream is checked for complete input, exact decoded output and valid previous
history before fallibly reserving the decoded buffer (at most 7,000,000
bytes). Compressed fields are stored column-major rather than interleaved
per point; both forms produce the same ordered geometry. The ASCII header,
including DATA newline, is capped at 16 KiB; the complete source at 8 MiB;
the point count at 250,000. Output streams are reserved fallibly after the
header, count and body shape/size are validated. A nonfinite position, normal
or float RGB value, or a malformed field, fails without returning a partial
mesh. Unsigned rgba ASCII words must be valid U32 integers; their high bits
are not interpreted as F32 or subjected to float finiteness checks.

The result is an independent `MeshData` with `PointList` topology, identity
indices in original record order, zero UVs, zero normals when absent, and
optional linear RGBA colors. Organized input is flattened in original
row-major order, including distinct coincident samples; no resampling,
reordering or retained grid dimensions. The existing bounded binary exporter
still writes a flat cloud (`WIDTH = POINTS`, `HEIGHT 1`).
Scalar float RGB text is interpreted as its F32
bit pattern, not its numeric magnitude; binary and scalar unsigned RGB words
retain the low 24 packed `0xRRGGBB` bits converted from sRGB, with alpha 1. A
nonzero high byte is outside this explicit opaque subset and rejected.
Explicit scalar U32 `rgba` follows the PCL PointXYZRGBA packed convention:
`0xAARRGGBB` (little-endian bytes B, G, R, A). RGB is converted from sRGB
to linear vertex color, while alpha is linear A/255 and not premultiplied.
Even an alpha-zero sample retains its represented RGB. Both packed color
fields cannot occur together; the seven-field and decoded-byte limits
are unchanged. This is import-only: the existing bounded PCD exporter
rejects nonopaque alpha and writes only opaque RGB. An imported all-opaque
RGBA cloud can use that canonical RGB export if its other streams and
colors satisfy the existing representability checks. Native GLB and PLY
exchange can carry the retained RGBA stream; material transparency and
renderer alpha behavior are not implied. No welding, normal generation,
automatic material/scene allocation, sensor viewpoint application, organized-grid metadata, intensity/label/custom fields,
automatic format detection, or Gaussian-splat loading is introduced. Both
CPU-capable Web entries expose explicit caller-byte import through
`engine.geometries.fromPcd(bytes)`. Native PLY, STL, and ordinary GLB paths
remain unchanged.
Valid authored flat and organized compressed and uncompressed fixture
comparisons with Three.js r188 cover ordered position, authored normal and
linear RGB data only; explicit PCL rgba alpha import is not a Three.js
r188 alpha-comparison claim. Three returns nonindexed Points and
Tria returns explicit identity indices. They do not imply renderer, transform,
metadata, malformed-file, loader-completeness or physical-GPU parity.


### Native ordinary XYZ / XYZRGB point-cloud import

`tria_geometry::parse_xyz(&bytes)` accepts explicit caller-owned headerless
ordinary ASCII XYZ or XYZRGB. Every data row contains either three finite
represented F32 decimal coordinates (optional sign, decimal point and
scientific exponent), or exactly those three coordinates followed by three
unsigned decimal RGB bytes in 0–255. Leading RGB zeroes are permitted; mixed
widths, alpha, intensity, headers, inline comments, malformed numbers,
nonfinite represented coordinates and additional columns are rejected.

The complete source is limited to 8 MiB and each physical line to 4096 bytes
excluding LF/CRLF; a final line may end without a newline. Only ASCII printable
characters and horizontal tab are accepted within a line, including ignored
comments. Space, tab, blank lines and full-line `#` comments are admitted.
Bare CR, BOM and non-ASCII or other control bytes are rejected. The native
reader validates every one of 1–250,000 data rows before allocating output
streams, then emits the same ordered points into an independently owned
`MeshData` with `PointList` topology and identity indices. Represented position
bits including negative zero and coincident rows survive without welding;
missing normals/UVs are positive zero. Optional RGB becomes the same
represented linear RGBA lattice as PCD, with alpha exactly 1. No scene, node,
material, sensor pose, URL, automatic format detection or Gaussian-splat
resource is inferred. Both CPU-capable Web entries provide the explicit
caller-byte `engine.geometries.fromXyz(bytes)`; the actual ordinary
ArrayBuffer/Uint8Array view is capped before WASM copying and shared backing
buffers are rejected. Invalid input consumes no geometry ID.

The supported comparison to Three.js r188 XYZLoader is ordinary valid
ordered positions and optional RGB data only; Three's geometry is nonindexed
and does not supply normals or UVs. Midtone RGB differs at the represented
f32 versus f64 transfer rounding boundary, not by a new color policy.
There is no malformed-file, cap, extra-attribute, exporter, renderer or
physical-GPU parity claim.

### Native ordinary legacy VTK indexed triangle POLYDATA import

`tria_geometry::parse_vtk(&bytes)` accepts an explicit caller-owned ordinary
legacy VTK 2.0 or 3.0 POLYDATA data file in ASCII or big-endian binary form.
The required `POINTS N float` section stores finite represented F32 positions.
The following `POLYGONS M S` section must contain exactly M triangles, with
a declared word count S = 4 × M, arity 3 and nonnegative in-range vertex
indices. Every stored vertex and every ordered triangle occurrence survive
without welding, triangulation, deduplication, reordering or winding changes;
unused vertices, repeated indices and finite degenerate triangles are retained.

Optional `POINT_DATA N` must match the vertex count and contain one or both
of `NORMALS name float` and `COLOR_SCALARS name 3`, at most once each, in
either order. Finite authored F32 position and normal bits, including signed
zero, are retained without normal normalization. Missing normals and primary
UV values are positive zero. Finite normalized ASCII sRGB triples or binary
sRGB byte triples convert to opaque stored linear RGBA using the same color
conversion as the existing PCD and PLY readers. No other point or cell
attributes are admitted.

The complete source is limited to 8 MiB, structural ASCII lines to 4096
bytes (excluding LF or CRLF terminators), the title to 256 bytes and numeric
tokens to 64 bytes. There must be 1–250,000 vertices and 1–250,000 triangles
(up to 750,000 stored index items). ASCII numeric bodies may span lines;
binary sections use checked exact extents and LF/CRLF section separators
when another section follows. All admitted data is validated before owned
output allocation, including counts, finite coordinates/normals, RGB range,
polygon arity and index range. Malformed content, trailing sections, XML VTK,
other cell types, general polygons and arbitrary attributes are rejected.

Both CPU-capable Web entries expose the explicit caller-byte
`engine.geometries.fromVtk(bytes)`. The actual ordinary ArrayBuffer or
Uint8Array byte view must fit within 8 MiB before WASM copying; shared
backing buffers are rejected. A successful import creates independent
local static TriangleList geometry. Malformed or over-limit input
consumes no geometry ID. No node, material, transform, URL, automatic
format detection or other asset is inferred.

The comparison scope with the deprecated Three.js r188 VTKLoader is only
ordinary valid indexed triangle positions, indices, complete authored
normals and ASCII endpoint RGB in the selected reference files. Binary
RGB, malformed-file policy, resource caps, arbitrary VTK features,
exporters, rendering and physical GPU performance are not parity claims.
Same-host PLY reference bytes establish the intended represented native
or WASM color behavior, not universal native/WASM midtone bit identity.

The corrected [native observation](https://github.com/OnourImpram/tria-rs/actions/runs/52626547572)
passed six retained and eighteen desired named tests across both native
geometry profiles and four native executions of the raw WASM bridge
(base/assets, debug/release). Independent review checked all 73 recorded
archive members and 72 manifest digests, the twelve complete authored
VTK files and their exact same-host PLY and owned packet comparisons, full
frame/depth/GLB observations, 59 typed malformed cases and 13 limit cases.
Raw denials preserved state and consumed no geometry ID. The later four
equivalent lint-only fixture changes preserve those observations as
original native evidence; their result is not a second native execution.

The five selected earlier official Three.js reference cases returned their
actual parser results. Their original hosted observer failed because the
deprecated r188 loader emitted its exact warning five times. The original
failure and raw output remain recorded; a pure independent replay of that
original output, isolating only those literal upstream warnings, verified
the selected reference positions, indices, optional authored normals and
ASCII endpoint RGB. The corrected native comparison uses that same
original reference and literal source tar; it does not rerun the official
loader.

The first actual current [shared Web V3 observation](https://github.com/OnourImpram/tria-rs/actions/runs/52631944420)
passed the eight VTK source tests and eight installed-package tests
across both CPU-capable entries, including complete same-host PLY/VTK
packets, 59 typed malformed cases, 13 limit cases and 14 invalid JavaScript
inputs per entry. Both Bundler and NodeNext strict declaration checks
passed in the source and installed-package routes. Independent review
verified all 19 VTK owner archive members, the literal source/installed
raw marker rows, retained controls, the exact canonical 70-member
package, and the actual VTK mandatory hard join. The two earlier shared
Web attempts failed before any current VTK source or installed runtime
was executed. The V3 shared provider job itself had a failing separate
SDK-owner mandatory verifier; the VTK scoped observation and the shared
strict and final hard steps passed. This is a scoped VTK success, not an
overall V3 provider success. No duplicate VTK build, package, compiler
install or native execution was performed.


### Native ordinary single-model MagicaVoxel VOX import

`tria_geometry::parse_vox(&bytes)` reads one explicit caller-owned MagicaVoxel
VOX version 150 or 200 model. The exact root is an empty-content `MAIN` chunk
whose extent covers the complete input, containing `SIZE`, `XYZI` and an
optional trailing `RGBA` leaf in that order. Chunk extents and nesting are
checked; unknown chunks, duplicates and unsupported sequences are rejected.
The declared dimensions are 1–256 each, with at most 4,194,304 cells and
1–250,000 unique occupied voxels. Coordinates must lie within `SIZE`. Palette
index zero is invalid for an occupied cell; each referenced palette entry
must be opaque. The ordinary default palette or authored RGBA palette RGB
bytes become stored linear RGBA via the same conversion as the PLY reader.
The 256th authored RGBA entry is reserved and is not a voxel palette index.

The returned static `TriangleList` contains only faces adjacent to empty
space or the declared grid boundary. Each exposed unit quad uses four
face-local vertices, six ordered triangle indices, outward axis normals
and positive-zero primary UVs. Deterministic x-fastest voxel traversal and
axis/side face order are independent of the original XYZI row order. A
right-handed centered Y-up mapping transforms source coordinates `(x,y,z)`
to `(x − sx/2, z − sz/2, sy/2 − y)` using the declared dimensions. No
interior faces, welding or greedy meshing are performed. The complete source
is limited to 8 MiB, and at most 62,500 exposed quads (250,000 stored
vertices and 375,000 index items) are admitted. The complete bounded grid
and exposed-face count are validated before allocating the owned output
streams. Multi-model files, scene graphs, palette remapping, materials,
animation and arbitrary chunks are not supported.

Both CPU-capable Web entries expose the explicit caller-byte
`engine.geometries.fromVox(bytes)`. The actual ordinary ArrayBuffer or
Uint8Array byte view must fit within 8 MiB before WASM copying; shared
backing buffers are rejected. A successful import creates independent local
static geometry; malformed or over-limit inputs consume no geometry ID.
No node, material, transform, URL, automatic format detection or other
asset is inferred. Existing mesh imports and exports remain separate.

The selected Three.js r188 VOXLoader and `buildMesh` reference is limited to
seven valid ordinary single-model files. The original hosted reference
compared dimensions, original XYZI rows, expanded exposed oriented
unit-cell surface sets, normals, centered positions and palette RGB.
Three.js may combine exposed unit faces; the comparison expands those
surfaces rather than requiring identical mesh order, vertex count or
triangulation. Endpoint palette RGB is exact and selected nonendpoint RGB
uses the frozen reference tolerance. Malformed-file policy, resource caps,
alpha, multimesh scene graphs, UVs, exporters, rendering and physical GPU
performance are not parity claims. The independent Tria fixture uses
literal authored PLY references and same-host complete packet/color
comparisons; no universal native/WASM midtone bit equality is asserted.
The original [hosted official reference](https://github.com/OnourImpram/tria-rs/actions/runs/52651776346)
completed these seven comparisons before the new Tria importer was added;
it is retained as the reference, not a new corrected-product execution.


The corrected [native observation](https://github.com/OnourImpram/tria-rs/actions/runs/52657915662)
passed six retained and eighteen desired named tests across twelve
selectors: native geometry debug/release and four native executions of
the raw WASM bridge (base/assets, debug/release), each with retained and
desired observations. Independent review verified all 73 archived members
and 72 manifest digests, eleven complete authored VOX/PLY wires and
same-host packets, exact frame/depth/GLB controls, 43 typed malformed cases
and eight limit cases. Raw denials preserved scene state and consumed no
geometry ID. The earlier seven positive official reference observations
and identical source tar were retained; no new official loader runtime
was executed.

The original [shared Web observation](https://github.com/OnourImpram/tria-rs/actions/runs/52657915662)
recorded 946 of 947 source tests passing, with the only failure in an
unrelated standalone SDK README TypeScript example. The eight VOX source
tests and eight installed-package tests passed across both CPU-capable
entries, including the eleven same-host positive geometry cases, all 43
typed malformed cases, eight limit cases, intrinsic caller-byte boundary
and atomic ownership controls. The original complete installed package
suite passed 579 tests in 76 TAP blocks and strict declarations in both
resolution modes. The VOX observer nevertheless stopped before its
focused source declaration checks and mandatory hard join. Its four
partial archive members and the original whole provider failure remain
recorded; this was not a successful original whole Web job.

The [targeted README-only recovery](https://github.com/OnourImpram/tria-rs/actions/runs/52661454426)
passed the one missing README test. It reused the original ten generated
binding files and thirty emitted files without another WASM build or
TypeScript emission. The actual new canonical package has 70 members:
69 literal previous members and only the corrected README. The targeted
eight installed VOX tests passed against this newly installed package,
and their 52 physical markers and eight logical observations match
the earlier actual source and installed scope. The missing focused
source Bundler and NodeNext strict checks both passed; the original
installed strict results are carried from the earlier actual package on
the basis of those 69 identical members, not a second installed
declaration run. Independent review verified all 30 dedicated recovery
members and 29 manifest digests, the exact reporter continuation inverse,
and the actual VOX and shared mandatory hard joins. No new full source
or installed suite, old VOX execution, official loader runtime or
package/compiler setup beyond the single targeted shared recovery was
performed. The 947 source contract cases were admitted across distinct
runs, not as a new whole-suite execution.


### Bounded ordinary binary PCD export

`tria_geometry::to_pcd_bounded(&mesh, max_bytes)` and both CPU-capable Web
entries' `engine.geometries.exportPcd(id, maxBytes)` produce an independent
owned ordinary PCD v0.7 little-endian binary file. The required budget is
the complete file length, including the canonical ASCII header, from zero
to 8 MiB; stored points must number 1–250,000, with explicit identity indices.
Coincident points and original order are preserved, not welded. The writer
retains every represented finite F32 position and stored normal word,
including signed zeros. Even source clouds without normals have a stored
normal triple (zero from the parser); the export always writes that triple.

The optional RGB field is U32 opaque `0xRRGGBB`, with zero high byte. Stored
linear RGBA must match the parser's exact sRGB8 lattice and alpha 1 bitwise;
nonrepresentable colors, signed-negative zero channels and nonopaque alpha
are rejected rather than rounded. Primary UV components must be bitwise
positive zero; extra UV, tangent, skin and morph streams are rejected.
Non-point topology, omitted/reordered/repeated index occurrences, empty
clouds and oversized inputs fail without source mutation or a partial file.
Header and data extent and representability are checked before fallible
output allocation. This is a file-byte limit, not a total-memory or transfer
cost guarantee. The output uses WIDTH = POINTS, HEIGHT 1, identity VIEWPOINT
and no compressed encoding, arbitrary metadata, sensor/scene/world/pose
transform, material, network or automatic download. The genuine r188
positive PCDLoader comparison covers authored position, normal and optional
linear RGB data only; there is no loader/exporter or renderer parity claim.

### OBJ polygon boundary validation

Before ear clipping faces with four or more corners, the native OBJ reader
checks nonadjacent boundary segments in the same dominant-plane projection.
A strict interior crossing is rejected with `Wavefront line N: self-intersecting polygon`,
using the first physical line of a continued face. The orientation predicate
uses the exact represented finite position coordinates in that projection.
Existing simple convex/concave face ordering, vertex-only contacts, collinear
edges, triangle degeneracy and zero-area/overflow diagnostics retain their
previous policy. This is not general three-dimensional self-intersection or
planarity validation.

The existing 256-corner cap limits the check to 32,384 nonadjacent pairs per
face. A separate cumulative 32,000,000-pair budget complements the unchanged
ear-clipping work budget, without changing source, output or metadata limits.
The parser stops before returning an asset, so the facade and asset-capable
Web `loadObj` route cannot adopt a partial malformed model. A caller-supplied
native resolver may already have received material or image requests; this
does not roll back external resolver effects. Lines, points, MTL, other
formats and existing local OBJ export are unaffected.

### OBJ explicit polyline elements

The native OBJ reader preserves `l` statements, including loose mesh edges
written by modeling tools such as Blender. A statement has at least two
position references, each optionally followed by a texture vertex (`v/vt`).
For example, `l 1/1 2/2 3/3` emits exactly two adjacent line segments. A new
statement does not implicitly connect to the previous one or close a loop.
Relative indices use the source tables at that statement. Positions, optional
UVs (with the existing top-left conversion), and optional vertex colors survive
in a native `LineList`; line normals are zero. Mixed face/line objects retain
separate topology/material primitive runs, and lines never contribute to the
surrounding mesh's generated face normals.

The existing aggregate index budget counts two output indices per segment;
vertex and batch budgets apply across all topology runs. Line assembly has no
polygon triangulation or 256-face-corner cap, and malformed line references
fail at their own source line. The native renderer uses its existing unstyled
line path. Ordinary GLB export retains the line-list geometry and supported
attributes. The native raw OBJ writer described below can export this
line-list topology. The reader does not automatically extract face edges,
support free-form statements, or change line-specific rendering, texture,
width, join or picking behavior.

### OBJ explicit point elements

The native OBJ reader preserves statements such as `p 1 3 1` and `p -1 2`.
A statement has at least one geometric position reference; relative
indices use the source positions at that statement. Texture/normal slash
references are not point syntax and fail at their source line. Repeated
position references retain their index order and multiplicity while sharing
the corresponding vertex within the same primitive. Optional vertex RGB(A)
uses the existing color conversion and white fill for an uncolored vertex.
Point normals and UVs are zero.

Points retain separate `PointList` runs on topology or material changes
within an object/group and do not contribute to generated face normals.
Each point occurrence consumes one shared output index; unique vertices and
primitive batches consume their existing aggregate limits, in addition to
the source-table/file limits. Assembly does not use polygon triangulation or
the 256-face-corner cap. No partial asset is returned after a malformed
point or exhausted budget. The existing unstyled native point rendering and
ordinary GLB mode 0 export preserve the supported geometry and attributes.

This is explicit `p` import, not automatic rendering of vertex-only OBJ
files, an implicit OBJ URL loader, or an expansion of point styling/picking or
free-form geometry support.

### Native raw OBJ geometry export

`tria_geometry::to_obj(&mesh)` writes raw triangle, line-list and point-list
geometry. A nonempty line list emits a separate `l v/vt v/vt` statement
for each indexed pair, with the existing flipped texture V coordinate.
A nonempty point list emits one position-only `p v` statement for each
indexed occurrence. Index order and repeated occurrences are preserved;
unconnected line pairs are never connected or closed implicitly. All source
position rows are serialized, including unreferenced vertices, but an OBJ
reader need not retain those unreferenced rows. The existing native reader
can reopen the referenced geometry.

Triangle output retains the existing position, UV, normal and face records.
Every topology keeps the same optional vertex RGB conversion to sRGB without
alpha. Line and point output omit normal records, and points omit texture
coordinates. Empty or vertex-only line/point meshes are still rejected; the
legacy empty and vertex-only triangle output is unchanged. This historical
single-mesh writer is not scene export, MTL/material/texture-image export,
skin/morph or lossless attribute serialization.

The bounded native `tria_geometry::to_obj_bounded(&mesh, max_bytes)` and both
CPU-capable Web entries' `engine.geometries.exportObj(id, maxBytes)` expose the
same ordinary UTF-8 records as an owned byte snapshot for nonempty local
triangles, lines and indexed point occurrences. The whole file, including the
header and variable-length formatted values, must fit at most 8 MiB. Stored
vertices are limited to 250,000 and index items to 750,000. The same formatter
counts the exact complete UTF-8 length before fallible output reservation.
Extra streams (tangent, additional UV, skin and morph), nonopaque or
out-of-range linear RGB and empty geometry are rejected. Applicable primary
UV and normal records follow the legacy topology policy above, including
omitted line normals and point normals/UV. Authored index order and unreferenced
stored position records are retained. The returned bytes remain independent
of later geometry edits, removal or engine disposal. No scene/world/pose,
material/MTL, texture, download or implicit file/network handling; the cap
is for the exported file, not total process memory. This adds no STL or PLY
writer changes.

### OBJ diffuse-map scale and offset

The native MTL reader accepts unadorned `map_Kd` image names and the bounded
complete-triplet option form used by Three.js r188's MTLLoader. For example:

```mtl
newmtl painted
Kd 1 1 1
map_Kd -s 2 0.5 1 -o 0.25 0.625 0 ../tile%20A  B.png
```

The `-s` and `-o` options may appear separately or in either order, once each,
with three finite components. The third component is validated but not used
for two-dimensional images. The existing OBJ parser reverses vertical UVs
into the renderer's top-left convention; the map transform is converted to
scale `[su, sv]` and offset `[ou, 1 - (sv + ov)]` rather than treating authored
vertical offset as top-left. The translation is computed in a wider type and
must remain finite when represented in the native transform. Original mesh
UVs are not baked or modified by this option parsing. Repeat wrapping and the
existing default linear filtering are unchanged.

After the accepted prefix, the entire image-name remainder is sent to the
caller's resolver with internal whitespace and relative/percent spelling
unchanged; normal comment and line trimming rules still apply. There is no
implicit filesystem or URL lookup. The existing material-library, texture
entry and encoded-image byte budgets apply. An unresolved image keeps its
literal URI. Duplicate recognized options, invalid required numeric operands,
nonfinite values or a missing image name produce a line-numbered MTL error
before that map's image is requested. Previous lines may already have been
resolved as usual. Short one-/two-component option forms and unsupported
option prefixes remain omitted, including a recognized prefix followed by an
unsupported option. To avoid ambiguous option/filename boundaries, use
complete triplets and an ordinary filename after them. No new `-clamp`,
`-mm`, turbulence, bump-map or other MTL semantics are introduced. In
particular, historical clamp behavior that removes texturing outside a tile
is not equivalent to clamping to edge texels. The last accepted diffuse map
for a material replaces both its image assignment and transform; an accepted
unadorned map resets the transform to its default.

Resolve and parse with `load_obj_with`, then use `Imported::from_asset` for the
native stage. The existing ordinary GLB writer can retain the supported
transformed diffuse map using `KHR_texture_transform`, and reimport it as
ordinary glTF. This does not introduce an MTL writer, implicit OBJ URL loading,
general Wavefront option support or Three.js rendering parity.

### Native OBJ/MTL emissive maps

The native `load_obj_with` route also recognizes the explicitly authored
`map_Ke` emissive-image convention used by Three.js r188's MTLLoader. For
example, a dark diffuse surface can carry a separate emissive image:

```mtl
newmtl illuminated
Kd 0 0 0
Ke 1 1 1
map_Ke -s 2 0.5 1 -o 0.25 0.625 0 glow.png
```

The same bounded complete-triplet grammar, literal resolver-name behavior,
UV conversion and resource charges described for `map_Kd` apply to
`map_Ke`. The emissive image and its transform occupy an independent
material slot, without modifying source mesh UVs or the diffuse-map slot.
The last accepted emissive map replaces its own slot and transform; a plain
replacement resets that transform. Short or unsupported option forms are
omitted, and malformed recognized complete forms fail before their own
image resolver request. An unresolved name remains an external image and
can produce the existing missing-resource error on decode.

The existing `Ke` factor is retained exactly: an omitted or zero factor
stays zero, rather than automatically enabling emission. Native Stage
adoption uses its existing sRGB emissive texture and lighting path;
ordinary GLB export/reimport can preserve the emissive image, factor and
supported UV transform. This is a bounded de-facto MTL convention, not a
change to the historical MTL factor interpretation, implicit OBJ URL loading,
an MTL writer or general support for other MTL maps/options.

### Native OBJ/MTL tangent-space normal maps

The native `load_obj_with` route recognizes the explicit lower-case `norm`
RGB tangent-space normal-image convention used by Three.js r188's MTLLoader.
For example:

```mtl
newmtl relief
Kd 0.75 0.5 0.25
norm -s 2 0.5 1 -o 0.25 0.625 0 normal.png
```

The existing complete-triplet grammar, literal resolver-name behavior,
top-left UV conversion and resource charges described for `map_Kd` apply.
The normal image and transform occupy an independent slot, without changing
source mesh UVs, the diffuse or emissive slot, or the default normal scale
of 1. Normal data is sampled in linear space, with the existing repeat
wrapping and linear filtering. The last accepted normal map replaces its
own slot and transform; a plain replacement resets that transform.
Short or unsupported options are omitted and malformed recognized complete
forms fail before their own image resolver request. Unresolved names retain
their exact external URI and existing missing-resource behavior on decode.

Native `Imported::from_asset` and ordinary GLB export/reimport use the
existing normal texture and supported UV-transform paths. This convention
does not add scalar height or bump maps (`bump`, `map_bump`, `map_Bump`),
`-bm` or other unsupported options, object-space normal data, an MTL writer,
implicit OBJ URL loading or general Three.js rendering parity.

### Native OBJ/MTL standalone dissolve maps

When no `map_Kd` is authored for a material, `map_d` accepts the same
unadorned image name and complete `-s` / `-o` triplets, with the same
literal resolver path, top-left UV conversion and existing byte/pixel caps.
It retains the encoded or unresolved source as an ordinary raw image,
without decoding or modifying caller bytes. The raw source material exposes
`opacity_texture` and uses `uv.base_color` for its transform.
The standalone path selects the last supported dissolve declaration;
malformed recognized standalone options remain a typed error.

A renderer-aware `Imported` stage projects the decoded image to white RGB
with straight alpha equal to each original green byte, independent of the
original R, B or alpha. It uses the existing blended base-color texture path
and keeps the authored `d` / `Tr` multiplier, even if an explicit `d 1`
follows the map. This yields the same green-channel opacity convention as
the Three.js r188 alpha-map shader (source comparison, not visual parity).
The resulting stage can be exported as ordinary glTF/GLB base-color alpha
using the existing image exporter. The raw image decoder still returns
the original decoded RGBA pixels. Missing/malformed resources and encoded
and decoded caps retain their typed failure paths.

This deliberately does not combine independently sampled diffuse and
dissolve maps. Any authored `map_Kd` for the same material, even across
material libraries, retains its previous handling and omits `map_d` without
resolving its sidecar. The raw Rust source material has one new public field:
exhaustive `tria_assets::Material` struct literals must supply
`opacity_texture: None` unless authoring this role; default-based
construction needs no change. The renderer material and Web API shapes
are unchanged. No MTL writer, additional map options, full paired-map
support, or general cross-renderer/physical GPU parity is implied.

### Web static OBJ/MTL models from caller-owned bytes

The asset-capable `@tria-rs/web/gpu` entry exposes synchronous
`engine.models.loadObj(source, sidecars?, options?)`, using the existing
native UTF-8 OBJ/MTL parser and static model adoption path. Both source and
sidecar values are an ArrayBuffer or exact Uint8Array view; `sidecars` is a
genuine Map of literal names, with cross-realm Map support. For example, an
OBJ naming `mtllib materials/chair.mtl`, whose MTL names `map_Kd ./chair color.tga`,
can be imported using precisely those keys. No URL, path normalization,
filesystem, or JS resolver callbacks occur; empty bytes differ from missing
keys and an unsupported MTL map option remains omitted. Missing libraries
warn, and unresolved referenced images fail on native decode.

The SDK bounds source (16 MiB), all supplied sidecar payloads (32 MiB,
including unused entries), key count (256), total UTF-8 key bytes (64 KiB)
and per-key UTF-8 bytes (4 KiB) before copying into WASM. Empty or NUL-containing
keys and nonrepresentable Unicode keys fail. The asset-capable raw bridge
independently validates the same limits, exact offset tables, nonempty unique
UTF-8 keys, and UTF-8 source before parsing. Native cumulative referenced
resources, geometry, metadata, per-image and 64 MiB logical decoded RGBA8
texture-view budgets remain independent; the latter is not a heap or VRAM cap.
Transport, parse and decode rejection occur before scene adoption. The
returned static Model retains existing geometry/material/texture ownership,
warnings and ordinary supported GLB export, including native faces, explicit
lines/points and supported diffuse, emissive and RGB tangent-space normal
images. No automatic URL loading, glTF light/variant options, animation,
base-entry model API, MTL exporter or general cross-renderer pixel parity.
Input bytes can be reused after the synchronous call returns.

### Native OBJ logical-line continuation

Native OBJ readers `load_obj`, `load_obj_with` and the `Imported::obj` facade
accept a backslash immediately before LF or CRLF outside comments. The
newline and backslash are removed without inserting whitespace, so both
face/line/point references and split numeric tokens or literal material-library
names are preserved. Interior backslashes and a final backslash without a
newline remain literal; whitespace after the backslash is not a continuation.
An unfinished continuation fails with an explicit diagnostic. Malformed
continued statements report their first physical line, and later statements
retain physical line numbering.

The original OBJ bytes are charged against the same file budget, and logical
face corner and topology index limits still apply. Ordinary lines are borrowed;
only joined statements use a reusable scratch string. Comment text does not
consume the next physical statement. MTL parsing, path interpretation, the
browser loader and unsupported free-form geometry remain unchanged.

### Native binary STL facet colors

The native raw mesh reader `tria_geometry::parse_stl` recognizes the
Magics-style binary STL facet-color convention only when the 80-byte header
contains a complete, case-sensitive `COLOR=` followed by four raw RGBA
bytes. The last complete marker provides the default color and global alpha.
A facet's little-endian attribute word with bit 15 set uses that default RGB;
with bit 15 clear, its low, middle and high five bits select red, green and
blue. Both the default and the facet override are interpreted as sRGB and
converted to linear RGB; the header alpha is retained as a linear vertex
alpha, including zero.

Colors are attached before the existing exact weld, so a shared position
and normal with different facet colors retain separate vertices. Equal
complete attributes may share vertices. Existing flat normals, degenerate
facet normal fallback, triangle order, binary admission and trailing-byte
policy are unchanged. Color stream allocation is restricted to admitted
facet records; unmarked or incomplete headers, zero-facet binary meshes
and ASCII STL remain colorless. The other incompatible VisCAM/SolidView color convention
is not inferred from attribute words.

A colored raw mesh can be used with an ordinary material and exported as
ordinary GLB through the native scene writer. A header alpha does not
automatically set a material to blend. The native `to_stl` writer remains
colorless. STL has no standardized color representation; this bounded
convention does not imply lossless STL conversion, material definitions
or complete compatibility with other color conventions.

### Bounded Magics-style binary STL export

`tria_geometry::to_stl_magics_bounded(&mesh, max_bytes)` and both CPU-capable
Web entries' `engine.geometries.exportStlMagics(id, maxBytes)` explicitly copy
one stored nonempty static local triangle geometry to owned binary STL with
a Magics-style header. The required complete-file byte budget is 0–8 MiB,
with at most 250,000 stored vertices (including unused vertices) and at most
167,770 indexed facet occurrences at the maximum budget. Every referenced
facet must have bit-identical linear RGBA at all three corners. All facets
must share one alpha exactly representable as an 8-bit header alpha, including
zero. Each RGB must be exactly on the native reader's represented linear
sRGB555 lattice or one common, exactly representable sRGB8 default RGB. No
approximate color quantization, clamping or arbitrary gradient loss is used.

The deterministic 80-byte header begins with `Tria.rs binary`, followed
by `COLOR=` and the four RGBA bytes. An exact RGB555 facet always uses the
low/middle/high five-bit channels with bit 15 clear; one distinct off-RGB555
default may use bit 15 set. If no such default is needed, header RGB is zero.
Indexed facet positions are stored in occurrence order with recomputed
geometric normals; their zero-valued normal components are canonical
positive zero. Position words are retained. Primary UVs, authored vertex
normals and unused vertices are not STL records. Additional UV, tangent,
skin and morph streams, non-triangle or empty geometry, differing facet
alpha or nonrepresentable color are rejected. File extent and stream/color
admission precede the fallible output reserve. This is a file-byte cap, not
a total memory bound.

The existing `to_stl` and bounded `to_stl_bounded` colorless writers, including
their geometric normal encoding, are unchanged. Explicit reimport uses
`parse_stl` or `engine.geometries.fromStl(bytes)`; input mesh/scene, IDs
and renderer state are unaffected by export. No material/blend, scene/world
or pose bake, ASCII STL, another color convention, fetch or automatic
download is implied. The pinned r188 STLLoader comparison covers the
authored Magics binary parser convention and decoded per-facet position,
normal, RGB and alpha, not an official colored STL exporter or renderer
parity.

### Web STL geometry from explicit file bytes

Both CPU-capable Web entries expose `engine.geometries.fromStl(bytes)` using
the existing native binary/ASCII reader above. For example:

```ts
const bytes = new Uint8Array(await file.arrayBuffer());
const geometry = engine.geometries.fromStl(bytes);
const material = engine.materials.create({ baseColor: [1, 1, 1, 1] });
engine.scene.addMesh("STL part", geometry, material);
```

The source is an `ArrayBuffer` or the exact `Uint8Array` subview. The SDK
limits the view to 8 MiB before copying it into WASM; the raw method checks
the same bound before parsing. Native mesh limits still apply. The new
geometry retains the parsed local positions, indices, fixed normals and any
admitted linear vertex RGBA, with no implicit scale or coordinate transform.
Each successful call creates an independent geometry ID. No scene node,
material, blending mode, texture, animation or external resource fetch is
created automatically. Invalid or oversized bytes do not insert a geometry
or consume a geometry ID. This is explicit static geometry adoption, not a
browser OBJ/MTL geometry-only loader, a STL writer or a promise of visual
parity with other renderers.

For ASCII STL, vertex records must belong to an explicitly opened `facet`
that ends with `endfacet`. A nested facet start, orphan vertex, or unfinished
facet (including a final facet with zero vertices) is rejected instead of
silently dropping or splicing geometry. LF/CRLF, case-insensitive keywords,
tolerant nonfacet records and the existing missing-normal fallback are
unchanged. Binary STL, including the existing trailing-byte and explicit
Magics color policies, is unchanged. This is not a general ASCII grammar
or watertightness validator.

### Web ordinary PLY geometry from explicit file bytes

Both CPU-capable Web entries expose `engine.geometries.fromPly(bytes)` using
one bounded invocation of the existing native ordinary mesh reader.

```ts
const bytes = new Uint8Array(await file.arrayBuffer());
const geometry = engine.geometries.fromPly(bytes);
const material = engine.materials.create({ baseColor: [1, 1, 1, 1] });
engine.scene.addMesh("PLY mesh", geometry, material);
```

`ArrayBuffer` and exact `Uint8Array` subviews are accepted. The SDK checks
8 MiB before the WASM copy and the raw/native bounded reader checks its source
before parsing. The fixed `PlyImportLimits::default()` also bounds the header
including its line terminator to 64 KiB, element declarations to 64, aggregate
properties to 512, retained records to 1,000,000, source vertices to 250,000,
scalar items to 4,000,000 (including list counts, list items and ignored
fields), conservative index items to 750,000, output vertices to 500,000
including both UV and color seam expansion, and each selected polygon/strip
index list to 1,024 entries. Counts are checked before work or item growth;
triangle/strip index admission uses a conservative upper bound. Existing
native format and triangulation limits still apply. These are logical
admission bounds, not a total heap/VRAM guarantee.

Native callers may explicitly pass a different logical profile to
`tria::geometry::parse_ply_with_limits(bytes, limits)`. The bounded reader
also requires ordinary selected face/triangle-strip list counts and vertex
indices to have declared integer scalar types and parsed integral values in
those types' ranges. Fractional values, floating-declared connectivity and
out-of-domain integers are rejected rather than truncated. The strip restart
value `-1` remains valid with a signed integer index type, not an unsigned
one. Existing selected corner-UV, face-color and edge diagnostics and ignored
list semantics are retained; this is not a new validation policy for all PLY
properties. The existing native `parse_ply(bytes)` keeps its prior format
admission and limits; no second codec or Gaussian parser is introduced. Geometry is local and independent,
with fixed parsed normals and all supported streams. A malformed or
out-of-budget input inserts no geometry and consumes no ID. The caller
explicitly binds its own material/node and releases unused geometry; vertex
alpha does not select a blend mode. No URL loading, image-file lookup,
face texture-ID/material mapping, coordinate conversion, or automatic
Gaussian-splat detection is introduced. `splats.loadPly` remains separate.
The independent r188 fixture comparison concerns valid triangle/point
positions, normals, raw source UV and RGB endpoints only; native ordered edge
pairs, combined UV/color seams, alpha, caps, independent CPU/GLB and ownership
are separate Tria controls, not cross-renderer parity claims.

### Native mesh PLY alternate vertex attribute names

The ordinary native mesh reader also accepts complete, unique scalar
vertex-name groups found in [Three.js r188's PLYLoader](https://github.com/mrdoob/three.js/blob/ef8cc6431ec0caea30aa9326dcf5d55d83f77391/examples/jsm/loaders/PLYLoader.js).
These are interchange conventions, not mandatory PLY properties.

- Positions: either `px/py/pz` or `posx/posy/posz`, declared as float32
  or float64. An existing complete `x/y/z` group takes precedence.
  Without that group, partial canonical names, mixed or ambiguous alternate
  families, duplicate names, lists and unsupported types do not satisfy
  the required position schema.
- Optional normals: `normalx/normaly/normalz`, and optional UVs: `tx/ty`,
  declared as float32 or float64. These groups are selected only when
  the corresponding existing normal or UV names are absent.
- Optional colors: `diffuse_r/diffuse_g/diffuse_b`, all scalar
  `uchar/uint8`, only when existing RGB names are absent. The values
  must be integers in the declared unsigned-byte range. RGB is converted
  from sRGB to linear using the existing reader; the existing alpha
  names retain their linear meaning. Alpha-only, partial or otherwise
  unselected optional groups retain their previous custom-field behavior.

The groups work for ordinary ASCII, binary little-endian and binary
big-endian PLY; the reader retains its existing finite vertex validation,
UV V flip, normal generation when authored normals are absent, ordered
triangle/point/edge topology and face-corner/face-color processing. Native
PLY and ordinary GLB writers retain the resulting supported streams, not
the original alias property spellings. This is not arbitrary property
mapping, a Gaussian-splat change or general
PLY/Three.js rendering parity. The pinned r188 reference comparison covers
ordered positions, authored normals, raw UVs and RGB endpoints only on
valid triangle/point fixtures; edge topology and alpha are native controls.

### Native mesh PLY face-corner UVs

The native mesh reader `tria::geometry::parse_ply` accepts the commonly
exchanged face-corner texture-coordinate convention used by PLY producers
such as MeshLab and by [Three.js r188's PLYLoader](https://github.com/mrdoob/three.js/blob/ef8cc6431ec0caea30aa9326dcf5d55d83f77391/examples/jsm/loaders/PLYLoader.js#L626-L656).
It is distinct from the Gaussian splat PLY route below. This is a mesh
attribute convention, not a new mandatory PLY property.

An ordinary face declares one integer `vertex_indices` (or `vertex_index`)
list and one float/double `texcoord` list, with integer list counts. Each
face has exactly two finite representable values per polygon corner, in
corner order. Either property may occur first. ASCII, binary little-endian
and binary big-endian use the same rules. As for vertex UVs, the native
reader converts V from bottom-up to top-down texture space without
clamping coordinates. Face UVs override per-vertex UVs for those corners;
faces without the list retain their vertex UVs. Ordinary fan/concave
triangulation keeps the original face corner ordinals.

Shared indexed vertices retain pre-split authored or computed smooth
normals, position and vertex colors/alpha. A different UV mapping duplicates
the needed vertex, and a repeated mapping reuses it; an unreferenced source
vertex remains unchanged. New selected-stream source/expanded vertex and
emitted index counts are bounded by the existing 2^25 item limit, with
checked arithmetic and typed failures; per-list and triangulation-work
limits remain. This is not a total process memory bound. Invalid counts,
indices, incomplete UV pairs, nonfinite values and duplicate selected
properties are rejected. Ordinary vertex-only PLY, point clouds and triangle
strips retain the original route; no strip face-corner texcoord interpretation.

No automatic image-file lookup, face texture-number binding or PLY mesh
loading inside the browser splat/Studio interface is introduced. Assign a texture
through the existing stage/material API. `to_ply` writes the resulting split mesh using ordinary per-vertex UVs,
and ordinary GLB export preserves that representation, not the original PLY
container/property layout.

The self-authored regression fixtures in
`crates/tria-geometry/tests/r57_ply_face_uv.rs` and
`crates/tria/tests/r57_ply_face_uv.rs` verify all six encoding/property-order
combinations, folded shared smooth/authored normals, explicit malformed
lists and a separate baked chart reference. On the measured native CPU
fixture, old import selected two blue texels instead of red/yellow and
differed at all 4,575 covered pixels. Corrected import and ordinary
1,896-byte GLB reimport match the baked RGBA/depth exactly, including
the independent chart-pick UV and nearest/clamp sampler controls.
No cross-engine byte parity, physical GPU or external model claim.

### Native mesh PLY face RGB(A)

The native ordinary mesh PLY reader also recognizes a commonly exchanged
face-color convention, not a mandatory PLY attribute. A face element
declares one integer `vertex_indices` (or `vertex_index`) list and exactly
one scalar `uchar` (or `uint8`) each for `red`, `green` and `blue`, or
one scalar `ushort` (or `uint16`) each. The optional `alpha` must use the
same depth and defaults to its maximum (255 or 65535). RGB is decoded from
sRGB to the existing linear vertex-color stream; alpha is linear and each
channel uses its full declared range. ASCII, binary little-endian and
binary big-endian use the same rules, regardless of property order.
Partial, mixed-depth or differently named RGB groups, and differently
typed alpha, remain unselected; no strip-color interpretation is introduced.
Separate face elements may use different supported depths; equal normalized
colors share the same seam identity.

Each selected face overrides its own triangulated corners. Other corners
retain their vertex RGBA, or white if the source has no vertex colors.
Shared position, authored/computed smooth normal and UV mapping survive;
equal complete corner colors share the same source vertex, different
colors split only that vertex, and unrelated source vertices never merge.
Face-corner UV splitting occurs first; unreferenced source vertices are
retained. A selected schema with no emitted colored corners does not
introduce a color stream. Selected scalar values and index lists must
respect their declared integer domains; duplicate selected channels
are rejected. Selected source/expanded vertices and emitted corner
storage are bounded by the existing 2^25 item limit, alongside the
existing per-list and triangulation-work limits. These are logical
item bounds, not a total process-memory guarantee.

Ordinary native `to_ply` writes the resulting sRGB float RGB/linear
alpha vertex colors, and ordinary GLB export retains the split linear
vertex representation rather than the original face-property layout.
Unsigned-short face input does not change either writer's encoding. No automatic blending/material
conversion, Gaussian PLY changes or general PLY
property parity are implied. The original R66 fixtures compare ordered
geometry and colors against analytic/native baked references; the
pinned [Three.js r188 PLYLoader](https://github.com/mrdoob/three.js/blob/ef8cc6431ec0caea30aa9326dcf5d55d83f77391/examples/jsm/loaders/PLYLoader.js#L660-L735)
comparison is restricted to RGB endpoints and ordered expanded geometry,
not alpha or renderer parity. The additional R101 reference compares
homogeneous unsigned-short RGB at varied channel values across ASCII and
both binary byte orders with normalized Uint16 RGB in r188; no Three.js
alpha or renderer parity is implied.

### Native mesh PLY explicit edge-only connectivity

Ordinary native `tria::geometry::parse_ply` recognizes the optional
Stanford PLY edge convention and the corresponding uncolored connectivity
written by [Open3D v0.19.0's LineSet PLY writer](https://github.com/isl-org/Open3D/blob/v0.19.0/cpp/open3d/io/file_format/FilePLY.cpp#L719-L766).
A nonempty `edge` element uses exactly one scalar integer `vertex1` and
`vertex2` property per record, with zero-based vertex indices. The
properties can occur in either order. ASCII, binary little-endian and
binary big-endian share the same checked numeric admission.

For an edge-only file, the reader retains source vertices, per-vertex
normals, UVs, RGBA and the exact ordered pairs in a native `LineList`,
including repeated/reversed pairs and unreferenced source vertices. It
neither generates line normals nor merges vertices. In a mixed file with
nonempty faces or triangle strips, the existing triangle interpretation
remains and edges are ignored. Vertex-only files and unrecognized edge
schemas keep their previous interpretation. Zero-count edge elements do
not activate connectivity. When a nonempty edge element explicitly names
an endpoint on the selected route, incomplete, duplicate, list, or
noninteger endpoint declarations and nonfinite, negative, fractional,
out-of-declared-type or out-of-range values are errors. Aggregate source
vertex rows and emitted line indices are checked before reads/allocation
against the existing 2^25 logical item limit; allocation failures are
reported rather than reserving arbitrary declared totals. This is not a
total process-memory guarantee.

Per-edge colors (including Open3D edge RGB) and other edge properties are
not adopted. Only existing per-vertex attributes survive. Native ordinary
GLB and OBJ can write the resulting supported line topology; `to_ply`,
`to_ply_bounded` and `to_stl` remain unsupported for lines. The separate
opt-in `to_ply_edges_bounded` writes bounded edge-only PLY. No mixed-topology mesh,
Gaussian PLY, material/style conversion or complete Open3D
interoperability claim. The self-authored R70 tests independently encode
Open3D-shaped endpoint records and compare the native CPU image and
ordinary GLB with manually constructed line and point geometry. The
pinned Three.js r188 PLYLoader handles vertex and face elements, not
this edge-only topology; this does not imply broader engine parity.

### glTF extensions

The importer reads these extensions within the limits above:

- Materials: `KHR_materials_unlit`, `_clearcoat`, `_sheen`, `_ior`, `_iridescence`, `_transmission`,
  `_emissive_strength`, `_specular`, `_anisotropy` and `_variants` (load-time selection only)
- Geometry: `KHR_mesh_quantization`, `EXT_mesh_gpu_instancing`, `EXT_meshopt_compression`,
  the `KHR_meshopt_compression` **Release Candidate (not ratified)**, and
  `KHR_draco_mesh_compression` with the feature `draco`, which is on by default
- Textures and lights: `KHR_texture_transform`, `EXT_texture_webp`, `KHR_lights_punctual`, and
  `KHR_texture_basisu` with the feature `ktx2`, which is off by default.
  `EXT_texture_avif` is recognized for source selection, not AVIF decoding.

Unknown required extensions are rejected before sidecars are requested. Unknown optional extensions
add a warning. A recognized extension can still be limited by the decoder or renderer.


For [`KHR_mesh_quantization` morph targets](https://github.com/KhronosGroup/glTF/blob/70b5e4101725950fb8f3f94dd72c37e758ce5daf/extensions/2.0/Khronos/KHR_mesh_quantization/README.md#extending-morph-target-attributes),
`POSITION` deltas accept signed BYTE or SHORT, either raw or normalized;
`NORMAL` and `TANGENT` deltas accept only normalized signed BYTE or SHORT.
All three also accept ordinary unnormalized FLOAT deltas. Unsigned quantized
morph deltas and unnormalized integer normal/tangent deltas are rejected during
import, including sparse targets and targets on Draco-compressed base geometry.
This does not restrict legal unsigned quantized **base** positions or change
valid decoded deltas, sparse/interleaved layout checks, or resource budgets.

Retained authored glTF base `TANGENT` streams require an exact handedness
component (`w = +1` or `w = -1`), per [glTF 2.0.1, mesh attributes](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#meshes).
The final decoded VEC4 value is checked in both ordinary and Draco base geometry,
after existing accessor validation, including normalized signed BYTE/SHORT and
sparse accessors. Other finite handedness values are rejected with
`invalid tangent handedness`, rather than silently changing the sign on export.
As before, triangles without authored normals discard the authored tangent
stream after accessor validation; legal VEC3 morph tangent deltas, tangent XYZ
policy and non-glTF native mesh tangent APIs are unchanged.

The pinned [KHR meshopt Release Candidate](https://github.com/KhronosGroup/glTF/blob/748284ce8a88a147e7369ac404963d561a80b44f/extensions/2.0/Khronos/KHR_meshopt_compression/README.md)
uses the existing pure Rust meshopt decoder (ATTRIBUTES v0/v1, TRIANGLES and INDICES, and
the supported NONE, OCTAHEDRAL, QUATERNION, EXPONENTIAL and COLOR filters). Required
and optional KHR compressed views are decoded; the KHR namespace is distinct from EXT.
Disjoint EXT and KHR views may coexist, but both declarations on the same buffer or
bufferView are rejected. A KHR-tagged fallback cannot also be a compressed source or
parent to a plain or different-namespace view. A missing physical fallback requires
the applicable extension namespace to be required. The decoded logical byte charge
remains in the full importer; a non-tagged physical optional fallback may still be
resolved and charged. This bounded import path shares the literal-dependency preflight
used by the asset-enabled Web SDK; it does not add a compressed GLB writer, network
fetching to the native loader, or a guarantee of RC conformance for every model.

The independent tiny wire fixtures and the pinned, attributed CC0 Khronos
`MeshoptCubeTest` in `crates/tria-assets/fixtures/r60-khr-meshopt-rc/` cover valid
mixed v0/v1/filter data and malformed descriptor/resource ownership controls, with
the upstream ordinary fallback as the semantic reference. The reference compares
supported native geometry, normalized attributes and animation tracks, not physical
GPU performance or cross-engine pixel parity.
Arbitrary custom attributes and arbitrary extras are not carried into the
stage; conventional `mesh.extras.targetNames` is a specific exception, not general extras support.
Mesh extras may also be non-object JSON metadata (including arrays and scalars). The importer
ignores those values instead of rejecting otherwise valid models or interpreting positional
arrays as morph names. Only the conventional object key supplies names; malformed object
`targetNames` retains its existing typed validation. Shared manifest and full import keep the
same source, JSON parser and token/depth/resource budgets.
The importer checks consumed data and references, not every normative glTF rule. Use a full glTF
validator for conformance auditing.

### Authored material variants (load-time selection)

`KHR_materials_variants` defines one optional active material choice across an
asset instance. The native default import, including the legacy `Asset` loader
and `Imported::glb` / `gltf`, selects **no** active variant: each primitive uses
its core glTF material (including the glTF implicit default when omitted).
The wrapping-only `Asset` route warns that alternate choices are not retained.
The renderer-aware `ParsedGltf` retains the ordered variant names and active
ordinal. Select a name by its source ordinal, not by spelling: duplicate and
empty names are legal. A selected variant can leave primitives unmapped; those
also keep their core material.

For standalone JSON glTF or GLB bytes:

```rust
use tria::{Imported, assets};

fn choose(bytes: &[u8], ordinal: usize) -> Result<Imported, Box<dyn std::error::Error>> {
    let limits = assets::Limits::default();
    let names = assets::inspect_gltf_material_variants(bytes, limits)?;
    println!("Authored variants: {names:?}");
    let chosen = assets::load_gltf_with_material_variant(bytes, limits, ordinal, |_| None)?;
    assert_eq!(chosen.active_material_variant(), Some(ordinal));
    Ok(Imported::from_parsed_gltf(&chosen)?)
}
```

The names inspector parses metadata only; it does not fetch resources or validate
all buffer declarations, accessors or images. Use `inspect_gltf_dependencies`
for the existing external-resource preflight, or
`inspect_gltf_dependencies_with_material_variant(bytes, limits, ordinal)` for
preflight with an explicit selection. Supply borrowed or owned bytes through
the selected loader's resolver for sidecars. Variant mapping metadata,
including inactive primitive mappings, and the requested ordinal are validated
before resolver callbacks. Each variant name, mapping and variant-index entry
counts against the existing decoded metadata budget, alongside the separate
source JSON token/depth cap. Duplicate indices across an individual primitive's
mappings, invalid references and malformed recognized payloads are rejected.
Valid optional or required declarations use the same validation and selection
rules; other unsupported required extensions retain their existing rejection.

Selection happens before decoding primitive geometry because different materials
may request different primary UV streams. Existing sampler, texture-transform,
complementary-map, geometry, and texture decoding restrictions still apply.
The selected native stage reuses the original mesh resources across nodes, but
another colorway requires another parse/import. There is no in-place switch,
per-node override, lazy texture/network fetching or new shader capability.
The parser retains source material resources under existing limits; it does not
prune all inactive image bytes. The asset-enabled Web entry exposes
`models.inspectMaterialVariants(bytes)` and a numeric `ModelOptions.materialVariant`
on `loadGlb`, `loadGltf` and `load`. Names are metadata-only, in source order;
choose by zero-based ordinal before dependency reads or omit the option for
core materials. `loadGlb` remains standalone and `load` preserves redirect-based
relative sidecars. The asset-free base entry still does not expose models.
The raw asset-enabled module offers additive selected loaders and manifest
methods, alongside its unchanged default loaders.

`GlbExport` and the existing Web scene GLB exporter write ordinary current
materials, without recreating the variant table or primitive mappings. Such
flattening preserves supported selected appearance, not variant authoring,
original resource indices, or arbitrary original GLB bytes. The native test
fixture independently compares uncompressed textured choices and fallback
materials, primary UVs, picking and ordinary flatten/reimport on the CPU. This
is bounded load-time interoperability, not a Khronos conformance certification
or a runtime configurator. See the [ratified extension](https://github.com/KhronosGroup/glTF/tree/main/extensions/2.0/Khronos/KHR_materials_variants).

### Shared instanced-node morph weights

For an unskinned EXT mesh node with morph targets, the authored finite
node weights are the shared initial weights of its generated mesh-bearing
children. The original transform node has no mesh or weight override;
ordinary nodes referencing the same mesh keep their own weights or its
default weights. A missing override still uses the mesh defaults. Each
generated override element counts against the existing aggregate sample
budget before copies are allocated. A shared source weights animation
continues to target the original node and resolves on its generated children
without duplicating channel keys. Clips that do not animate that weight
channel use the shared authored initial override. This is imported
node-wide rest and playback support, not an EXT individual-instance
attribute, instanced skinning, or automatic EXT animation re-export.
Ordinary static GLB flattening and native CPU geometry retain the tested
visible rest pose; original EXT authoring is not reconstructed.

### Instance RGB color convention

The renderer-aware glTF path also accepts the conventional in-range linear
RGB FLOAT VEC3 `_COLOR_0` custom attribute written by the Three.js r188
instancing exporter, on triangle-only instance groups. Each decoded color
element counts against the existing sample budget. Finite out-of-range values,
other component/shape conventions and unrelated custom attributes are omitted
with a warning; nonfinite data in the admitted format is rejected. The legacy
wrapping-only Asset route still ignores custom attributes. This is not an
additional standardized EXT attribute or arbitrary shader-attribute support.

The color multiplies only the three base-color factors. Identity-white and
equal tints reuse the ordinary or same material variant; distinct tints can
share the original geometry and texture sampling views. Variant creation is
bounded by the existing primitive-instance limit. Authored transforms, alpha
policy and shared morph animation remain unchanged. Flattened GLB re-export
can preserve the resulting material RGB factors; reconstructing the original
EXT instancing authoring is outside scope.

## Authored glTF cameras (native)

Use the filter-aware parser to retain camera definitions and their source-node
references, independent of the legacy wrapping-only `Asset`:

```rust
use tria::{assets, Imported, ImportedCamera};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let document = br#"{
      "asset":{"version":"2.0"},
      "cameras":[{"type":"perspective","perspective":{"yfov":1,"znear":0.1,"zfar":100}}],
      "nodes":[{"camera":0,"translation":[0,0,5]}],
      "scenes":[{"nodes":[0]}]
    }"#;
    let parsed = assets::load_gltf_with_sampler_filters(document, Default::default(), |_| None)?;
    let model = Imported::from_parsed_gltf(&parsed)?;
    let binding = parsed.camera_bindings()[0];
    let node = model.nodes[binding.source_node].expect("camera in selected scene");
    let camera = ImportedCamera::from_gltf(
        &parsed.cameras()[binding.camera_index], &model.stage.scene, node, 16.0 / 9.0,
    )?;
    let ImportedCamera::Perspective(camera) = camera else { unreachable!() };
    let _frame = model.stage.extract_with_camera(
        camera.view_matrix()?, camera.projection_matrix()?, camera.eye(), true,
    )?;
    Ok(())
}
```

Camera resources and bindings are in original source order; shared resources are not
duplicated and unbound definitions have no binding. A node excluded from the selected
scene has no live ID. Camera-only nodes and their TRS animations use the normal scene
mapping. Activation returns a native camera snapshot, so resolve it again after
animation or reparenting. It does not replace a default stage camera.

Perspective `aspectRatio` is retained exactly when authored; otherwise activation uses
the supplied positive finite viewport aspect. Use a matching viewport or external
letterboxing for a fixed authored aspect. Orthographic signed magnifications are
retained without viewport rescaling. Both native cameras use the existing right-handed,
[0, 1] depth matrices. Omitted perspective `zfar` remains absent (infinite metadata);
the existing finite native camera cannot activate it, or a field of view at least
π. No arbitrary far distance is substituted. The eye uses the full world translation
and the orientation uses the global TRS rotation without scale, following the existing
negative-X reflection convention. Sheared or singular world transforms, removed
nodes and unrepresentable native look-at poses cannot be activated. In particular,
the rounded unit target must preserve the forward unit vector within a Euclidean
distance of 0.001, rather than silently rotating a camera at large world positions.
Metadata can still be retained for valid source scenes. See the published
[glTF camera definition](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#cameras).

The importer now validates recognized camera projection metadata and references;
malformed camera fields previously ignored can be rejected. Existing source bytes,
JSON depth/token and expansion-entry budgets also bound camera data. Dependency
inspection still does not guarantee semantic validity or activation. The legacy
`load_gltf`/`load_glb` return type and public `Asset` literals remain unchanged and do
not carry camera metadata. Direct `Imported::glb`/`gltf` and the Web SDK do not expose
camera definitions; keep the `ParsedGltf` sidecar for native activation or explicit
authored-camera export. Stage serialization/export does not automatically discover
imported camera definitions or bindings.

Using the original parsed asset and its current imported model from above:

```rust
use tria::export::GlbExport;

let glb = GlbExport::new(&model.stage)
    .asset_cameras(&parsed, &model.nodes)?
    .to_bytes()?;
```

With the native `assets` feature, `asset_cameras` writes all source definitions in
order, including shared or unbound resources, absent perspective aspect/far fields
and original optional names (even duplicate or empty names). It attaches the camera
references to the current visible nodes using the supplied source-ordinal mapping.
Current local transforms and hierarchy are used; camera-only animation can be
included separately with `asset_animation`. Missing mapping entries or `None`
omit only the binding. Explicit foreign, stale, duplicate mapped or hidden camera
nodes (including below hidden ancestors) return a named invalid export error.
Reapplying `asset_cameras` replaces the authored set; a parsed empty set clears it.
This is not automatic camera activation, source-container reconstruction or Web API.

The explicit `GlbExport::camera` accepts a finite perspective camera, and
`GlbExport::orthographic_camera` accepts a native orthographic camera with finite
symmetric bounds (including signed, reversed axes) and nonnegative near clipping.
Off-center bounds cannot be expressed by glTF's orthographic half-extents at the same
camera eye; export returns a named bounds error rather than silently shifting the
eye. A builder writes only the last explicitly selected native pose snapshot.
When used alongside `asset_cameras`, that snapshot is appended as its own camera
definition and root node; authored bindings retain their definition ordinals.
Without the authored opt-in, the original single-snapshot or camera-free export
is unchanged.

## Gaussian splat interchange

Gaussian splats are separate from triangle meshes. The native
`tria::splats::SplatCloud::parse_3dgs_ply(bytes, max_splats)` accepts the
vertex-only, float32 standard 3DGS PLY layout in ASCII or binary little-endian:
position, three DC coefficients, optional complete channel-major spherical
harmonic coefficients for degree 1–3, logit opacity, log scales and scalar-first
quaternions. Additional scalar float32 properties such as unused normals are
accepted, validated for finiteness and otherwise ignored. Degree 0 has no higher coefficients. Required streams, names, declared
counts, exact records and finite representable numeric data are validated.
Saturated opacity logits ±infinity map to zero or one; other nonfinite values
are rejected. Finite positive scales are restricted to the existing operational
range [1e-5, 1e3]. Higher-order SH is summed before clamping negative output;
extreme coefficients that could overflow f32 accumulation are rejected using
a conservative bound. This loader does not orient the model or convert
display-space SH colors into linear-light coefficients.

The caller can lower the hard count cap of 2,000,000. Header and property caps,
a 256 MiB input cap and a separate 256 MiB declared decoded-storage cap apply.
Decoded storage accounts for actual resident Gaussian and SH record sizes.
These are parser/declared storage limits, not a total process memory cap
(including JavaScript/WASM transfer copies and projection/render workspaces).
The historical `parse_ply` remains a more permissive native point-cloud importer.

The separate **native data-only standalone SPZ v3 decoder** is
`tria::splats::SplatCloud::parse_spz_v3(bytes, max_splats)` (also directly in
`tria_splats`). It returns `DecodedSpz`: inspect `version()` (3),
`antialiased()` (the original flag), and `cloud()`, or consume the wrapper with
`into_cloud()`. The cloud retains numeric source positions, decoded linear
scales, opacity, scalar-first rotations and degree 0–3 SH in the existing
Tria representation. The parser does not reorient a provider's axes or
interpret its color encoding. The antialias bit is retained as metadata,
not applied as a new antialias/mip-splat renderer mode.

The supported profile is one gzip member, SPZ version 3, positive count,
12 fractional position bits, no additional SPZ extension flags or nonzero
reserved header byte. The caller can lower the same two-million hard count
cap. Compressed input and declared packed data are each capped at 256 MiB,
gzip header metadata at 64 KiB, and decoded resident splat/SH storage at
256 MiB independently. Bounded chunks decode the grouped streams into
one cloud; exact payload length, checksum/size trailer, impossible
rotation and trailing or concatenated members are checked before a
successful return. These are not total process memory limits. SPZ
versions 1/2/4, Gaussian-specific glTF, automatic format detection and
SPZ export are not supported here. See the independently
authored [fixture and scope](evidence/r41-spz-v3-fixture/README.md) for
the test-first data contract and
[official SPZ v3 wire source](https://github.com/nianticlabs/spz/tree/467602e5fb483717f1b83a7cc3b63a11d1f1b6ab).

For Web, `engine.splats.loadPly(bytes, maxSplats)` loads the strict layout from
`ArrayBuffer` or `Uint8Array`, enforcing the count and byte caps at the SDK
boundary before passing the view to the WASM bridge. A rejected load leaves the
previous resident cloud and projected batches intact. Success clears old splat
draw batches; call `engine.splats.project()` before drawing and after changing the
camera. `shDegree()` reports the loaded schema's degree even when the file has
zero vertices, and returns 0 when there is no cloud. `telemetry().splats` is the
resident count. The existing `loadPacked` path is degree-zero only.

Both CPU-capable Web entries also expose the explicit
`engine.splats.loadSpzV3(bytes, maxSplats)` route for the same standalone gzip
SPZ v3 profile. The SDK checks liveness, the count ceiling and exact local
`ArrayBuffer`/`Uint8Array` byte range before the WASM copy; the native parser
enforces all compressed, packed, resident and gzip metadata limits. The return
value is copied metadata `{ count, version: 3, antialiased }`. Failed input
leaves the previous resident cloud and projected batches intact; success replaces
the resident cloud and clears projected batches until explicit perspective
projection. It does not change the camera, reorient axes, transform producer
colors or select an antialiasing mode.

Projected splats retain the existing EWA rendering path and its numeric linear
RGB convention. Different producer color spaces, opacity filtering, compositing
and antialiasing may differ from other viewers; this is a file interchange
boundary, not photometric parity. The resident cloud is not selected by the
triangle picker or persisted in scene JSON. SPZ and Gaussian-specific glTF
extensions are separate formats, not supported by this PLY loader.

### Compression and feature selection

| Native build | Draco | BasisU |
|---|---|---|
| Default `tria-assets` (or `tria` with `assets`) | Enabled | Disabled; a valid optional core PNG/JPEG fallback is selected |
| `tria-assets --no-default-features` | Disabled; valid optional Draco assets use core accessor fallback | Disabled |
| `tria-assets --features ktx2` | Enabled | Enabled |
| `tria-assets --no-default-features --features ktx2` | Disabled | Enabled |

A required Draco/BasisU extension without the relevant feature is rejected before resolving sidecars.
With Draco enabled, only triangle-list compressed primitives are supported, not Draco triangle strips.
The compressed attribute map may be a subset of the primitive's attributes: additional supported
core attributes and ordinary POSITION/NORMAL/TANGENT morph target accessors are read normally,
aligned to the **decoded point order**. This is not compression of morph target streams themselves;
exporters must align ordinary target deltas to the reconstructed base mesh, not assume the original
uncompressed vertex order. Compressed declarations and core accessors are checked against that
point count; flat-normal expansion remaps every retained stream and consumes the same morph-sample
budget as ordinary geometry. The ordinary target names, defaults, node weights and animation keys
are retained. Tests use project-authored Blender 4.5.18 compressed geometry, UV/color and
normal/tangent/skin side streams, plus independently authored ordinary dense and sparse target
accessors. Optional compression with a complete core fallback also works when Draco is disabled;
required compressed base data still needs the feature. GLB authoring writes ordinary decompressed
geometry and named targets; it does not re-encode Draco.

For a texture with an optional AVIF alternative and a core fallback, the asset crate selects the core image.
AVIF-only texture data is not decoded; even a successfully parsed asset may therefore fail when
instantiated as a textured stage. The shipped Web modules do not automatically enable the native
KTX2 feature; a browser's ability to load an individual AVIF image does not imply AVIF support
inside a glTF asset.

From the workspace root:

```sh
cargo run --locked -p tria-assets --features ktx2 --example inspect_asset -- model.glb --exercise
cargo test --locked -p tria-assets --no-default-features --test draco_mixed
cargo test --locked -p tria --no-default-features --features assets,tria-assets/ktx2 --test r13_asset_interchange_soak
```

### Texture decoding and rendering

| Path | Result | Important limits |
|---|---|---|
| `Asset::decode_texture_with_limits` / `decode_image` | Ordinary PNG/JPEG/WebP/TGA, Windows BMP24/BMP32 or legacy single-level DDS DXT1/BC1, DXT3/BC2, DXT5/BC3, or tightly packed BGR24/BGRA32 to RGBA8, or KTX2 level-zero RGBA8 when enabled | TGA types 2/10 (24/32-bit truecolor or selected opaque 16-bit RGB555), 3/11 (8-bit grayscale or selected 16-bit grayscale plus alpha), and 1/9 (8-bit indices into an explicit 24-bit BGR palette), uncompressed or RLE. Indexed entries expand to opaque RGBA8, honoring the palette's first index and all four image origins; out-of-range indices, malformed palette declarations and truncated/overrunning packets fail. Other indexed depths and palette alpha are not supported. Per-call limits. |
| Ordinary Windows BMP24/BMP32 via `decode_image` or caller-owned MTL image sidecars (native and asset-capable Web entry) | Owned, top-left row-major opaque RGBA8 from BGR triples or BGRX quads; positive and negative file row orientations; four-byte scanline alignment, discarded padding and unused X byte | Exact 14-byte file header and 40-byte `BITMAPINFOHEADER`, one plane, 24-bit or 32-bit uncompressed `BI_RGB`, no color-map metadata, immediate exact pixel array (offset 54), exact file size and zero or exact declared image size. Encoded-byte, dimension and pixel limits, checked extent and fallible output reservation before decode. No BMP export, 16-bit formats, alpha BMP, RLE, bitfields, palettes, OS/2 or extended DIB headers, arbitrary extra data or glTF BMP MIME adoption. |
| Ordinary DDS DXT1/BC1, DXT3/BC2 or DXT5/BC3 via `decode_image` or caller-owned MTL image sidecars (native and asset-capable Web entry) | Owned, top-left row-major straight RGBA8, with cropped edge blocks. DXT1 uses RGB565 expansion and either four-color interpolation or the legacy three-color/one-bit-alpha convention (transparent black for selector 3 when the first packed endpoint is not greater than the second). DXT3 uses sixteen independent explicit four-bit alpha values (least-significant nibble first, expanded by 17) and four RGB565 colors regardless of endpoint order, retaining RGB at zero alpha without premultiplication. DXT5 retains both BC3 alpha modes and independent four-color interpolation. | Legacy header and FourCC only, ordinary two-dimensional single-level surface, coherent dimensions/linear size/caps and exact compressed payload. Encoded-byte, dimension and pixel limits and checked allocation apply before decode. No DDS export, DXT2/4 premultiplied-alpha formats, DX10, mip chains, arrays, cubemaps, volumes, other DDS codecs, automatic GPU-compressed texture upload or glTF DDS extension. The native texture slot controls sampling color space as before. |
| Ordinary tightly packed legacy DDS BGR24/BGRA32 via `decode_image` or native caller-owned MTL image sidecars | Owned, top-left row-major straight RGBA8. BGR24 supplies opaque alpha; BGRA32 preserves each authored alpha byte and RGB even at alpha zero. | Ordinary single-level two-dimensional legacy header, explicit RGB or RGB plus alpha pixel-format flags, zero FourCC, 24/32-bit BGR/BGRA with exactly the corresponding channel masks, tight declared row pitch and exact complete payload. Encoded-byte, dimension and pixel limits, checked extent and fallible allocation before decode. No padded rows, alternate masks, BGRX, mip chains, DX10, DDS export, compressed GPU upload or glTF DDS extension. |
| `decode_ktx2` (`ktx2`) | Level-zero RGBA8 of RGBA8 UNORM/sRGB or LDR ETC1S/UASTC. Verified raw/ZLIB/Zstandard RGBA8, ETC1S BasisLZ and UASTC raw/Zstandard controls | Single image plane; validates header/table, declared mip byte lengths and dimension/pixel caps before loading image data. Plain (non-supercompressed), non-array 2D RGBA8 honors explicit `KTXorientation` rd/ru/ld/lu in the decoded top-left level zero; omission/rd retain their original byte order and malformed or duplicate orientation declarations are rejected. Other admitted layouts retain their existing orientation behavior. No color/alpha conversion or original mip-chain retention is implied. |
| `decode_ktx2_compressed` (`ktx2`) | LDR Basis to BC7, ETC2 RGBA8 or ASTC 4×4 block mips | Explicit transcode, not arbitrary compressed KTX2 conversion; checks all mip ranges/lengths. |
| Ordinary `Imported` / GLB stage | RGBA8 level zero in a native `Texture`; sampling color space is determined by the material slot | KTX2 imported here is decoded to RGBA8, not automatically uploaded as a compressed GPU texture. Mips can be derived, not restored from original KTX2. |
| Manual compressed `Texture::from_compressed` | GPU block mips supplied by the app as `CompressedMip` values | Choose a corresponding linear or sRGB `CompressedFormat`; base dimensions must be multiples of 4 and each mip layout validated. GPU adapter must support the chosen format. Software samples and unsupported GPU formats use white, not a decoded copy. |

The selected 16-bit grayscale-plus-alpha TGA route accepts type 3 (raw) or
11 (RLE), with no color map or color-map metadata, exactly eight attribute bits,
and all four image origins. Each stored luminance/alpha pair becomes straight
RGBA8 (L, L, L, A), retaining luminance even when alpha is zero. It validates
the complete selected payload before reserving output, under the existing
encoded-byte, dimension and pixel caps. An exact TGA 2.0 footer is accepted
only with both extension/developer offsets zero, outside the pixel payload.
Other tails and incomplete or overrunning packets fail; repeated RLE packets
must stay within one scanline, while literal packets may span rows. Existing
other supported TGA routes retain their prior behavior. Ordinary caller-owned
native MTL image sidecars use the same decoder and existing material-slot
color-space rules.

For 32-bit truecolor TGA types 2/10, a descriptor with zero attribute bits
uses opaque RGB: the fourth stored byte is ignored and output alpha is 255.
An explicit eight-bit alpha channel is retained, including RGB under alpha
zero. Existing handling of other attribute counts, metadata and footer
layouts is unchanged.

The selected opaque RGB555 truecolor TGA route accepts type 2 (raw) or 10
(RLE), 16-bit packed little-endian pixels, zero attribute bits and no color
map or color-map metadata. Each five-bit red, green and blue channel expands
to the nearest 8-bit value across the full 0–255 range. Bit 15 is unused:
alpha is always 255. The same complete-payload preflight, caps, four origins,
scanline repeat rule and optional exact zero-offset TGA 2.0 footer apply.
Native image decoding and caller-owned MTL image sidecars (including the
asset-capable Web entry) use this route. No other 16-bit TGA layouts,
including one-bit alpha, extension/developer metadata interpretation,
premultiplication or whole-process memory guarantee.

The ordinary Windows BMP24/BMP32 route uses the existing native memory image
decoder and authored MTL sidecar resource path. It ignores pixels-per-meter
metadata and scanline padding, reads little-endian header fields and BGR triples
or BGRX quads, and emits opaque RGBA8 in top-left order. For 32-bit `BI_RGB`,
the unused high byte is ignored even when it is zero or nonzero, never inferred
as alpha. It does not apply a color-profile conversion;
the existing material texture slot determines sampling color space. The byte
and pixel bounds describe the admitted source and decoded image, not total
process memory. The general unknown-image diagnostic and existing non-BMP
routes retain their prior behavior.

Keep RGBA8 data if the same stage must render on the software renderer or export GLB.
A GPU-only compressed texture has no decoded source for those paths. Its white CPU
sample is a placeholder, not the image; GLB export returns `ExportError::CompressedTexture`.
The KTX2 preflight bounds known image/mip sizes, including sub-block tail levels, not
every third-party codec's temporary workspace or total process memory. Original mip
levels and legacy zeroed DFD metadata are accepted within the supported format boundary.

OBJ optional vertex colors convert RGB from sRGB to linear; alpha remains a
linear component. A colored primitive fills uncolored corners with opaque white,
including corners preceding the first authored color. The seam-aligned stream is
retained in both `primitive.colors` (the legacy asset sidecar) and
`primitive.mesh.colors()` (the native rendering and export stream). Entirely
uncolored material batches retain no color stream. GLB export preserves the
retained linear RGBA as `COLOR_0`; the existing native OBJ writer remains RGB-only.

For generated OBJ normals, the existing area-weighted smoothing convention now
accumulates face areas in source order across material batches of the same mesh.
A `usemtl` change (including a repeated name) keeps its distinct primitive and
material binding without hardening a shared source-position normal in the same
smoothing group. Explicit `vn`, `s off`, different smoothing-group IDs and the
importer's existing `o`/`g` mesh boundaries remain independent. Output vertices,
UV seams, color streams and the per-batch/index/vertex budgets are unchanged;
material batches are finalized once the current mesh's face areas are known.

Tria uses a right-handed, Y-up scene, column vectors and local translation × rotation × scale.
The importer converts glTF XYZW rotations to scalar-first quaternions. UVs start at the top
left. OBJ texture V is converted to `1 - v`. glTF texture V is unchanged. For glTF,
`primitive.uv_sets` holds the decoded authored coordinate sets aligned to the imported
vertices (remapped on flat-normal expansion). `primitive.mesh.vertices()[i].uv` holds
the selected raw sampling set; each map applies its own `UvTransform` at sampling time.
The primary set belongs to base color, otherwise the first used slot in the order normal,
metallic-roughness, occlusion, emissive. Base color reads the primary set. On triangle geometry,
normal, metallic-roughness, occlusion and emissive may instead
read the other of authored UV0 and UV1, independently, when the decoded coordinate
streams exactly match the actual primary and complementary mesh streams. Each slot
applies its transform to its own sampling coordinates. No additional UV set is synthesized.
A non-primary map outside that bounded support, or with a missing/incompatible set,
is omitted with a warning for that drawable; equal coordinate arrays can share the
active set as before. A missing selected
set with a non-default transform or set number is an import error. The default-UV0 path
can tolerate absent coordinates by supplying zero UVs; this is compatibility behavior,
not proof of a valid textured glTF.
When UV1 is selected and the asset also supplies UV0, `MeshData::source_uv0` retains the
original UV0 as the complementary stream. Direct GLB export restores both streams
and writes each supported normal, metallic-roughness, occlusion or emissive slot's own
`texCoord` ID, while the other
retained slots name the primary set. Equal-array aliases retain the primary-set spelling.
This metadata follows CPU morph/skin baking, weld and transform operations. The weld key
includes authored UV0, so its seams are not erased. R45 extends the original AO/emissive route to packed metallic-roughness: the
linear G/B channels still multiply authored roughness/metallic factors, and
the slot uses its own effective texture coordinates and KHR texture transform.
A packed ORM image may share its view across slots using the same selector, or
use distinct logically budgeted views for different selectors without copying
the decoded pixels. R46 also admits the complementary normal map. CPU and GPU
use its own transformed UV domain for sampling and the existing derivative
tangent frame; authored tangents still take precedence. This does not introduce
MikkTSpace tangent generation or broaden normal/morph/skin or anisotropy texture
support.
The selector belongs to the immutable
texture sampling view (per material slot), not the decoded pixels: distinct primary and
secondary views can share pixels but are separately counted against the logical stage
budget. Assigning an ordinary replacement texture uses the primary coordinates. Updating
the pixels of a Web texture handle retains its view's selector; rebuilding the same
number of vertices through Web geometry updates retains authored UV0. A cardinality
change that would lose this hidden stream cannot be used by a still-bound secondary
sampling view. Geometry-only picking reports the primary UV as before.

Merging meshes with different primary-UV conventions, rebuilding base geometry with
smooth normals or wireframes, or creating simplified LOD geometry (grid/QEM) can drop
original UV metadata instead of inventing coordinates. Do not reuse an imported
secondary sampling view across incompatible mesh/primary conventions; rendering
and GLB export reject a missing complementary stream, but topology-changing rebuilds
may retain UV1 without preserving the source convention. Wireframes have no texture
coordinates; their base vertices have zero UVs. UV2+, arbitrary per-slot
coordinates, nontriangle secondary PBR maps and custom shader
secondary UV access remain outside this stage-rendering support.
QEM with an already-small mesh returns its unchanged clone.
Scene JSON snapshots report original UV0 as left out and do not preserve texture view selectors; arbitrary rebuilt meshes
and higher UV sets still require the source Asset for full authoring fidelity. Interpret base-color and emissive RGB as sRGB,
and normal, occlusion and metallic-roughness samples as data. The glTF normal map
scale is a finite signed scalar: a negative value reverses both tangent-space XY
components, zero disables perturbation, and positive values retain the usual
strength. Occlusion strength remains in [0, 1]. In an OPAQUE material,
the renderer sets base-color alpha to one and may discard original texture alpha.
Vertex alpha remains authored geometry but does not enable coverage transparency,
even when `KHR_materials_transmission` is present. Optical transmission still uses
the existing sorted approximation; it does not change alphaMode to BLEND.
GLB export chooses alphaMode from coverage (explicit mask or blend / factor alpha),
not from optical transmission. Explicit BLEND and MASK continue to use coverage
alpha alongside their existing optical approximation; explicit zero BLEND coverage
remains absent rather than acquiring a minimum optical opacity. Tria does not
promise full physical refraction, and flat line/point primitives do not model optical transmission.
The ratified `KHR_materials_ior` legacy specular-glossiness compatibility mode
uses an authored IOR of zero (ordinary IOR values are at least one). Tria
preserves that zero in the parsed asset, material, SceneDocument and GLB export;
CPU and GPU rendering use a large finite effective IOR (1e10) for that sentinel.
The effective value is not substituted in authoring data. This uses the existing
optical approximation and does not implement legacy specular-glossiness import,
animation-pointer/interactivity, or a new refraction model. Thin-film
`iridescence_ior` remains a separate ordinary >=1 value.
For MASK materials, a finite nonnegative cutoff greater than one is valid glTF and
makes the entire draw invisible. Tria retains the exact cutoff and authored geometry,
but skips the draw in color, shadow and outline rendering. Geometric picking remains
alpha-independent. Ordinary cutoff values from zero through one keep their existing
per-fragment behavior.
The parsed Asset retains the encoded image; an opaque render-stage re-export need not
preserve its hidden alpha channel.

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
clip, even when the longest source channel affects only weights. Key times must normally
be finite, nonnegative and strictly increasing; `Limits::allow_duplicate_key_times`
opts in to collapsing adjacent identical times to their last key. Decreasing times still
fail. One-key cubic sources are tolerated as constants, even though the glTF specification
requires at least two cubic keys; GLB export writes an equivalent STEP constant.

A skin retains one inverse bind per joint. The accessor may legally be longer than the
joint list, but the full declared count is charged to the sample budget and its dense
or sparse span/values are checked. Only the required prefix is allocated and retained;
a short accessor or invalid used inverse bind fails. If the accessor is present, missing
elements are not invented; if it is absent, the format's identity default is used.

## Resource budgets

| Default limit | Scope |
|---|---|
| 64 MiB | Source bytes |
| 128 MiB | Sum of referenced buffers, MTL libraries and retained encoded images; an embedded image is charged again when copied from a buffer. Meshopt decoded bytes also debit this budget, and Draco's decode uses the remaining byte cap. A separate image decode checks its encoded bytes against the caller's per-call buffer cap. |
| 2,000,000 vertices | Cumulative output across primitives. glTF charges the greater of source and expanded counts per primitive. OBJ source tables also have this per-table limit. |
| 6,000,000 indices | Cumulative indices after topology conversion, including strips, fans and line loops. |
| 3,000,000 samples | Animation input/output accessor elements, declared inverse-bind matrix count, morph vertices and additional UV samples. Not a count of scalar bytes. |
| 500,000 entries | JSON structural token budget, instance expansion budget and OBJ metadata budget. |
| 8,192 per dimension and 16,777,216 pixels | Per-call image decoding limit. `decode_texture_with_limits` overrides it independently of parsing. |
| 512 MiB default stage texture budget | Aggregate *logical* RGBA8 size of distinct image/wrapping/color-space/alpha-policy/filter/UV-selection views, even when they share immutable CPU pixels. Repeated identical views do not count again. |
| 2,000,000 deformed vertices / 500,000 primitive instances | Additional hard stage limits when instantiating imported assets. |
| 64 Mi pixels per native RGBA texture | Hard texture-construction limit even if the caller raises the asset decoder's pixel cap. |

JSON nesting has a hard depth cap of 64. OBJ ear clipping also has a cumulative work cap.
The explicit `Imported::glb_with_limits` and `Imported::gltf_with_limits` methods
apply the specified image dimensions/pixels on stage decoding; their final byte
budget is a separate logical aggregate. If a parsed asset is later passed to
`Imported::from_asset` or `Imported::from_asset_with_texture_budget`, the stage's
per-image decode uses default image limits, not the previously supplied parser's
custom limits. The decoded-stage budget is checked on newly decoded views, not
a guarantee against all temporary decoder allocations.

The limits constrain specific data structures. They do not bound total process memory or
CPU time. Caller allocations, temporary arrays, decoder internals, scene instances and
renderer uploads add to the cost. For hostile public uploads, impose request, process
memory and time budgets outside the importer and keep each resolver restricted.

## GLB export is stage authoring, not lossless source conversion

`GlbExport::new(&stage)` writes an ordinary binary glTF 2.0 file. It writes the visible node
tree, supported mesh streams, named morph targets, five core textures as PNG, retained material
factors and stage punctual lights. Attach one optional native camera snapshot with
`GlbExport::camera` (perspective) or `GlbExport::orthographic_camera` (symmetric
orthographic), original native glTF camera resources and live node references with
`asset_cameras` (the `assets` feature), clips with `clip`/`animation`/`asset_animation`,
and skins with `skin(node, &skin)`. The exporter does not discover original source clips or skeletons from
the live stage. For actual authoring use the unbaked source geometry and a selected-scene node
mapping rather than a CPU-deformed snapshot.

These are explicit loss boundaries: source mesh/material names and arbitrary extras do not
have general stage destinations; arbitrary vertex semantics and higher UV sets are not
round-tripped. Geometry compression (Draco/meshopt) and texture compression (KTX2) are not
re-encoded. RGBA texture bytes can be converted between linear and sRGB for the target
glTF slot; the alpha policy and original mip metadata are not guaranteed to survive. A
GPU-only compressed texture fails rather than being exported as fake RGBA.

Effective Unlit materials (including the legacy `unlit` flag) write
`KHR_materials_unlit` without mutually incompatible physical extensions. Dormant
clearcoat, sheen, iridescence, specular, anisotropy, IOR and triangle emissive-strength
extension parameters are omitted from the wire, not removed from the live material.
Base color, supported texture slots/transforms, alpha coverage and double-sidedness
keep their ordinary export semantics. Physical sibling materials keep their own extensions,
including when sharing the same decoded image or mesh. Visible nonempty Unlit draws with
positive transmission are rejected as `ExportError::Invalid` for `transmission`
(including MASK coverage); flat lines/points with a nonzero authored emissive factor
and an incompatible emitted emissive-strength extension are rejected for
`emissive_strength`, because their native emissive contribution would otherwise change.
These checks apply in the visible export scope before shared caches. Hidden, masked-layer,
empty or unrelated draws do not contribute. This is not a renderer change, a lossless
physical-material conversion, or a guarantee of styled flat geometry equivalence.
Light hierarchy/animation, original imported camera resources/bindings unless explicitly supplied, ignored material-extension maps, unsupported source
sampler filter pairs, original image codec/profile, arbitrary material shading models, environment,
shadows, particles, splats, debug lines and image effects do not survive as equivalent authored
glTF features. Lines and points export basic topology, not renderer-specific sizes or dash styles.
World-space sun, directional and spot light axes are converted to local -Z rotations with
stable half-angle arithmetic near the antipode. An exactly axial direction leaves the
light's roll undetermined, and the original light node hierarchy and roll are not reconstructed.
Normals, tangents and rotations are normalized, skin weights normalized, and some equivalent
constant/terminal animation keys may be rewritten. Oversized or unrepresentable values return
an error. Re-exported source bytes need not match the original container.

The tested shape-key and mixed Draco/core/Basis round trips below verify particular retained
signals, not general byte-for-byte preservation of arbitrary third-party files.

## Fixtures and reproducibility

The [fixtures directory](../crates/tria-assets/fixtures/) contains original models.
`build_gallery.py` generates an engraved brass orrery with a procedural 512 × 256 PNG.
The node named `Atlas` rotates around its own Y axis under a tilted parent.
`build_ribbon.py` creates the skin and morph check. Both use Python's standard library.
The Wayfinder OBJ and MTL exercise negative indices and a concave polygon.
The gallery has 12 nodes, 9 mesh resources, 7 materials and 36,552 triangles.
The original Blender shape-key and Draco triangle/quad fixtures and the synthetic
optional BasisU/PNG GLB are reproducible with their neighboring generator scripts.
Those fixtures contain no third-party model or texture bytes.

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
- [Draco compression and mixed attributes](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_draco_mesh_compression/README.md)
- [KTX2 specification, level index and DFD](https://registry.khronos.org/KTX/specs/2.0/ktxspec.v2.html)
- [BasisU glTF texture extension](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_texture_basisu/README.md)
- [Wavefront OBJ reference](https://paulbourke.net/dataformats/obj/)

## Round 4 asset boundary

CPU tangent morphs preserve the tangent handedness, and GLB export scales the tangent delta with the base tangent normalization. A tangent morph requires a declared base tangent. For glTF triangles without authored NORMAL, flat normals are generated and the authored TANGENT and its morph deltas are ignored after validation, as required by glTF 2.0.1. The tangent target slot and other offsets retain their indexing. This does not introduce new tangent synthesis or change nontriangle geometry. Native nearest sampling exports a nearest sampler. Filter-aware glTF import also accepts the exact explicit NEAREST/NEAREST pair; wrapping-only assets and other non-default pairs retain the previous linear fallback. The later bounded dual-UV support is described above: normal, metallic-roughness, occlusion and emissive on the complementary authored UV0/UV1 stream of triangles.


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
the decoded multikey weight streams and interpolation, including morph-only animations,
subject to the earlier-described terminal hold, one-key cubic STEP conversion and normalized
rotation values. Original normalized-integer encodings are not re-created.
The caller must attach unbaked meshes with their original targets, use authored mesh/node
weights, and explicitly bind skins when needed; a CPU-deformed `Imported` stage is not a
full-fidelity authoring snapshot. Missing mappings omit their channels rather than inventing
keys. An existing transform clip's name is unchanged; the combined API takes the desired
glTF animation name explicitly.

The Web asset-capable entry exposes this authored-clip path explicitly as
`engine.exportGlb({ animations: true })`. Its default snapshot still omits
clips. Imported live node IDs are resolved rather than matched by name;
models are visited by ID and clips in source order. Hidden/retired target
channels and retired mesh-specific morph drivers are omitted independently
of transformation channels. The writer retains original duration even if
a longer channel is omitted. The current scene snapshot is the default
pose; original channels are not rebased to edited transforms, and the
running mixer, clock, playback options and runtime physics are not baked.
An imported shared instanced morph animation is explicitly unsupported
for this opt-in, not silently dropped. The base entry without model
loading rejects the animation opt-in. The aggregate export preflight
conservatively charges up to 3,000,000 accessor elements (including
possible terminal holds), 500,000 clip/channel/map/visibility entries,
and 64 MiB of clip-name bytes before cloning keys. This does not replace
the independent asset input budgets or bound total export/renderer
memory.

Morph target names are exported as the conventional mesh-level `extras.targetNames` array.
Unnamed slots are empty strings, which are read back as unnamed. Morphed primitives of a node
must agree on the nonzero target count and on names for the same target index when both provide
a name. The importer also accepts meshes mixing a targetless primitive with morphed siblings,
as described by Khronos' current specification source; the targetless primitive remains
static and consumes no dummy morph streams or sample budget. For the published 2021 glTF
2.0.1 specification, export conservatively writes the common target count using a shared
implicitly zero POSITION accessor for any targetless siblings. This adds no BIN bytes and
does not change the native mesh. Reimport of that legacy-compatible representation can
expose explicit zero targets; its shape, animation and effective weights are unchanged. This preserves editable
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
rather than decoding separately for every wrap/color-space/filter combination. A cached raw
(alpha-preserving) image can derive an opaque view without decoding again; a fully opaque
image can share its storage across both alpha policies. If only an opaque version of a
non-opaque image was retained, a later alpha-preserving request decodes the original bytes
again rather than fabricating discarded alpha.

The explicit image limits still govern each source decode. The aggregate texture-view byte
budget still charges the logical RGBA8 size of each distinct image/wrapping/color-space/alpha/filter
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


## Rounds 10–13: focused interchange evidence

| Verified case | Reproduction evidence |
|---|---|
| A 3-matrix inverse-bind accessor shared by a 2-joint ribbon retains the exact joint prefix and equal poses; short/truncated/sparse-invalid data and over-budget declarations fail | [R10 inverse binds](evidence/r10_inverse_bind_accessors.md) |
| Real Blender Draco geometry with ordinary core UV/color/mapping data imports and re-exports with exact retained native streams and decoded pixels | [R11 mixed Draco/core](evidence/r11_draco_mixed_streams.md) |
| Tiny forged ZLIB/Zstandard KTX2 level lengths are rejected before inflation; valid RGBA8, ETC1S and UASTC and all three GPU block targets retain tested outputs | [R12 KTX2 preflight](evidence/r12_ktx2_preflight.md) |
| Bounded synthetic progressive corruption/budget soak; independently built Basis-enabled and PNG-fallback stages return byte-identical GLBs for the same mixed Draco/core fixture | [R13 cross-feature soak](evidence/r13_cross_feature_asset_soak.md) |

These are exact fixture-specific checks, not a new corpus-wide compatibility claim.
The source-backed full corpus records remain historical and keep their original
versions, counts and caveats.

## Exact glTF level-zero sampling

`Imported::gltf` / `Imported::glb` (including the explicit-limit variants) and
asset-enabled Web model loading map explicit glTF `magFilter = 9728` and
`minFilter = 9728` together to the existing level-zero `TextureFilter::Nearest`.
R47 also retains an explicitly authored `magFilter = 9729`, `minFilter = 9729` pair
as bilinear sampling at mip level zero (GPU LOD fixed at zero, anisotropy disabled;
CPU default already samples level zero). Distinct level-zero and ordinary linear
views count separately against the logical texture-view budget, even if they
share immutable decoded texels. GLB export writes their distinct sampler pairs.
Pixel replacement and wrap-only Web sampling changes preserve the authored
level-zero policy. Explicitly selecting the ordinary native or Web filter
(`linear` or `nearest`) replaces that policy, without changing texture IDs.
The ordinary linear default (including LINEAR/LINEAR_MIPMAP_LINEAR) is unchanged.
Mixed, omitted-with-non-default, or unsupported
mipmap/filter pairs retain their existing warning and linear fallback. These are
two explicitly supported level-zero policies, not independent minification/magnification
controls or arbitrary sampler preservation.

The low-level `Asset` and `Texture` structs retain their wrapping-only literal
API, including the old warnings and default filter when used with
`Imported::from_asset`. Native applications needing filter-aware parsed data
can use `tria_assets::load_gltf_with_sampler_filters` and
`Imported::from_parsed_gltf`. This typed wrapper carries one renderable filter
interpretation and explicit linear level-zero metadata per source texture
without adding fields to those existing structs or reparsing glTF. Use the direct explicit-limit facade methods when
per-image decoding must also use custom limits.

Different sampling policies are separate views and count against the logical
decoded-stage texture byte budget. If image and alpha policy otherwise match,
the views can still share immutable decoded RGBA bytes. GLB export writes the
three supported native policies. Distinct sampler and complementary-UV views
of the same immutable RGBA backing reuse one embedded PNG when their source
and destination color-space pair matches exactly. The texture and sampler entries
remain distinct where their policies differ; the per-view logical decoded
budget is unchanged. On re-import, identical logical view policies sharing
an image may coalesce into one native handle as usual; object-handle identity
is not guaranteed by stage export. Independently allocated pixels, even if byte-identical,
and different color-conversion policies are not merged by this cache. This is
resource-preserving stage export, not lossless source metadata or general
content-based image deduplication.
