# `@tria-rs/web`

TypeScript SDK for **Tria.rs v1.0.0**. The scene, physics, particles and splats live in
WebAssembly, and the picture is drawn on the GPU or on the CPU.

| Import | Draws with | glTF models |
|---|---|---|
| `@tria-rs/web` | CPU, also in Node | no |
| `@tria-rs/web/gpu` | WebGPU, WebGL2 and CPU | yes |

Both have the same `TriaEngine`, but only the second module has `engine.models`.
In a browser the selected entry point loads its own WASM; a CPU-only import does not
initialize the GPU-capable module. **The npm tarball contains both modules**, so an npm
installation downloads both. Import a scene's engine and renderer from one module,
not both. In Node the GPU-capable module can also draw on the CPU.

This is an ESM package (`import`), not a CommonJS `require()` entry point. The
examples and source tests below use Node 22.18 or later. The installed-package
release gate records the actual Node and TypeScript versions it exercises; no
untested minimum engine version is declared in the manifest.

### First render in Node (no fixture, browser or GPU)

From a project directory, install an available release tarball, then run the
included example:

```sh
npm install /path/to/tria-rs-web-1.0.0.tgz
node node_modules/@tria-rs/web/examples/first.mjs tria-first-output
```

This uses only the public CPU entry point and a generated sphere. Open
`tria-first-output/first.png`; `witness.json` records the render size, actual
CPU backend, changed pixels and screen extent, geometric center hit and image hashes. In a
built source checkout the equivalent command, from the repository root, is
`node packages/tria-web/examples/first.mjs tria-first-output`.
The pack-and-install release test proves local tarball use, not public npm
registry availability, package ownership or publication.

### Measure the installed module sizes

Inspect the exact local `.wasm` bytes instead of relying on a size table from an
older build:

```sh
node node_modules/@tria-rs/web/examples/wasm-size.mjs
```

From a source checkout, use `node packages/tria-web/examples/wasm-size.mjs`.
The JSON reports uncompressed bytes, reference gzip level-9 bytes, hashes and
zlib version. It is not a measured HTTP transfer: server compression, JS glue,
cache state and bundler settings affect the bytes a browser transfers. The
release test records compressed npm tarball size, unpacked file inventory and
actual per-module byte measurements in `dist/npm/web-package-report.json`.

## On a canvas with the CPU

`engine.renderToCanvas(canvas)` uses the CPU renderer with either an
`HTMLCanvasElement` or an `OffscreenCanvas` that supports a 2D context. In a
dedicated worker, browser support for OffscreenCanvas and ImageData is required.
The method sizes the canvas to the engine's viewport, copies RGBA bytes from
WASM into an ImageData buffer and calls `putImageData`. This does not imply GPU
rendering or DOM input controls in workers.

## On a canvas with the GPU

```ts
import { GpuRenderer, initTria, rgb, TriaEngine } from "@tria-rs/web/gpu";

await initTria();
const canvas = document.querySelector("canvas")!;
const engine = new TriaEngine(canvas.width, canvas.height);
engine.camera.lookAt({ eye: [3, 2, 5], target: [0, 0, 0] });
engine.camera.orbit(canvas);
engine.lights.setSun([0.5, 0.8, 0.4], [3, 3, 3]);
const copper = engine.materials.create({ baseColor: rgb("#e6a879"), metallic: 1, roughness: 0.3 });
const ball = engine.scene.addPrimitive("ball", "sphere", copper);

const renderer = await GpuRenderer.create(canvas);
console.log(renderer.backend); // "webgpu" or "webgl2"

engine.animate((dt, time) => {
  engine.scene.setPosition(ball, 0, Math.sin(time * 2) / 2, 0);
}, { renderer });
```

[`examples/gpu.html`](examples/gpu.html) is a complete page with resizing.

- `GpuRenderer.create(canvas, options)` takes an `HTMLCanvasElement` or an `OffscreenCanvas`.
  It tries WebGPU, then WebGL2. `backend: "webgpu"` or `"webgl2"` forces one, and
  `renderer.fallbackReason` says why WebGPU was not used. Other options are `samples`,
  `shadowMapSize`, `autoRestore`, `onLost` and `onRestored`.
- `render(engine)` draws the engine's scene with its camera and returns the numbers of the
  frame, or `null` if none was drawn. The engine takes the size of the canvas, so
  `engine.pick()` fits the picture.
- `resize(width, height)` takes physical pixels, that is CSS size times `devicePixelRatio`.
- `free()` releases the GPU. Free the engine with `engine.dispose()`.
- A canvas keeps its first context type for good, so do not call `getContext` on it yourself.

### When the browser takes the GPU away

`render()` returns `null` until the device or context is back, which happens by itself, and
the next frame uploads the scene again. `onLost` and `onRestored` tell you about it. If the
device cannot be opened again, or is lost four times in quick succession, `render()` throws,
and `restore()` tries once more. With `autoRestore: false` every loss waits for `restore()`.

For WebGL2, a returned browser context is not itself a newly published
presenter. If it is genuinely lost and returns again during restoration,
the generation must reconcile before a frame can be published. Lost native
presenters retire their owned GPU objects while the context is lost;
subsequent cleanup does not drain the restored context's errors. Synthetic
Node lifecycle controls and the software Chromium browser evidence cover
these scoped paths, not all devices or physical GPU implementations.

### Errors

Errors of the renderer are `TriaGpuError` with a stable `code`:

```ts
import { GpuRenderer, TriaGpuError } from "@tria-rs/web/gpu";

async function tryGpu(canvas: HTMLCanvasElement): Promise<GpuRenderer | null> {
  try {
    return await GpuRenderer.create(canvas);
  } catch (error) {
    if (error instanceof TriaGpuError && error.code === "no_backend") {
      return null; // The caller can use engine.renderToCanvas() on a new CPU canvas.
    }
    throw error; // Do not hide invalid options, ownership errors, or other failures.
  }
}
```

The caller owns any returned renderer and must call `free()` when done. Calling
`GpuRenderer.create()` again on a canvas still owned by a renderer is an error.

## Building a scene

An engine has one object for each kind of thing. What `create` and `add`
return is usually a numeric resource ID. IDs are scoped to the **engine and
resource kind** that issued them: two engines, or a geometry and a material,
may have the same number. Do not exchange IDs between them. Treat removed
resources and IDs from previous scene imports as retired. All of this works
in both modules; only `engine.models` needs `@tria-rs/web/gpu`.

| | |
|---|---|
| `engine.scene` | `addMesh`, `addPrimitive`, `addGroup`, `get`, `remove`, `find`, `setParent`, `setMesh`, `setGeometryAt`, `setMaterial`, `setMaterialAt`, `replacePart`, `replaceParts`, `setPosition`, `setEuler`, `setRotation`, `setScale`, `setVisible`, `setShadows`, `worldBounds`, `worldPosition`, `setWorldMatrix`, `localToWorld`, `worldToLocal`, `localNormalToWorld`, `worldNormalToLocal`, `localDirectionToWorld`, `worldDirectionToLocal`, `readTransformsBatch`, `updateInstancesBatch`, `updateTransformsBatch` |
| `engine.geometries` | `create` from flat lists, `fromStl`, `fromPly`, `fromPcd`, `fromXyz`, `fromVtk`, `fromVox` from file bytes, `fromText` from font bytes and text, `exportStl`, `exportStlMagics`, `exportPly`, `exportPlyEdges`, `exportObj`, `exportPcd`, `update`, `updateIndexRange`, `updatePositionsRange`, `updateColorsRange`, `updateUvsRange`, `recomputeTangents`, `closestSurfacePoint`, `info`, `primitive`, `edges`, `remove` |
| `engine.textures` | `create` from pixels, images, canvases and videos, `load` from an address, `readPixels`, `update`, `updateRegion`, `setSampling`, `remove` |
| `engine.materials` | `create`, `update` and `get` with all options of `MaterialOptions`, `remove` |
| `engine.lights` | `setSun`, `setSunShadow`, `addDirectional`, `addPoint`, `addSpot`, `addRect`, `get`, `updatePoint` and so on, `remove`, `setHemisphere`, `setAmbient`, `enableStudioIbl`, `setHdrEnvironment`, `clearIbl`, `setFogExp2` |
| `engine.models` | `load`, `loadGlb`, `loadGltf`, `loadObj`, `inspectMaterialVariants`, then `model.play`, `model.stop`, `model.find`, `model.material`, `model.getAuthoredCameras`, `model.getAnimationActions`, `model.remove` |
| `engine.physics` | `addGround`, `addSphere`, `addBox`, `addCapsule`, `addStaticMesh`, `raycast`, `joinBall`, `joinHinge`, `joinDistance`, `removeJoint`, `step` |
| `engine.camera` | `lookAt`, `setOrthographic`, `getOrthographic`, `setOrthographicBounds`, `getOrthographicBounds`, `orbit`, `fit`, `fitOrthographic`, `toScreen`, `fromScreen`, `getViewMatrices`, `get`, `getUp`, `ray`, `rayAt` |
| `engine` | `animate`, `update`, `pick`, `pickAt`, `pickPixel`, `pickDrawHits`, `pickDrawSurfaceHits`, `pickRawRay`, `pickRawPointPixel`, `exportSceneJson`, `exportGlb`, `exportGlbBranch`, `importSceneJson`, `dispose` |

- Colors are linear. `rgb("#ff8800")` or `rgb(0xff8800)` converts a CSS color.
- Built-in shapes accept the same `NodeOptions` as `addMesh`, in addition to the
  existing positional and scale arguments. For a hierarchy, author the complete
  local placement before adding the node:

  ```ts
  const assembly = engine.scene.addGroup("Assembly", { position: [1, 0, 0] });
  const paint = engine.materials.create({ baseColor: [1, 0, 0, 1], unlit: true });
  const panel = engine.scene.addPrimitive("Panel", "box", paint, {
    parent: assembly, position: [0, 1, 0], euler: [0, 0.5, 0],
    scale: [1, 2, 1], visible: false,
  });
  engine.scene.setVisible(panel, true);
  ```

  The built-in geometry is still shared within the engine. The old
  `addPrimitive(name, kind, material, position?, scale?)` form is unchanged;
  when passing options, put scale inside the options instead of using a fifth
  argument. Options are resolved before looking up or interning the built-in
  geometry; native node admission still uses the usual cached resource semantics.
- `engine.geometries.fromText(fontBytes, text, {size: 1, depth: 0.2})`
  creates independent indexed static text geometry on both CPU-capable entries.
  Use a caller-owned, attached, fixed ordinary ArrayBuffer or Uint8Array;
  the exact byte view is capped at 8 MiB before the WASM copy. Text is capped
  at 1,024 Unicode scalar values. The Web profile admits only standalone
  conventional TrueType simple glyf outlines; selected composite glyphs,
  variable fonts, CFF/collections, missing glyphs, shaping and bevel are
  unsupported. A font can also be rejected by conservative global maxp
  declared-complexity limits even if the selected glyph is simple. Size is
  0.01 through 100; depth is zero or 0.00001 through
  size. Curve subdivision is fixed; reserved bevel fields must be zero.
  `maxBytes` (default and maximum 16 MiB) caps the complete represented
  static mesh, not the input bytes. Native admission also enforces selected
  glyph, flattened/merged-point and deterministic engine-controlled work
  limits before mesh allocation. This is not a timing guarantee or a claim
  about the outline dependency's internal allocations. No implicit fetch,
  node, material, font-byte retention or broad font compatibility is inferred.
  The returned geometry is retained normally until explicitly removed.
  Explicitly add a mesh node with the returned ID. Existing native text
  extrusion retains its broader separate API and behavior.
- `engine.geometries.fromStl(bytes)` parses a caller-owned binary or ASCII STL
  into an independent static geometry ID on both CPU-capable entries. Pass an
  `ArrayBuffer` or the exact `Uint8Array` subview (maximum 8 MiB, checked before
  copying into WASM; the native parser has its own geometry bounds). Parsed
  positions, indices, flat/fallback normals and any explicit Magics-style
  linear vertex RGBA are retained. This does not add nodes or materials:
  choose and bind a material yourself. Header alpha never sets blending.
  Malformed or oversized input is rejected before creating a resource.
  No implicit fetch, unit conversion, OBJ geometry import or general STL color
  convention is added.
- `engine.geometries.fromPly(bytes)` reads caller-owned ordinary ASCII, binary
  little-endian or binary big-endian PLY into an independent static geometry ID
  on both CPU-capable entries. The native ordinary mesh reader retains its
  supported triangle, explicit edge-only line and point topology, normals,
  UVs, linear vertex RGBA and face UV/color seam splits. The exact source view
  is capped at 8 MiB before WASM copying. The fixed bounded parser also caps
  the header (64 KiB), including its genuine standalone `end_header` line
  and LF/CRLF terminator. Metadata `comment` or `obj_info` containing this
  literal token does not end the header; a missing real terminator is denied.
  It also caps element/property declarations (64/512 aggregate),
  retained records (1 million), source vertices (250,000), scalar reads
  (4 million, including ignored fields and list counts), conservative index
  items (750,000), output vertices (500,000 across both seam phases), and
  selected face/strip index-list corners (1,024). Selected ordinary face/strip
  counts and indices require parsed integral values in declared integer scalar
  domains; signed strip restart is retained. Complete scalar unsigned-byte
  or unsigned-short face RGB and optional same-depth alpha use the full
  declared range and existing color-seam processing. Mixed-depth or
  incomplete groups stay unselected; selected corner-UV, edge and ignored-list
  rules are unchanged. These are logical limits, not total process-memory
  guarantees. Invalid or oversized input consumes no
  geometry ID. Explicitly bind a material/node and release unused geometry;
  no URL fetch, texture attribution, material blending, or Gaussian-splat
  inference is performed. `engine.splats.loadPly` remains a separate API.
- `engine.geometries.fromPcd(bytes)` reads caller-owned ordinary PCD v0.7
  ASCII, little-endian binary or field-major LZF `binary_compressed`
  as independently owned local point geometry on both CPU-capable entries.
  The actual ArrayBuffer or Uint8Array view is capped at 8 MiB before WASM
  copying. The existing native parser also enforces a 16 KiB header, 250,000
  points and 7,000,000 decoded compressed bytes. Scalar F32 xyz, complete
  optional authored normal triples and one optional packed color field
  (opaque U32/F32 `rgb` or scalar U32 `rgba`) are retained in original
  order with identity indices and zero UVs. Explicit PCL `rgba` stores
  `0xAARRGGBB`: sRGB RGB is converted to linear and A/255 is retained
  without premultiplication, even at alpha zero. The color fields cannot
  coexist; float rgba and a nonzero high byte in rgb remain rejected. This
  extends vertex-color import, not a new material, alpha-rendering or PCD
  export mode. The existing writer rejects nonopaque alpha and may export
  a representable all-opaque RGBA cloud as canonical opaque RGB.
  Positive WIDTH × HEIGHT must equal POINTS
  without overflow; organized grids flatten in original row-major order,
  with no retained grid metadata. The bounded exporter still emits HEIGHT 1.
  No welding, sensor-pose transform, arbitrary attributes, network fetch or
  Gaussian inference.
  Bind a node and material explicitly; malformed or oversized input consumes
  no geometry ID. These are format admission limits, not total process-memory
  guarantees.
- `engine.geometries.fromXyz(bytes)` reads caller-owned headerless ordinary
  ASCII XYZ or XYZRGB point geometry on either CPU-capable entry. The exact
  ordinary ArrayBuffer or Uint8Array view is capped at 8 MiB before WASM
  copying; shared backing buffers are rejected. Every physical line is at
  most 4096 bytes excluding LF/CRLF; a final unterminated line is accepted.
  Space, tab, blank lines and full-line `#` comments are allowed. All 1–250,000
  data rows must have uniform width: three finite decimal F32 coordinates,
  or those coordinates and three unsigned decimal sRGB bytes (0–255).
  Independent owned local PointList geometry retains represented coordinate
  bits, signed zero, row order and coincident points with identity indices,
  zero normals/UVs and optional opaque linear RGBA. No welding, scene,
  material, pose, URL, automatic format detection or splat inference.
  Malformed or over-limit input consumes no geometry ID.
- `engine.geometries.fromVtk(bytes)` reads caller-owned ordinary legacy VTK
  2.0/3.0 ASCII or big-endian binary indexed triangular POLYDATA as independent
  local geometry on both CPU-capable entries. The actual ordinary ArrayBuffer
  or Uint8Array view is capped at 8 MiB before WASM copying; shared backing
  buffers are rejected. The native parser caps vertices and triangles at
  250,000 each, structural lines at 4096 bytes, title at 256 bytes and numeric
  tokens at 64 bytes. Finite F32 positions and optional complete authored
  normals retain their original represented bits and stored order, including
  signed zero. Ordered triangle indices retain every occurrence. Optional
  normalized ASCII sRGB or binary sRGB-byte point colors become opaque linear
  RGBA; absent normals and UVs are zero. No welding, triangulation, other cell
  types, arbitrary point/cell data, XML, URL, automatic format detection or
  scene/material creation. Malformed or over-limit input consumes no geometry ID.
- `engine.geometries.fromVox(bytes)` reads caller-owned ordinary single-model
  MagicaVoxel VOX v150 or v200 on both CPU-capable entries. The actual ordinary
  ArrayBuffer or Uint8Array view is capped at 8 MiB before WASM copying;
  shared backing buffers are rejected. A strict MAIN contains SIZE, XYZI
  and optional RGBA leaves, with 1..256 per dimension, up to 4,194,304 cells,
  250,000 unique occupied voxels and 62,500 exposed unit quads. Referenced
  palette entries must be opaque; default or authored sRGB bytes become
  linear RGBA. Emits independent centered Y-up triangle geometry with
  outward face-local normals, zero UVs and deterministic unit faces (no
  internal faces or greedy meshing). Multi-model, scene graph, remapping,
  animation and material chunks, URL reads and implicit node/material
  creation are unsupported. Malformed or over-limit input consumes no ID.
- `engine.geometries.exportPcd(id, maxBytes)` returns an owned ordinary binary
  PCD v0.7 `Uint8Array` on either CPU-capable Web entry. It copies one stored
  nonempty local static identity-indexed PointList, up to 250,000 points. The
  explicit integer budget from 0 to 8 MiB covers the whole file, including its
  canonical header. Finite represented position and normal F32 words (including
  signed zero), original point order and optional opaque sRGB8-lattice colors
  are retained exactly. The RGB word has zero high byte; nonrepresentable
  linear colors and nonopaque alpha are rejected, not rounded. Primary UVs
  must be bitwise positive zero; extra UV, tangent, skin and morph streams and
  omitted/reordered/repeated indices are rejected. No source mutation or new
  geometry ID, compressed export, sensor/world transform, material, scene,
  network or automatic download; bytes remain independent after edits,
  removal or disposal. The byte cap is not a total process-memory guarantee.
- `engine.geometries.exportPly(id, maxBytes = 8 * 1024 * 1024)` returns an owned
  `Uint8Array` of binary little-endian PLY for one stored local static geometry on
  either CPU-capable entry. For example, `const bytes = engine.geometries.exportPly(id)`
  after an explicit geometry edit produces a new independent file snapshot;
  `engine.geometries.fromPly(bytes)` reads it as an ordinary mesh. The complete
  file (including its header) must fit the integer byte cap from zero to 8 MiB
  and the regular 250,000 stored-vertex / 750,000 index-item limits. It preserves
  ordered nonempty triangles or identity-indexed nonempty points, positions,
  authored normals, primary UVs (PLY file V is flipped) and optional float
  RGBA (sRGB RGB, linear alpha). Line topology, empty triangles, nonidentity
  point occurrences, tangent/extra UV/skin/morph streams and colors outside
  linear [0, 1] are rejected rather than silently dropped or clamped. The
  returned bytes are independent of future edits, removal or engine disposal.
  No world/pose bake, scene or material export, texture lookup, GPU upload,
  network request or automatic download occurs. This is a file-byte budget,
  not total transport/process memory or a lossless arbitrary PLY conversion.
- `engine.geometries.exportPlyEdges(id, maxBytes)` is a separate opt-in edge-only
  PLY writer for one stored nonempty static local line geometry on either
  CPU-capable entry. It returns an owned binary little-endian `Uint8Array`.
  Every stored vertex (including unused vertices) and ordered line pair
  (including duplicates, reversals and self pairs) is retained, with positions,
  normals, file-oriented primary UV and optional float sRGB RGB/linear alpha.
  The required complete integer file cap is 0 to 8 MiB, with at most 250,000
  stored vertices and 750,000 index items. Other topology, extra vertex streams
  and colors outside linear [0, 1] are rejected. Returned bytes are independent
  of later edits, removal or disposal and can be read by the ordinary
  `fromPly(bytes)` edge-only route. The existing `exportPly` still rejects lines;
  there is no scene/material/pose, per-edge attribute, mixed-topology, network or
  automatic download behavior. The byte cap is not a process-memory guarantee.
- `engine.geometries.exportStl(id, maxBytes = 8 * 1024 * 1024)` returns an owned
  binary STL `Uint8Array` for one stored nonempty static local triangle geometry
  on either CPU-capable entry. The complete file must fit the integer byte budget
  from zero to 8 MiB (84-byte header plus 50 bytes per facet), and at most 250,000
  stored vertices including unused vertices. At the default budget at most
  167,770 facets fit. It retains indexed facet order, positions and recomputed
  geometric normals; STL does not retain primary UVs or authored vertex normals.
  Colors, tangents, extra UVs, skin/morph streams, lines, points and empty meshes
  are rejected rather than silently omitted. Returned bytes remain independent
  after edits, removal or disposal. Use `engine.geometries.fromStl(bytes)` for
  explicit reimport. No world/pose bake, scene/material export, implicit fetch,
  render or automatic download; this is a file-byte budget, not peak memory.
- `engine.geometries.exportStlMagics(id, maxBytes)` explicitly returns an owned
  Magics-style colored binary STL `Uint8Array` for one stored nonempty static
  local triangle geometry on either CPU-capable entry. The required complete
  file cap is an integer from zero to 8 MiB, with at most 250,000 stored vertices
  and 167,770 facets at the maximum cap. Facet color must be bit-identical at
  all three corners, with one common exactly representable alpha8 (including
  zero), exactly representable sRGB555 overrides or one shared exact sRGB8
  default. No approximate quantization, gradients or additional UV/tangent/
  skin/morph streams. Indexed positions are preserved in occurrence order,
  geometric normal zero components are canonical positive zero, and authored
  normals/primary UVs are not STL fields. Returned bytes are independent of
  future edits, removal or disposal; no scene transforms, material/blend,
  fetch or automatic download. Use `fromStl(bytes)` for explicit reimport.
  The ordinary colorless `exportStl` is unchanged.
- `engine.geometries.exportObj(id, maxBytes = 8 * 1024 * 1024)` returns an owned
  UTF-8 Wavefront OBJ `Uint8Array` for a stored nonempty static local geometry,
  on either CPU-capable entry. The complete file must fit the integer byte
  budget from zero to 8 MiB, with at most 250,000 stored vertices (including
  unused vertices) and 750,000 index items. The writer shares the existing
  triangle position/primary UV/normal, line position/primary UV and indexed
  point position records, including repeated occurrences and their order.
  Applicable texture V is flipped and optional opaque vertex RGB is converted
  to sRGB. Lines omit normals; points omit normals and UVs. Empty meshes,
  tangent/extra UV/skin/morph streams, nonopaque colors and linear RGB outside
  [0, 1] are rejected. Bytes remain independent after edits, removal or
  disposal. The exact file length is counted before output allocation; this
  is not a total transport/process-memory cap. No world/pose bake, scene,
  MTL/material, texture lookup, network or automatic download occurs.
- `engine.geometries.edges(source, angleRadians = 0.02)` derives an independent local
  line mesh containing open borders and creases from a triangle geometry. For example,
  a unit box at the default angle has 12 edges, not its face diagonals. Use a material
  with `line: { width: 2 }`. The finite angle is in [0, Math.PI]; a retired ID or
  non-triangle geometry is rejected. An empty outline is a valid geometry with null
  bounds. This uses the stored base positions, not a world-space or currently posed
  skinned/morphed instance; later source edits or removal do not alter the result.
- `engine.geometries.clone(id)` creates a new, independently editable static geometry
  ID with all stored mesh streams, including normals, UVs, tangents and colors.
  The immutable mesh allocation can initially be shared; updating or removing
  either ID does not alter the other. This is useful when a built-in primitive or
  a duplicated single-mesh prop shares geometry you want to edit separately.

  A clone starts unattached. It does not copy a node, material, model,
  animation or a world-space pose; geometries with skin or morph streams
  are rejected. Unused cloned resources must be released explicitly.

- `engine.geometries.mergeCompatible(ids, maxVertices, maxIndices)` combines already
  compatible static geometries into a new, unattached geometry. The input pieces must
  already share one local coordinate system, topology, optional attribute presence
  and normal-update policy. The result keeps the original vertex order, repeated
  inputs, remapped explicit indices, and every represented stream, including stored
  normals and UVs. Skin or morph streams, incompatible schemas, stale IDs and
  exceeded integer budgets are rejected without altering sources or their bindings.

  Each budget is an unsigned 32-bit integer. The ID list and resulting stored mesh
  payload must each fit 64 MiB; temporary transport memory is additional. No
  transforms, welding, posed geometry, material grouping or automatic node
  rebinding are performed; release unneeded source resources explicitly.

- `engine.geometries.transformed(id, matrix, maxBytes = 64 * 1024 * 1024)` bakes an
  invertible local affine matrix into a new independent static geometry. The
  16 finite column-major numbers must be within float32 range and the original
  bottom row must be [0, 0, 0, 1]. Positions, normals (inverse transpose) and tangent
  directions are transformed; a reflection reverses triangle winding and tangent
  handedness. Other stored streams, including complementary imported UVs, and the
  normal-update policy remain intact. Positions or directions that cannot be
  represented, unusable matrix orientation, skin or morph streams, stale IDs and
  exceeded integer byte budgets are rejected without allocating a resource ID.
  The stored payload is capped at 64 MiB, excluding temporary transport memory.
  Explicitly bind the new resource to a node and release it when no longer in use.
  Nothing is automatically rebound, and no world or animated pose is sampled.

- `engine.geometries.readMesh(id, maxBytes = 64 * 1024 * 1024)` reads the stored
  local xyz positions, explicit indices and topology together as independent, mutable
  typed arrays (float32 and uint32). The combined payload must fit the integer budget
  from zero to 64 MiB; temporary transport memory is additional. The arrays stay valid
  after geometry edits or disposal. This is a copy, not a live view into WASM, not a
  per-node world-space or skinned/morphed pose, and not an export of other attributes.
  To edit the stored positions of every node sharing a geometry, explicitly update it:

  ```ts
  const geometry = engine.geometries.primitive("box");
  const { positions, indices, topology } = engine.geometries.readMesh(geometry);
  for (let i = 1; i < positions.length; i += 3) positions[i] *= 2;
  engine.geometries.update(geometry, { positions });
  // indices and topology remain the independent readback of the original mesh.
  console.log(indices.length, topology);
  ```
  A modified cached primitive is no longer the built-in shape requested by later
  `addPrimitive` calls, as with other geometry updates.
- `engine.geometries.readAttributes(id, maxBytes = 64 * 1024 * 1024)` reads
  a complete owned `GeometryAttributeSnapshot` of the represented stored attributes
  of one static local triangle, line or point geometry, including a valid empty mesh.
  In addition to positions, explicit indices and topology (the unchanged `readMesh`
  contract), it returns flat float32 normals, primary sampling UVs (`uvs`), and any
  stored secondary UV1 (`uvs1`), complementary authored `sourceUv0`, linear RGBA
  colors and xyzw tangents. Each absent optional stream is `null`, distinct from a
  present empty array. On imported geometry that samples UV1, primary `uvs` can be
  UV1 while `sourceUv0` retains the separate authored UV0. The stored numbers,
  including signed zeros and non-unit normals/tangents, are copied rather than
  normalized. Returned arrays stay valid if the geometry is edited, removed or the
  engine disposed. Use explicit geometry updates to edit resources; this read does
  not mutate the mesh, render, allocate a geometry ID, read GPU buffers or sample a
  scene/world/animated pose. It rejects skin and morph streams, missing and retired
  IDs, invalid packets or exceeded byte budgets. The complete represented stream
  payload must fit an integer budget from zero to 64 MiB (header and temporary
  transport memory are additional), in both Web entry points. This is not a live
  Three.js buffer attribute object or arbitrary custom attribute interface.
- `engine.geometries.readAttributeRange(id, attribute, firstVertex, vertexCount, maxBytes)`
  reads only the selected stored static local vertex interval into an owned flat
  `Float32Array`. The `GeometryVertexAttribute` selector is `positions` or
  `normals` (3 floats per vertex), `uvs`, `uvs1` or `sourceUv0` (2),
  or `colors` or `tangents` (4). This uses the same stored meanings as
  `readAttributes`, including signed zeros and authored non-unit values. The
  required integer byte budget is 0 to 64 MiB for just the selected float32 payload
  (temporary transport memory is additional), not the whole geometry. A valid
  empty interval, including at the vertex count, returns an empty array; an absent
  optional stream fails even for an empty interval. Invalid or retired IDs,
  out-of-range intervals, skin/morph streams and invalid transport are rejected.
  Returned arrays remain owned after later edits, removal or disposal. No whole
  mesh copy, indices, render, GPU-buffer readback, pose sampling or mutation.
- `engine.geometries.readIndexRange(id, firstIndex, indexCount, maxBytes)` reads a
  bounded interval of **stored index items**, not vertex or primitive ordinals, in
  either Web entry. A `GeometryIndexRange` contains the topology, total vertex
  count, total stored index count, first index offset and an independent mutable
  `Uint32Array` named `indices`. The explicit integer budget from 0 to 64 MiB
  bounds just the selected payload (four bytes per item); the fixed transport
  header and temporary transport memory are additional. Intervals may cross
  primitive boundaries. An empty interval at any valid offset, including the
  end, returns owned empty indices. Geometries created without explicit indices
  expose their stored identity indices. Imported skin and morph connectivity is
  authored data, not a sampled pose. Invalid or retired IDs, invalid intervals,
  malformed transport and exceeded budgets are rejected. Returned indices remain
  unchanged by subsequent updates, cloning, removal or disposal. No whole mesh
  scan/copy, rendering, GPU-buffer readback or mutation. This is separate from
  the seven existing vertex attribute selectors and from `readMesh`.
- `engine.geometries.updateIndexRange(id, firstIndex, indices, maxBytes)`
  replaces a nonempty interval of stored scalar index items on the same
  static geometry ID, preserving its vertex/index counts, topology and every
  attached user. The interval may cross primitive boundaries. The input is
  an ordinary readonly number array, `Uint16Array` or `Uint32Array`; all items
  must be unsigned 32-bit vertex indices in range. Only selected index items
  cross the JavaScript boundary as an owned u32 snapshot. Unlike the read
  method, the explicit integer budget from 0 to 64 MiB covers the **complete
  represented static mesh**, including hidden UV0, not just the selected
  input. The native complete rebuild and temporary transport memory are
  additional. Skin and morph streams are rejected; existing computed normals
  are recomputed as in a whole update, while authored normals and the other
  streams, including tangents, remain stored. Independent clones and earlier
  owned snapshots are unaffected. An exact no-op keeps its allocation and
  primitive cache; a real edit retires that cache entry. Invalid input leaves
  the geometry unchanged. This is not a GPU sub-buffer update or a guarantee
  of reduced rendering time.
- `engine.geometries.updateUvsRange(id, firstVertex, uvs, maxBytes)` edits a
  nonempty contiguous interval of stored primary sampling UV pairs on a
  static mesh. The explicit integer budget (0 to 64 MiB) covers the complete
  represented mesh, not just the selected pairs, including hidden source UV0.
  Finite Float32 values are not clamped and signed zero is retained. The same
  geometry ID, topology, counts, bindings, normal update policy and all other
  stored bits (including UV1, complementary UV0, normals and tangents) stay.
  Independent clones and earlier owned snapshots are unaffected. Skin and
  morph streams are rejected. Only the selected input crosses the JS boundary;
  the owned snapshot and native mesh copy require additional temporary memory.
  Exact bitwise no-ops retain the shared allocation and primitive cache.
  Tangent regeneration, rendering and GPU sub-buffer upload are not implied.
- `engine.geometries.recomputeTangents(id, maxBytes)` regenerates or replaces the
  stored xyzw tangent stream of a nonempty static indexed triangle geometry
  in either Web entry, using the existing native calculation on its base
  normals and primary sampling UVs. The geometry ID, every attached user,
  other represented streams and existing normal update policy are retained;
  independent clones and earlier owned readbacks remain unchanged. The
  explicit integer byte budget (0 to 64 MiB) covers the full represented
  destination payload, including hidden source UV0 and newly generated
  tangents; calculation/rebuild memory is additional. The entire geometry
  must also fit 250,000 stored vertices and 750,000 index occurrences. Skin,
  morph streams, lines, points, empty triangles and stale IDs are rejected.
  An exact bitwise no-op retains the shared allocation and primitive cache;
  a changed primitive evicts its cache entry for future primitive requests.
  This does not render, weld, evaluate a posed mesh, or implement MikkTSpace
  grouping/splitting.
- `engine.geometries.closestSurfacePoint(id, point, maxDistance, maxTriangles, matrix?)`
  finds one nearest stored static indexed triangle point on either CPU-capable Web
  entry. Without a matrix, the query, returned position and distance use local units.
  Supply 16 finite column-major numbers with authored affine bottom row [0, 0, 0, 1]
  for explicit world units; nonuniform scale, reflection, shear and singular affine
  transforms are supported. The finite nonnegative cutoff is inclusive and ties
  prefer the lower original triangle ordinal. The required integer maxTriangles
  (1 to 250,000) bounds the entire stored triangle-occurrence scan, even on a miss.
  Results contain the original triangle ordinal and vertex triplet, Euclidean
  distance, closest position and corresponding barycentric weights, as owned data.
  Empty/nontriangle geometry, an unrepresentable referenced transform or no hit at
  the cutoff returns `null`; invalid input, an exceeded cap, stale/missing IDs,
  skin and morph streams are rejected. This is a one-off bounded static mesh
  query, not a posed, visible, per-node, ray or BVH-cached lookup. It does not render,
  create a new geometry, mutate existing resources or infer scene placement.
- In the asset-capable `@tria-rs/web/gpu` entry, `engine.models.loadObj(bytes, sidecars, options)`
  synchronously imports a static UTF-8 Wavefront OBJ with caller-owned MTL and image bytes.

  ```ts
  const model = engine.models.loadObj(objBytes, new Map([
    ["materials/chair.mtl", mtlBytes],
    ["./chair color.tga", diffuseBytes],
  ]), { name: "Chair" });
  ```

  Map keys are exact names as authored in the OBJ or MTL, not paths to resolve;
  the example assumes those exact names are present in the file. No URL,
  filesystem, asynchronous resolver or implicit fetch is used. Empty values
  are distinct from missing keys. Input is an ArrayBuffer or exact Uint8Array
  view; a genuine Map also works across realms. All supplied bytes are bounded
  (16 MiB source, 32 MiB sidecars, 256 keys, 64 KiB total key UTF-8 bytes, 4 KiB
  per key); native parser/image limits and a 64 MiB logical decoded RGBA8
  texture-view budget apply separately. Static triangle/line/point geometry,
  supported diffuse/emissive/normal maps, material names and warnings follow
  the existing native OBJ reader. Ordinary single-level legacy DXT3/BC2 DDS
  image sidecars decode to owned straight RGBA8, with independent four-bit
  alpha expanded to eight bits and RGB retained even at zero alpha. This
  does not add DXT2/4, DDS export, DX10, mip chains, compressed GPU upload
  or glTF DDS image extensions. Selected 16-bit opaque RGB555 TGA truecolor
  image sidecars (raw or RLE, no palette, zero attribute bits) expand each
  five-bit channel to full-range RGBA8, with unused bit 15 ignored and opaque
  alpha. The strict complete-payload and cap checks, four origins and optional
  zero-offset TGA 2.0 footer apply. This is not one-bit-alpha TGA support.
  Ordinary Windows 24-bit BGR and 32-bit BGRX `BI_RGB` bitmap sidecars with
  an exact 14+40 byte header decode to owned opaque RGBA8, preserving signed
  row order and ignoring padding or the unused BGRX high byte. Exact complete
  payload, dimension and pixel limits precede allocation. BMP bitfields,
  alpha, palettes, extended headers and a glTF BMP image extension are not added.
  Missing MTL libraries warn; unresolved
  referenced images fail during import. Returned models use the existing
  scene/edit/removal ownership and ordinary GLB export. Reuse your input bytes
  after the synchronous call returns. This is not a Web OBJ URL loader, texture
  height-map support, MTL writer or arbitrary format sniffing.
- `engine.models.load(url)` resolves relative buffers and images for JSON glTF and GLB next
  to the final document URL after any HTTP redirects, including a GLB with both embedded and
  external resources. The default model name still comes from the original request. Normal
  browser fetch/CORS rules apply. In contrast, `loadGltf` passes
  exact source URI strings to your supplied resolver.
  Embedded glTF buffer and image URI bodies in the asset-capable entry accept
  one strict percent-escape pass before standard Base64 decoding, including
  escaped padding and alphabet characters. Invalid escapes, recursive escaping,
  URL-safe alphabets and whitespace remain rejected; decoded limits and atomic
  model adoption are preserved. External URI spelling and header/media policy
  are unchanged. The model-free base entry gains no importer.
  Quantized morph targets follow Khronos semantic component restrictions:
  signed BYTE/SHORT position deltas (raw or normalized), signed normalized
  BYTE/SHORT normal/tangent deltas, or unnormalized FLOAT. Incompatible
  integer encodings fail before model attachment; legal unsigned base
  positions remain supported. This includes sparse targets and Draco base geometry.
  Both model methods accept separate trailing transport options, without changing placement:

  ```ts
  const stop = new AbortController();
  const model = await engine.models.load(url, { name: "asset" }, {
    signal: stop.signal, maxSourceBytes: 8 * 1024 * 1024,
    maxDependencyBytes: 16 * 1024 * 1024, concurrency: 2,
  });
  // For JSON/custom bytes: models.loadGltf(json, resolver, modelOptions, transportOptions).
  ```

  The defaults bound source bytes to 64 MiB, total returned/read unique external
  dependency bytes to 128 MiB, each resource to the dependency byte budget,
  unique resource count to 500,000, and simultaneous dependency reads to 4
  (configurable from 1–32). Set smaller application budgets with
  `maxSourceBytes`, `maxDependencyBytes`, `maxResourceBytes` and `maxResources`.
  Native manifest/required-extension validation precedes sidecar requests.
  The fetch path counts actual decoded stream bytes, not a Content-Length hint;
  JSON strings are counted as UTF-8, including before copying decoded URL JSON
  to WASM. These are transport/input budgets, not total process memory or
  native retained/decoded resource budgets. The native
  importer applies its own independent limits even to repeated logical
  references, the declared GLB BIN length, decoded buffers and textures. Direct synchronous
  `loadGlb` remains for standalone GLB (no external resolver) and checks the native 64 MiB
  source cap before copying bytes to WASM. URL GLB preflight and import each read the bounded
  source; this is not a zero-copy or single-parse promise.

  Optional synchronous `onProgress` receives the phase (source, dependencies,
  import), cumulative actual byte counts and completed/total unique resources
  before native adoption. Throwing or aborting before adoption rejects without
  a model change; a caller signal rejects with `AbortError`. This and opt-in
  texture transport follow the caller with native `AbortSignal.any` when
  available, so another listener on a shared caller signal cannot suppress
  cancellation. Without it the SDK uses the abort event and checks the
  caller's actual state before adoption; if another listener stops the event,
  cancellation may wait until outstanding work returns. Custom resolvers
  still receive exactly one literal URI argument and own their transport;
  `null` omits the bytes, leaving the native importer to decide whether a
  resource is required. Returned byte views and queued invocations are bounded.
  Admitted custom resolver bytes are copied before dependency progress is
  reported. Keep the returned byte range unchanged until that dependency is
  reported complete (or the load settles without progress); its scratch
  storage can then be reused. Late results after cancellation are ignored, but
  the resolver's own I/O may require a separate cooperative abort.
  Independent model loads are not automatically
  latest-wins; abort your own pending requests before replacing a scene if
  desired. A disposed owner is rejected before final adoption; use your own
  signal for prompt cancellation of outstanding reads on disposal. Standalone
  `textures.load(url, textureOptions)` retains its previous transport behavior.
  Opt in separately with `textures.load(url, textureOptions, { signal, maxSourceBytes })`:
  actual fetched bytes before image decoding are bounded to 64 MiB by default
  (configurable from 0 to 64 MiB), without trusting Content-Length. A caller
  signal rejects before upload with `AbortError`, including cancellation during
  decoded texture option reads or pixel readback. Bitmap decoding itself cannot
  be aborted; late bitmaps are closed once and never uploaded. These source-byte
  limits are not decoded image dimensions or total process-memory limits.
- `model.getAuthoredCameras(maxBytes?)` returns owned authored glTF camera definitions
  and their original source-node bindings, without changing the active view.
  It retains source ordinals, duplicate/empty versus absent names, signed
  orthographic extents, and optional perspective aspect/far values (null
  when absent); it does not invent defaults or activate a camera. Bindings
  resolve to the original still-live scene node ID or null for an excluded
  or retired node, even if that node is reparented. Copies, same-name
  replacements and other models do not acquire the original association.
  The query byte cap is an integer from 0 to 2 MiB (default 2 MiB); the
  compact snapshot retains at most 16,384 combined definitions/bindings and
  1 MiB of UTF-8 names per model. Above those separate retention limits a
  valid ordinary import still succeeds, but the metadata query reports an
  error, never a misleading truncated snapshot. OBJ/no-camera models return
  empty arrays. No implicit fetch, active-camera selection, pose query,
  scene mutation, or authored-camera Web GLB export is added.
- The asset-capable entry can choose an authored `KHR_materials_variants` colorway
  when loading JSON glTF or GLB. Inspect ordered names from bounded source bytes
  without fetching sidecars or changing the scene; select by zero-based ordinal,
  not spelling (duplicate and empty names are legal). For a standalone GLB:

  ```ts
  const response = await fetch("/models/chair.glb");
  if (!response.ok) throw new Error("Model download failed");
  const variantBytes = await response.arrayBuffer();
  const names = engine.models.inspectMaterialVariants(variantBytes);
  const chair = engine.models.loadGlb(variantBytes, names.length ? { materialVariant: 0 } : {});
  console.log(names, chair.root);
  ```

  The same `materialVariant` option works with `loadGltf` and `load`, and its
  ordinal and mapping metadata are validated before external resource reads.
  Omit it (or set it to undefined) for the original core materials. Unmapped
  primitives keep their core material. Inspection is metadata-only, not a
  complete image/buffer/accessor validation; importer limits and resource
  ownership are unchanged. This is a load-time choice, not runtime switching,
  and scene GLB export flattens the current ordinary materials, not the variant table.
- For reusable glTF files with multiple authored scenes, the asset-capable entry
  accepts an explicit zero-based `sceneOrdinal` in `loadGlb`, `loadGltf` and
  `load`. Selection uses the source scene array, not a name; empty scenes are
  valid, duplicate names are not ambiguous, and a file with no authored scenes
  has no explicit ordinal. Omit it or pass undefined to preserve the legacy
  default/first/implicit behavior. An explicit ordinal uses core materials and
  cannot be combined with `materialVariant`. The selector is captured once
  before asynchronous source/sidecar I/O and checked natively before any
  sidecar read or model registration; a URL source may first need to be
  fetched to know its authored scene count. The complete document's dependency
  list and budgets remain in force, with only the selected node hierarchy
  instantiated. This is a load-time choice; no runtime scene switching,
  excluded-resource download pruning or skin/animation equivalence is promised.
- An option with a wrong name is an error that names the right one, also for names of three.js:
  ``unknown material option `metalness`, did you mean `metallic`?``
- Material creation and updates read the declared top-level option properties once,
  including class accessors. An omitted or `undefined` value keeps the default on
  creation and the existing setting on update; `null` clears nullable settings such
  as a texture slot. A disposed engine rejects the write before entering WASM.
- Inspect a scene node with `engine.scene.get(id)`. The copied `NodeValues`
  snapshot contains its name, parent/children, local transform, column-major
  world matrix, visibility switches, shadow settings and geometry/material IDs.
  `visibleInHierarchy` checks only the visibility switches of this node and
  its ancestors; it does not claim the node is visible to a camera or through
  a material. For example:

  ```ts
  const inspectedGroup = engine.scene.addGroup("Inspector target");
  const snapshot = engine.scene.get(inspectedGroup);
  console.log(snapshot.name, snapshot.transform.position, snapshot.visibleInHierarchy);
  ```

  The snapshot does not draw or change the scene. Its matrix is a copied
  `Float32Array`; editing that array cannot move the node. Querying a node
  whose world transform cannot be represented may throw, like `worldMatrix()`.
- Use `engine.scene.visibilitySnapshot(maxVisited, under?)` to inspect a
  whole hierarchy or a selected subtree without resolving any matrices. Both
  entries return owned `NodeVisibility` records in authored root/child
  preorder, including hidden descendants, off-camera nodes and nodes with
  masked draws. The local switch is `visible`; `visibleInHierarchy` also
  includes every authored ancestor (including those outside a selected
  subtree). Each record carries the actual parent ID or `null` for a root.
  Give an explicit integer bound from 1 to 16384; it counts every selected
  node and outside ancestor, not just visible rows. An invalid/stale ID or
  exhausted bound throws without returning partial data. The snapshot does
  not render, evaluate pose or change the scene, and it is not a test of
  camera, layer, material, alpha or occlusion visibility.

  ```ts
  const visibilityTarget = engine.scene.addGroup("Visibility target");
  const visibilityRows = engine.scene.visibilitySnapshot(256, visibilityTarget);
  console.log(visibilityRows[0]?.parent, visibilityRows[0]?.visibleInHierarchy);
  ```
- Use `engine.scene.hierarchySnapshot(maxVisited, maxBytes, under?)` for an
  owned authored hierarchy suitable for an inspector, tree panel or a migrated
  scene traversal. Both entries return `readonly NodeHierarchyRow[]` in
  authored root/child preorder, including hidden descendants. Each row has
  its registered ID, actual parent (possibly outside the requested subtree),
  ordered children, exact name, copied local TRS and forward world matrix,
  and both authored visibility flags. It resolves finite authored worlds
  including singular and sheared forward matrices, not posed, camera, layer
  or render visibility. The integer visit bound (1..16384) counts returned
  nodes and all outside ancestors; the integer byte bound (16..16777216)
  includes the header, rows and UTF-8 names. Invalid/stale IDs, exhausted
  limits or invalid worlds throw without partial rows. No rendering or scene
  edit occurs. The owned copies survive later edits, removals and disposal.

  ```ts
  const hierarchyRoot = engine.scene.addGroup("Hierarchy root");
  const hierarchy = engine.scene.hierarchySnapshot(256, 64 * 1024, hierarchyRoot);
  console.log(hierarchy[0]?.name, hierarchy[0]?.children, hierarchy[0]?.worldMatrix);
  ```
- Nodes and resources have separate lifetimes. Removing an ordinary node removes its descendants,
  attached lights and physics bodies, but not the independent geometries, materials or images
  they used. Explicitly remove unused resources, or dispose the engine. Removing a resource
  while another node or material references it is an error. Releasing WASM allocations does
  not necessarily shrink the linear memory reported by the browser.
- Normal, metallic-roughness and occlusion maps hold numbers, so create them with
  `colorSpace: "linear"`. Texture creation and loading accept `filter: "nearest"` for
  exact pixel-art sampling (mip 0 on CPU and GPU); the default `"linear"` is
  unchanged. Updating pixels keeps the filter, wrapping and encoding. This is
  a texture API option, not independent minification/magnification controls.
  Scene-file and wrapping-only asset loading still use the default filter.
  Asset-enabled glTF model imports preserve the explicit NEAREST/NEAREST pair;
  other unsupported filter pairs retain the existing linear fallback and warning.
- Up to 4 spot and 2 point lights can have `castShadow`. A light with `node` follows that node.
- Inspect a regular light with `engine.lights.get(id)`, which returns a
  copied, discriminated `LightValues` snapshot of the current world-resolved
  numeric settings without drawing. For example:

  ```ts
  const id = engine.lights.addPoint({
    position: [0, 2, 3], color: [1, 1, 1], intensity: 4, range: 8,
  });
  const light = engine.lights.get(id);
  if (light.kind === "point") console.log(light.position, light.range);
  ```

  For attached lights the getter follows the selected node's current pose,
  even before the next draw. A collapsed basis retains the last native pose;
  an invalid composed transform may throw. Inspecting one light does not
  resolve other lights. The snapshot does not include attachment IDs, shadow
  ownership or special sun/hemisphere/ambient settings.
- Inspect the same light's authored attachment and shadow settings with
  `engine.lights.getBinding(id)` on either SDK entry. This returns an owned
  `LightBinding` snapshot, independently of `get(id)` and without evaluating
  the node's world transform:

  ```ts
  const lamp = engine.scene.addGroup("lamp", { position: [0, 2, 0] });
  const lightId = engine.lights.addPoint({
    position: [0, 0, 0], color: [1, 1, 1], intensity: 4, range: 8,
    node: lamp, castShadow: { near: 0.2, bias: 0.001 },
  });
  const binding = engine.lights.getBinding(lightId);
  console.log(binding.node, binding.shadow?.near, binding.shadow?.bias);
  ```

  Node ID 0 is valid; `node: null` means free, and `shadow: null` means that
  regular light has no authored shadow. The numeric `near` and `bias` are
  the stored finite f32 settings widened to JavaScript numbers (including a
  signed-zero bias), not the effective values after renderer clamping or
  offsetting. Directional and rectangle lights have no own shadow; the
  special sun is excluded. Attachment IDs follow live node ownership
  through detach/reparent/removal; imported glTF regular lights follow
  their source nodes. JSON re-adoption creates new unattached light IDs.
  Snapshots don't change after later edits, and neither getter draws.
  Invalid or retired IDs and disposed owners throw. The previous `get(id)`
  shape and pose-resolution behavior remain unchanged.
- While studio or HDR image-based lighting is on, ambient and hemisphere light have no effect.
- `engine.animate()` advances model clips and camera controls. With a loop of your own, call
  `engine.update(dt)` for that. It returns false when nothing moves, so you can stop drawing.

### Convert a point across node spaces

Convert an authored point between a node's local coordinates and the current
world coordinates with `scene.localToWorld(id, point)` or `scene.worldToLocal(id, point)`.
Both entries compose the live parent hierarchy, including nonuniform scale,
reflection and shear. The input is a three-number point representable as
finite Float32 values; the returned tuple is owned, not an in-place edit.
A singular forward transform may collapse axes. The inverse rejects
numerically singular or unrepresentable transforms, and either direction
rejects nonfinite results. These queries neither render nor alter scene state.

```ts
const pointFrame = engine.scene.addGroup("Point frame", { position: [2, 0, 0], scale: [2, 1, 1] });
const worldPoint = engine.scene.localToWorld(pointFrame, [1, 0, 0]); // [4, 0, 0]
const localPoint = engine.scene.worldToLocal(pointFrame, worldPoint); // [1, 0, 0]
```

These are authored positions, not transformed directions or normals,
projected screen coordinates, or the deformed vertices of a skinned mesh.

### Edit a node in world space

To author a world-space transform without changing the node's parent, use
`scene.setWorldMatrix(id, desiredWorld, maxVisited)` in either CPU-capable entry.
This is not the local matrix batch API or a reparent operation. The required
limit (1..16384) counts the current ancestors and entire selected subtree,
including hidden descendants; unrelated siblings and roots are not scanned.
The input is an owned snapshot of exactly sixteen finite float32-representable
column-major affine values. The native transaction checks an invertible parent,
representable nonsingular local TRS, and old and staged descendant authored
worlds before editing. Represented reconstruction uses a 2e-5 magnitude-relative
tolerance with floor 1 per basis column and translation component.
A bit-identical current world is a checked no-op; local descendant TRS,
hierarchy, resources and telemetry are not changed. This does not evaluate or
guarantee subsequent animation, physics, skin poses or rendering.

```ts
import type { Scene, NodeId } from "@tria-rs/web";
function matchWorldPose(scene: Scene, node: NodeId, target: NodeId) {
  scene.setWorldMatrix(node, scene.worldMatrix(target), 4096);
}
```

### Convert an authored normal across node spaces

Both entries expose `scene.localNormalToWorld(id, normal)` and
`scene.worldNormalToLocal(id, normal)`. These convert a finite nonzero
three-component Float32 normal to an owned unit tuple, not an in-place
edit. They use the inverse-transpose and transpose of the current authored
world linear basis, respectively, preserving nonuniform scale, reflection
and hierarchy shear. Translation is ignored. Both directions reject invalid
nodes, numerically singular or unrepresentable linear inverses and invalid
normal components; finite maximum and subnormal Float32 magnitudes are
supported. The calls do not sample poses, edit geometry or render.

```ts
const normalFrame = engine.scene.addGroup("Normal frame", { scale: [2, 1, 1] });
const worldNormal = engine.scene.localNormalToWorld(normalFrame, [1, 1, 0]);
// approximately [0.447214, 0.894427, 0]
const localNormal = engine.scene.worldNormalToLocal(normalFrame, worldNormal);
// approximately [0.707107, 0.707107, 0]
```

Use the point conversion APIs separately for positions. This normal query is
not a direction vector transform, a screen-space query, or a readback of
skinned or morphed vertex normals.

### Convert a linear direction across node spaces

Both CPU-capable entries expose `scene.localDirectionToWorld(id, direction)`
and `scene.worldDirectionToLocal(id, direction)`. They normalize the product
of the current authored world linear basis (or its inverse) and a finite,
nonzero three-component Float32 direction. This is the direction-vector
operation corresponding to Three.js `Vector3.transformDirection`, not a
position conversion or an inverse-transpose surface normal.

Translation, including a large finite origin, does not affect either result.
Nonuniform scale, shear and reflection are retained. A singular forward
basis may still carry a direction that does not collapse to zero; a
collapsed direction or numerically singular or unrepresentable inverse is
rejected. Finite maximum and subnormal Float32 inputs are supported: the
intermediate products and norm are widened before narrowing to the unit
tuple. The caller's input is not edited and the result is owned. Invalid
nodes, invalid components and disposed owners throw. The queries neither
render nor change authored state or evaluate a skin or morph pose.

```ts
const directionFrame = engine.scene.addGroup("Direction frame", { position: [2, 0, 0], scale: [2, 1, 1] });
const worldDirection = engine.scene.localDirectionToWorld(directionFrame, [1, 1, 0]);
// approximately [0.894427, 0.447214, 0], regardless of translation
const localDirection = engine.scene.worldDirectionToLocal(directionFrame, worldDirection);
// approximately [0.707107, 0.707107, 0]
```

### HDR environment lighting

Both SDK entries can use a Radiance RGBE (`.hdr`) file or packed linear RGB
float pixels to light PBR surfaces:

```ts
async function lightFromHdr(file: File) {
  if (file.size > 32 * 1024 * 1024) throw new RangeError("HDR file is too large");
  engine.lights.setHdrEnvironment(await file.arrayBuffer(), { intensity: 0.8 });
}
```

Radiance file decoding supports ordinary flat RGBE, the legacy whole-pixel
repeat encoding, and adaptive RLE scanlines using the existing Y-major
orientation signs. Legacy repeats are bounded to their own scanline; a
repeat cannot reference a prior row or exceed the declared width.

Alternatively pass `{width, height, data: Float32Array}` with three linear RGB
samples per pixel in row-major equirectangular order (top toward +Y, longitude
from +X toward +Z). Dimensions must be positive and at most 4096, with at most
4 Mi pixels; encoded bytes are limited to 32 MiB. Radiance values must be finite
and within 0 to 65504 (the binary16 representable range); nonnegative finite
intensity defaults to 1. The setter prepares native diffuse and specular
lighting synchronously, copies the data, and retains the previous IBL if
validation or preparation fails. The caller manages file transfer.
`clearIbl()` removes active IBL; `enableStudioIbl()` replaces it with studio
lighting. Recent maps can remain in the renderer's bounded cache; clearing
IBL does not promise immediate WebAssembly memory shrinkage. On a GPU without
filterable half-float textures, the existing specular environment uses an
8-bit fallback that clips radiance above 1. This is lighting, not an HDR
background, rotation control, texture ID, or lossless scene-file export.

### Duplicate an authored prop

Both SDK entries can copy a multi-part unskinned hierarchy while reusing its
geometry and materials. Every copied node receives a fresh ID, so it can be
moved or removed independently.

```ts
const prop = engine.scene.addGroup("Prop");
const panel = engine.scene.addMesh("Panel", engine.geometries.primitive("box"), material, { parent: prop });
const shelf = engine.scene.addGroup("Shelf", { position: [2, 0, 0] });
const copy = engine.scene.duplicateSubtree(prop, shelf);
engine.scene.setPosition(copy.root, 0, 1, 0);
console.log(copy.mapping.get(panel)); // the copied Panel ID
```

The mapping contains originals and copies in depth-first order; pass null or
omit the destination to append a new root. Local TRS, names, own visibility,
ordered mesh parts, shadows and current morph weights are copied. Shared
geometry, materials and shaders stay shared, and changes to them affect all
users. Copies are not enrolled in a loaded model's clips, and lights, physics,
selection or other external node-owned metadata are not cloned. Skin bindings,
even hidden ones, are unsupported and rejected without changing the scene.
Removing an original model preserves resources still used by a copy; explicitly
release those resources after their last use. This is an authored subtree
operation, not a skeleton/model/animation clone or a preserve-world move.

### Edit one shared mesh independently

Clone a static geometry before editing it when other nodes still share the
source. The copied geometry can be attached and updated without changing the
original built-in mesh.

```ts
const original = engine.geometries.primitive("box");
const editable = engine.geometries.clone(original);
const material = engine.materials.create({ unlit: true });
engine.scene.addMesh("Unique panel", editable, material);
const { positions } = engine.geometries.readMesh(editable);
for (let i = 1; i < positions.length; i += 3) positions[i] *= 2;
engine.geometries.update(editable, { positions }); // original remains a unit box
```

### Edit only a contiguous position range

Both SDK entries allow changing a small run of vertices without reading or
sending the whole position array from JavaScript. The offset is a zero-based
stored vertex index, not a float or byte offset.

```ts
const triangle = engine.geometries.create({ positions: [0, 0, 0, 1, 0, 0, 0, 1, 0] });
engine.geometries.updatePositionsRange(triangle, 1, [1.5, 0, 0]);
```

Supply a nonempty array or Float32Array of xyz triples with finite Float32
positions. The entire range must fit the live static mesh. All nodes using
that ID see the edit, but independently cloned geometry IDs stay unchanged.
The topology, indices, UV streams (including imported complementary UVs),
colors, tangents and authored normals stay; automatically computed normals
are recomputed as in the existing whole-stream update. Skin and morph
streams are not admitted. An exact bitwise no-op keeps the allocation and
primitive cache; a real edit of a cached primitive retires that cache entry,
without changing the edited geometry ID or its bindings.

The optional `maxBytes` is an integer budget for the complete represented
static mesh payload, default and maximum 64 MiB. The supplied positions
must also fit this budget. Input copying and the native whole-mesh rebuild
need additional temporary memory. Invalid input is rejected before the
resource changes. No rendering, GPU sub-buffer upload or performance
guarantee is implied.

### Edit only a contiguous index range

Both SDK entries can edit selected stored connectivity without supplying the
entire index list from JavaScript. Use a zero-based scalar index offset,
not a vertex or whole primitive number. For example, two index items may
cross the boundary between adjacent triangles:

```ts
const panel = engine.geometries.create({
  positions: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0],
  indices: [3, 0, 1, 1, 2, 3, 3, 0, 2],
});
engine.geometries.updateIndexRange(panel, 2, new Uint16Array([2, 0]), 164);
// The stored index list is now [3, 0, 2, 0, 2, 3, 3, 0, 2].
```

The explicit budget in this example is 164 bytes: four 32-byte represented
vertices and nine u32 index items. Optional UV, color and tangent streams
increase the budget; imported complementary UV0 is counted too. The patch
itself uses an eight-byte u32 snapshot. Counts, topology and bindings remain
unchanged. The supported static mesh is rebuilt on an actual change, following
the existing normal policy. This operation neither resizes the mesh nor
regenerates authored normal or tangent streams.

### Edit only a contiguous vertex-color range

Both SDK entries can update an existing authored RGBA color stream without
sending the whole stream from JavaScript. The offset is a zero-based stored
vertex index. Supply the explicit whole-payload budget in bytes.

```ts
const painted = engine.geometries.create({
  positions: [0, 0, 0, 1, 0, 0, 0, 1, 0],
  colors: [1, 0, 0, 1, 0, 1, 0, 1, 0, 0, 1, 1],
});
engine.geometries.updateColorsRange(painted, 1, [0, 1, 1, 0.5], 1024);
```

An ordinary number array or Float32Array contains nonempty RGBA quads.
Finite Float32 values are not clamped; colors and alpha are stored as supplied
after Float32 conversion. The existing stream and range must fit the live
static triangles, lines or points. Missing color streams and skin or morph
streams are rejected. All existing bindings keep the same geometry ID and
other stored streams (including hidden complementary UV0), while independent
clones and older owned snapshots remain unchanged. The stored alpha
classification is refreshed; geometric picking retains its existing policy.
An exact bitwise no-op preserves the allocation and primitive cache.

The required `maxBytes` is a whole represented static mesh budget, at most
64 MiB. The input also fits that budget. Snapshot copying and the native
whole-mesh replacement need additional temporary memory; no rendering or
GPU sub-buffer upload is performed.

### Edit only a contiguous primary UV range

The offset counts stored vertices, each carrying two sampling coordinates.
Both SDK entries accept a Float32Array or readonly numeric array and require
the explicit whole-mesh budget.

```ts
const uvTriangle = engine.geometries.create({
  positions: [0, 0, 0, 1, 0, 0, 0, 1, 0],
  uvs: [0, 0, 1, 0, 0, 1],
});
engine.geometries.updateUvsRange(uvTriangle, 1, new Float32Array([0.75, 0.25]), 108);
```

The 108-byte cap includes three interleaved 32-byte vertices and three u32
indices. The selected UV input is eight bytes; optional streams increase the
whole-mesh cap. This updates the primary sampling UVs only, not the distinct
authored UV1 or complementary imported UV0. Stored normals, tangents and
other attributes are preserved bit for bit, including on a previously baked
smooth-normal mesh. This operation does not recompute tangents for a changed
UV layout; call the explicit tangent regeneration method if appropriate.

### Combine compatible local geometry pieces

This creates one independent static geometry from two authored triangles in the
same local coordinate system. The inputs already have matching topology and
attribute schemas. Choose a material and attach the new geometry explicitly.

```ts
const left = engine.geometries.create({
  positions: [-1, 0, 0, 0, 0, 0, -1, 1, 0],
});
const right = engine.geometries.create({
  positions: [0, 0, 0, 1, 0, 0, 1, 1, 0],
});
const combined = engine.geometries.mergeCompatible([left, right], 6, 6);
const material = engine.materials.create({ unlit: true });
engine.scene.addMesh("Combined pieces", combined, material);
engine.geometries.remove(left);
engine.geometries.remove(right);
```

Both SDK entries use the checked native merge without dropping stored attributes.
Repeated IDs are permitted; the output stores another copy of the piece in that
position in the list. A geometry used by another node remains in use until that
node is removed or rebound. There is no automatic transform or node-tree merge.
See [checked compatible mesh merge](../../docs/COMPATIBLE_MESH_MERGE.md) for the
native scope and the stricter static Web resource bridge.

### Bake a local affine transform before merging

For example, bake a reflected and stretched copy of a static triangle into a
new local geometry, then bind it explicitly. The existing geometry is unchanged.

```ts
const source = engine.geometries.create({
  positions: [0, 0, 0, 1, 0, 0, 0, 1, 0],
});
const baked = engine.geometries.transformed(source, [
  -2, 0, 0, 0,
  0, 1, 0, 0,
  0, 0, 1, 0,
  1, 0, 0, 1,
]);
const material = engine.materials.create({ unlit: true });
engine.scene.addMesh("Baked triangle", baked, material);
engine.geometries.remove(source);
```

Use the local geometry resource's coordinates, not a node's world transform.
The transform retains optional stored vertex streams and the source's normal
update policy; it neither welds vertices nor bakes skinning or morph animation.

### Rebuild stored base normals

When editing indexed triangles with authored normals, explicitly rebuild them
from the stored positions and index order. Both SDK entries use the native
area-weighted calculation; they keep the same geometry ID and every attached
node observes the change.

```ts
const geometry = engine.geometries.create({
  positions: [0, 0, 0, 1, 0, 0, 0, 1, 0],
  indices: [0, 1, 2],
  normals: [1, 0, 0, 1, 0, 0, 1, 0, 0],
});
engine.geometries.recomputeSmoothNormals(geometry); // each used normal is now +Z
```

UVs, colors, skin attributes and position-only or empty morph targets are
retained. No vertices are welded, and this is not a posed or tangent-space
normal calculation. Lines, points, tangent streams and nonempty normal or
tangent morph deltas are rejected without changing the geometry. Vertices
without a usable accumulated normal retain their authored normal. Subsequent
position edits keep the original authored-versus-automatically-generated
normal policy. A successful rebuild of a cached primitive keeps existing
users on their ID; future primitive requests use the original shape again.
Clone static geometry first if the existing shared users must not change.

### Rebuild stored tangents

After editing a static triangle's sampled UVs, normals or positions, rebuild its
base tangent stream explicitly. Supply a whole destination payload budget; the
operation keeps the same ID and all its existing users.

```ts
const geometry = engine.geometries.create({
  positions: [0, 0, 0, 1, 0, 0, 0, 1, 0],
  indices: [0, 1, 2],
  normals: [0, 0, 1, 0, 0, 1, 0, 0, 1],
  uvs: [0, 0, 1, 0, 0, 1],
});
engine.geometries.recomputeTangents(geometry, 1024);
const tangents = engine.geometries.readAttributes(geometry).tangents;
// Three +X tangent directions with +1 handedness, in an owned array.
```

The operation follows the existing native stored UV-chart calculation,
including its small represented chart and degenerate/unused-vertex fallback.
It is not a replacement for custom tangent generation, vertex splitting, or a
posed/animated geometry query. Rebuilding does not change the normal update
policy, secondary UVs, complementary authored UV0, colors, positions or index
order. For independent editing of one set of users, clone static geometry first.

### Edit one shared material independently

If two nodes share a material, updating its values changes both. Clone the
material before editing only one of them. The clone starts with the same
current values and a new material ID; choose which node or mesh part uses it.

```ts
const textureId = engine.textures.create({
  width: 1, height: 1, data: new Uint8Array([255, 220, 150, 255]),
});
const sharedPaint = engine.materials.create({ texture: textureId, roughness: 0.8 });
const shapeId = engine.geometries.primitive("box");
engine.scene.addMesh("left", shapeId, sharedPaint);
const rightNode = engine.scene.addMesh("right", shapeId, sharedPaint, { position: [2, 0, 0] });
const editablePaint = engine.materials.clone(sharedPaint);
engine.scene.setMaterial(rightNode, editablePaint);
engine.materials.update(editablePaint, { roughness: 0.25 }); // left remains rough
```

Texture IDs (including imported sampling views) and custom shader handles
remain shared. Editing a shared texture's pixels or sampler therefore affects
both materials; cloning a material does not copy its images or shader. No
node or model is automatically rebound or cloned. An independently cloned
material is not owned by the imported model, and protects its referenced
textures even if it has not yet been attached to a node. Release each unused
material and, when its last material user is gone, its textures explicitly.

### Resource ownership

Two nodes can share one geometry and material. Free the resources only after
their last users are gone (a texture is used by its material even if no node
currently draws that material):

```ts
const shape = engine.geometries.create({ positions: [0, 0, 0, 1, 0, 0, 0, 1, 0] });
const map = engine.textures.create({ width: 1, height: 1, data: new Uint8Array([255, 0, 0, 255]) });
const paint = engine.materials.create({ unlit: true, texture: map });
const left = engine.scene.addMesh("left", shape, paint);
const right = engine.scene.addMesh("right", shape, paint, { position: [2, 0, 0] });

engine.scene.remove(left); // right still uses the same geometry and material
engine.scene.remove(right);
engine.geometries.remove(shape);
engine.materials.remove(paint);
engine.textures.remove(map);
```

`model.remove()` also tries to free the resources the file imported. If
another node still uses one, it stays live; after its last remaining user is
removed, explicitly remove that shared resource if you no longer need it.
A disposed engine releases its own scene, controls and animation loops;
the GPU renderer is a separate owner, so free it separately.
A retained `Model` still exposes its cached `root`, `clips` and `warnings`
after engine disposal, but its scene and playback operations throw before
accessing WASM. This also protects a model operation if an options getter
disposes its owner during that operation.

### Atomic world-preserving scene grouping

Move an existing selection into an existing group with one transaction, instead
of looping over the single-node `setParent(id, parent, true)`:

```ts
const selectedA = engine.scene.addGroup("part A", { position: [-1, 0, 0] });
const selectedB = engine.scene.addGroup("part B", { position: [1, 0, 0] });
const group = engine.scene.addGroup("selection group", { position: [0, 1, 0] });
engine.scene.reparentManyPreservingWorld([selectedA, selectedB], group);
// Move both to roots again without changing their represented world poses.
engine.scene.reparentManyPreservingWorld([selectedA, selectedB], null);
```

The same method accepts genuine `Uint32Array` IDs. Duplicate, overlapping,
stale or cyclic selections, singular destinations and unrepresentable world
poses reject the entire edit. Changed roots append in caller order; existing
same-parent selections keep their local transforms and sibling positions.
Empty selections do nothing (including with a retired numeric destination).
The method preserves node identities, resources, descendant local transforms
and local visibility switches; effective visibility can change under new
ancestors. Use IDs returned by the same engine. It preserves the current
represented world matrices within the [native tolerance](../../docs/SCENE_AND_ANIMATION.md#group-an-existing-selection-transactionally),
not exact real-arithmetic positions at arbitrary scales, and does not
retarget existing animation keys, skin or physics state. The existing
single-node `setParent` retains its semantics.

### Filter current draw attachments by layer

Both Web SDK entries expose the native stage draw-layer mask independently
of authored node visibility. For example, keep two sets of meshes in one
scene while selecting which set participates in drawing and geometric picks:

```ts
const furnitureNode = engine.scene.addPrimitive("Furniture", "box", material);
const layoutGuideNode = engine.scene.addPrimitive("Layout guide", "box", copper, { position: [2, 0, 0] });
engine.scene
  .setDrawLayerMask(furnitureNode, 0x00000001)
  .setDrawLayerMask(layoutGuideNode, 0x80000000);
engine.scene.setActiveDrawLayerMask(0x00000001); // furniture only
const masks = engine.scene.getDrawLayerMasks(layoutGuideNode); // [0x80000000]
engine.scene.setActiveDrawLayerMask(0xffffffff); // show all layers
```

Every existing draw attachment and the active stage mask default to
`0xffffffff`. A binding participates when its mask intersects the active
mask and its authored node/ancestors are visible. A zero mask excludes the
draw attachments at that scope. Masks are unsigned integers from 0 through
4294967295; use `0x80000000` for the high bit, not the signed result of
`1 << 31`. Invalid inputs, removed IDs and writes to groups without draw
attachments throw; groups return an empty mask array. `setDrawLayerMask`
affects all current parts of only that mesh node, never descendants or future
attachments. Use `setDrawLayerMaskAt(nodeId, partIndex, mask)` to address just
one zero-based attachment using the same order as the owned
`getDrawLayerMasks`, `getMaterials` and `getGeometries` snapshots. For an
imported multipart node, for example:

```ts
const panelNode = engine.scene.find("Panel");
if (panelNode !== undefined && engine.scene.getDrawLayerMasks(panelNode).length >= 2) {
  engine.scene.setDrawLayerMaskAt(panelNode, 0, 0x00000001);
  engine.scene.setDrawLayerMaskAt(panelNode, 1, 0x80000000);
}
```

This changes only the selected mask, not the authored node, geometry, material,
other attachments, skin palettes or morph weights. No draw occurs during the
edit. An equal mask is a no-op; invalid indices, stale nodes or stale attachment
resources on that node fail atomically. Material reassignment preserves the
masks; setMesh replaces the draw with an all-layer attachment by its existing
contract.

For a single aligned authored attachment read, use
`engine.scene.partBindings(nodeId, maxParts, maxResources)` on either Web SDK
entry. Every owned `NodePartBinding` record contains its original
`partIndex`, `geometryId`, `materialId` and unsigned `layerMask`, including
zero-mask, hidden and inactive attachments. Supply an explicit integer
part budget of 1 through 4096 and a resource budget of 1 through 65536;
the latter counts all live registered geometries plus materials for a
nonempty node. An empty group returns an empty array without scanning
resources. Missing, ambiguous or stale selected resources or exceeded
budgets throw without a partial snapshot. This is a read-only authored
binding query, not a draw, posed geometry inspection or visibility test.

To find every authored attachment using a particular resource, use
`engine.scene.resourceUses("geometry", geometryId, maxNodes, maxParts)`
or `engine.scene.resourceUses("material", materialId, maxNodes, maxParts)`
on either Web SDK entry. The owned `NodeResourceUse` records contain the
`nodeId`, original zero-based `partIndex` and unsigned `layerMask`, sorted
by numeric node ID then part index. Repeated parts, hidden descendants,
inactive and zero masks, and authored skinned or morphed attachments all
count. Clones with distinct resource handles are not matches even when they
share stored data. An imported resource can have surviving registered users
after its model is removed.

Both explicit integer budgets are 0 through 65536, counting every live
registered node and every authored part, not just matches; even unrelated
nodes and parts count. A live unbound resource returns an empty array if both
budgets permit the scene. Invalid or retired IDs, inconsistent node
registrations, stale selected or matching counterpart handles, or exceeded
budgets throw without a partial snapshot. Earlier records remain independent
after edits and disposal. This is a bounded authored attachment query, not an
Arc-identity, rendered visibility, posed geometry, collision, or device query;
it neither renders nor mutates the scene and does not change in-use removal
rules. The caps are logical work/output bounds, not process-memory guarantees.

The active draw mask is one stage-wide filter, not per-camera layers, authored scene-query
metadata or a separate raycaster layer setting. It leaves authored visibility
and world bounds intact and does not toggle lights, particles or splats.
GLB snapshots include only mesh attachments admitted by the active mask;
their authored nodes may remain. Scene JSON does not store masks, so a
reopened scene restores all bits active on the stage and its draws. Native
SceneDocument warnings identify this omission; the Web JSON method returns
only the document.

### Restore a local transform snapshot

Use the complete local position, quaternion and scale of a node for an
inspector, gizmo or undo step. Pass the copied `getTransform(id)` result
(or `get(id).transform`) directly to `setTransform`. One native call
validates and replaces all three components; a rejected edit does not
partially move the node. The existing positional overload and its defaults
remain available.

```ts
const selection = engine.scene.addGroup("Selection");
const savedPose = engine.scene.getTransform(selection);
engine.scene.setTransform(selection, [1, 0, 0], [0, 0, 0, 1], [1, 2, 1]);
engine.scene.setTransform(selection, savedPose);
```

The snapshot holds authored **local** coordinates relative to the node's
current parent, including zero or negative scale. It does not reparent the
node, clone resources, save its world matrix, freeze animation or rewrite
physics state. An update or animation may subsequently move the node.

### Atomic local transform batches

For an animation or a scene editor, update many local transforms without a
separate call for every node. Use `updateTransformsBatch` if the authored
values are position, quaternion and scale: ten floats per node, in the order
`[px, py, pz, qx, qy, qz, qw, sx, sy, sz]`. Zero scale and signed scale
components are supported, just like `setTransform`, so a scale-to-zero
animation does not need a special path.

```ts
const first = engine.scene.addGroup("first");
const second = engine.scene.addGroup("second");
engine.scene.updateTransformsBatch(
  new Uint32Array([first, second]),
  new Float32Array([
    1, 0, 0,  0, 0, 0, 1,  1, 1, 1,
    2, 0, 0,  0, 0, 0, 1,  1, 0, -1,
  ])
);
const savedBatch = engine.scene.readTransformsBatch([second, first], 88);
engine.scene.setPosition(first, 7, 0, 0);
engine.scene.updateTransformsBatch(savedBatch.ids, savedBatch.transforms);
```

`readTransformsBatch(ids, maxBytes)` captures a selected set of current
authored local transforms in one call, preserving ID order and repeated IDs.
The returned `ids` (Uint32Array) and `transforms` (Float32Array) are independent
owned copies suitable for an undo or a packed update. It retains represented
float32 bits, including nonunit quaternions and signed-zero or negative scale.
The explicit budget is 44 bytes per record, from 0 to 16 MiB; the fixed header
and temporary transport memory are additional. Empty selections can use zero
budget. Unknown or stale IDs and invalid input reject the whole request.
Pass a dense array or a genuine, fixed-length, ordinary Uint32Array; shared,
resizable and detached backing storage is not accepted. The query does not
walk the hierarchy, compute world matrices, sample animation, or render. It
does not freeze or restore a node's parent, animation or physics.

`updateInstancesBatch` is unchanged for clients that start with matrices: it
takes sixteen column-major floats per node and rejects matrices that cannot
be decomposed to translation, rotation and scale (including singular axes,
shear and projective matrices). Both methods validate the entire batch
before applying any records, return the number of records, and use the last
record for a duplicated live ID. A stale ID or invalid record leaves
everything unchanged.

Use fixed-length, ordinary `Uint32Array` IDs and `Float32Array` values for
large batches; two such arrays avoid extra JavaScript copies. Shared, resizable
and detached backing storage is not accepted, including empty views. Dense
plain number arrays are also accepted. With mixed inputs, the typed partner
is copied before reading even the plain array length, so a plain getter cannot
change the typed records being submitted. IDs and values are checked as
primitive numbers, without coercion or inherited array holes. A pre-constructed
`Uint32Array` has already converted its values: fill it with IDs actually
returned by this engine. Invalid batches do not apply records, but any side
effects of caller-defined getters are the caller’s responsibility. A disposed
engine rejects before a native update or any later caller-property reads.
Individual transform setters also require numeric coordinates of the documented
shapes.

### Rigid bodies and joints

A body ID is not a scene node ID. Add bodies first, then pass **their returned IDs** to a joint.
Anchors and hinge axes are in world space. For example, this rod keeps the two points one unit
apart as the bob swings. Step physics on your fixed simulation clock, not once per animation frame.

```ts
const hookNode = engine.scene.addGroup("hook", { position: [0, 2, 0] });
const bobNode = engine.scene.addGroup("bob", { position: [1, 2, 0] });
const hook = engine.physics.addSphere(hookNode, 0.1, 0);
const bob = engine.physics.addSphere(bobNode, 0.15, 1);
const rod = engine.physics.joinDistance(hook, bob, [0, 2, 0], [1, 2, 0]);
engine.physics.step(1 / 60);
engine.physics.removeJoint(rod);
```

For terrain, `addStaticMesh(geometryId, position?, rotation?)` copies a snapshot at the given
world-space position and quaternion (xyzw). Counter-clockwise triangles are solid only from the
front. Against fixed mesh fronts, awake, free dynamic bodies translating at least their radius
(sphere/capsule) or smallest half-extent (box) have a limited swept test: spheres and exact
zero-half-height capsules sweep their full radius, including exposed edges and corners;
boxes and positive-half-height capsules test the center path only. This is not general
continuous collision detection (jointed bodies and rotation-only hits still use discrete
contacts).
Use short fixed steps for accurate simulation. The terrain does not draw, inherit a node's
scale or track geometry edits; it lives until scene replacement or disposal. Removing a bound
node removes its body and connected joints. Never keep their IDs across scene imports.

Use `engine.physics.addCapsule(nodeId, radius, halfHeight, mass)` for body-shaped objects.
The capsule starts at the node's world pose; its central cylinder is aligned with the node's
local +Y, has length twice the half-height, and has a hemisphere of the given radius at each end.
A half-height of zero is spherical, and mass zero makes the capsule static.
For spheres, boxes and capsules, positive mass must remain nonzero when
converted to f32 and have finite representable reciprocal mass and primitive
inertia. Invalid body creation throws before allocating a body handle or
linking it to a scene node.

A bound node's position is synchronized through an invertible parent world
transform, including a hierarchy that composes to shear. If the parent
cannot be decomposed to TRS, the node keeps its existing local rotation;
this is not general rigid-body orientation support under shear. A singular
parent cannot invert positions and retains the previous local pose.

A query such as `engine.physics.raycast([0, 5, 0], [0, -1, 0], 10)` returns the
closest solid collider (or `null`): its live `bodyId`, `distance` in world units,
world-space `point` and unit surface `normal`. Static triangle colliders are included even
after the render geometry they were made from is deleted. The direction need not be normalized,
but it must be finite and nonzero; the maximum distance must be finite and nonnegative.
Removed bodies are never hit, and IDs refer to live physics bodies, not scene nodes.
Start the ray outside volumetric colliders for a surface intersection; an origin inside a
sphere, box or capsule reports a zero-distance overlap at the origin with a representative
outward normal, not its exit surface. Meshes and planes can be raycast from either side,
with a surface normal opposing the ray.
Use `engine.pick()` for visual selection instead.

### Overhead views and pointer rays

The web camera is perspective by default. Set an explicit, nonparallel world-up vector
to orient a top-down view without replacing the scene or invalidating its IDs:

```ts
engine.camera.endOrbit();
engine.camera.lookAt({ eye: [0, 8, 0], target: [0, 0, 0], up: [0, 0, -1] });
console.log(engine.camera.getUp());
const ray = engine.camera.rayAt(32, 32);
if (ray) {
  console.log(engine.physics.raycast(ray.origin, ray.direction, 100));
}
```

Omitted up and perspective projection options keep their current values (+Y initially).
For perspective views, `camera.get()` retains its previous shape; `getUp()` returns the authored
world-up vector. The camera ray starts on the near clipping plane, not at the
eye, has a unit direction, and is unbounded. `ray(x,y)` uses NDC (+Y up);
`rayAt(x,y,element?)` takes continuous top-left-origin physical pixels or CSS
offsets. Outside coordinates are valid for dragging; a zero-sized element
returns null. This ray can query physics independently of visible geometry.

Use `camera.fromScreen(x, y, depth)` to recover a world-space point from
continuous **physical engine pixels** (top-left origin) and explicit WebGPU clip
depth in the closed interval `[0, 1]`. The depth is not a linear distance, and
no CSS-element scaling or half-pixel offset is applied. Both Web entries use
the active perspective or symmetric/asymmetric orthographic camera, including
its current resize and authored up direction:

```ts
const world = engine.camera.fromScreen(48, 36, 0.5);
const screen = engine.camera.toScreen(world); // physical pixels and clip depth
```

Offscreen coordinates are allowed. This query returns a new finite
`Vec3Tuple`, throws on invalid numbers or an unrepresentable inverse (including
an extreme far/near ratio with a zero homogeneous divisor at far depth), and
does not render, pose the scene, read back a framebuffer or advance history.
Use `camera.rayAt` when no particular depth is known.

For custom projection math, `camera.getViewMatrices(region?)` returns the
active unjittered `CameraViewMatrices` in either Web entry: world-to-view,
view-to-clip and projection-times-view, as three separate owned column-major
`Float32Array` matrices of 16 elements each. The optional `CameraViewRegion`
is a contained nonempty rectangle in **physical engine pixels**, not CSS
coordinates. For example, on a 96 × 72 engine viewport:

```ts
const full = engine.camera.getViewMatrices();
const crop = engine.camera.getViewMatrices({ x: 24, y: 0, width: 48, height: 36 });
console.log(full.viewProjection, crop.projection);
```

The crop preserves world-to-view, eye and WebGPU clip-depth rows. The full
projection uses the current perspective aspect or the active fixed
symmetric/asymmetric orthographic bounds (unchanged by resize). The query
throws for malformed or out-of-bounds regions and crops that cannot be
represented accurately by the native projection. It does not render,
change the camera or advance history, and does not manage render tiles,
image stitching or cross-tile post-effect parity.

Orbit controls are deliberately +Y-up and cannot start from a rolled or
exactly vertical view. End them before changing to an incompatible pose.
Invalid camera changes do not alter the previous pose or controls. An
incompatible scene import stops orbit and releases its DOM listeners and
touch-action override. A compatible +Y-up scene import retains the orbit.
### Symmetric and asymmetric orthographic views

Use an explicitly authored orthographic camera in either Web entry without
replacing the scene or changing its resource IDs:

```ts
engine.camera.endOrbit();
engine.camera.setOrthographic({
  eye: [0, 0, 4], target: [0, 0, 0], up: [0, 1, 0],
  xMag: 2, yMag: 1.5, near: 0.1, far: 250,
});
const orthographic = engine.camera.getOrthographic();
console.log(orthographic?.xMag);
engine.camera.lookAt({ eye: [3, 2, 5], target: [0, 0, 0] });
```

Magnifications are positive half-extents in camera space, and the finite
near/far distances are explicit. Resize keeps both authored extents fixed
(unlike perspective's automatic aspect update). The returned orthographic
state is an owned snapshot, or null in perspective mode. `get()` rejects
orthographic mode instead of reporting inactive perspective values; `getUp()`
returns the active authored up in either mode. Camera rays are parallel in an
orthographic view, start on the near plane, and work with `toScreen`,
`pick`, `pickAt` and `pickPixel` using the active camera. Calling `lookAt`
explicitly returns to perspective, retaining the earlier perspective
projection defaults and the active up when omitted.

End orbit before adopting an orthographic camera. Orbit, legacy `fit()` and
scene JSON export remain perspective-only and reject in orthographic mode
without changing the scene or camera. The separate explicit
`camera.fitOrthographic(nodeId?, margin = 1.1)` frames the selected subtree
or whole scene in an existing orthographic view. It preserves the current
rolled orientation, authored aspect ratio and normalized asymmetric offset
while uniformly scaling the view rectangle and fitting positive depth.
Bounds follow the existing world-bounds policy, including hidden nodes.
An empty selection returns false; an invalid or stale ID, nonfinite margin,
margin below one, or perspective camera is rejected without changing the
authored camera or scene. Inadmissible finite projections are also rejected.
This does not change legacy perspective fitting or imply orbit support.

Likewise, adopting orthographic mode while
projected Gaussian splat batches are resident, or projecting a loaded
Gaussian cloud while orthographic is active, is rejected. GLB snapshot
export supports the active symmetric orthographic camera.

When composing an off-center view at a fixed camera eye, author all four
view-space coordinates explicitly with `setOrthographicBounds`:

```ts
engine.camera.endOrbit();
engine.camera.setOrthographicBounds({
  eye: [0, 0, 8], target: [0, 0, 0], up: [0, 1, 0],
  left: -1, right: 3, bottom: -0.5, top: 2.5, near: 0.5, far: 16.5,
});
const bounds = engine.camera.getOrthographicBounds();
console.log(bounds?.left, bounds?.right);
engine.camera.lookAt({ eye: [3, 2, 5], target: [0, 0, 0] });
```

The explicit bounds must be finite and representable with `left < right`,
`bottom < top` and `0 <= near < far`. The complete snapshot preserves the
four authored coordinates through resize, including for symmetric views;
it is null in perspective mode. `getOrthographic()` retains its symmetric
magnification shape and rejects asymmetric views rather than discarding their
offset. The raw `orthographic_camera_values()` packet reports half-extents;
use `orthographic_camera_bounds_values()` for the exact bounds. Invalid pose,
projection or viewport rays are rejected before adopting a camera. An
asymmetric camera cannot be represented by the glTF camera snapshot: use
`exportGlb({ camera: false })` to export the scene without it. This API does
not provide automatic imported glTF camera adoption, tiled view offsets or
an orthographic orbit, post-effect or splat rendering profile.

### Picking styled geometry as well as triangles

`engine.pick()` and `pickAt()` remain continuous world-space triangle ray queries.
Use `engine.pickPixel(x, y, element?)` to sample the center of the physical
pixel containing the coordinates. Coordinates are top-left-origin physical
pixels by default, or content-box CSS offsets if an element is given.
Fractional coordinates round down **after** CSS-to-physical scaling; outside
the picture returns null. Queries work without drawing first, at up to 16 Mi
pixels.

```ts
const hit = engine.pickPixel(32, 32);
if (hit) {
  console.log(engine.scene.getName(hit.nodeId), hit.primitive.kind, hit.depth);
}
```

The result has `nodeId`, world `position`, normalized unjittered `depth` in
[0, 1), `uv` and `primitive`. A `triangle` index is local to the source
mesh; a `flatTriangle` index is local to the viewport-expanded geometry of a
styled line or sprite, not the original segment or point. This is geometric
coverage, including dash gaps, occlusion by closer triangles and the current
skin/morph pose. It does not test alpha masks, transparency compositing or
custom shader displacement. Unstyled single-pixel lines/points, particles,
splats and debug lines are not selected.

### Ordered triangle hits for overlapping draws

Use `engine.pickDrawHits(ray, maxDraws)` in either Web entry to cycle through
overlapping or occluded triangle geometry, with one nearest hit per retained
draw. Supply an arbitrary finite world ray or a camera ray. The explicit
integer limit (1 to 4096) bounds all retained draws, including non-triangles,
before building the validated snapshot picker; excess throws even on a miss.
It is not a budget for scene extraction or a limit that silently truncates
the returned list.

```ts
const drawHits = engine.pickDrawHits(engine.camera.ray(0, 0), 256);
for (const hit of drawHits) {
  console.log(hit.nodeId, hit.draw, hit.distance, hit.triangle);
}
```

The owned list is ordered by nonnegative world-ray distance, then snapshot
draw ordinal for equal distances. Distinct attachments on the same node
remain separate; the draw ordinal is not a persistent ID. The query returns
the original triangle index and interpolated source UV at the current
skin/morph pose. It respects visible active layers, keeps off-camera retained
draws, does not render or advance frame history, and returns an empty list
on a miss. It is not every intersected triangle or framebuffer visibility:
alpha, custom shader displacement, sidedness culling, lines, points, styled
primitives, particles and splats do not participate in coverage.

### Source triangle vertices and posed barycentric weights

Use the supplemental `engine.pickDrawSurfaceHits(ray, maxDraws)` query in
either Web entry to recover the original indexed vertices and barycentric
weights of each nearest retained draw hit. It preserves the existing
`pickDrawHits` result fields, order, draw budget and current pose semantics.
The additional owned triplets use original index-buffer order, including
after skin/morph deformation and reflected transforms. They are not a
normal, rest-space intersection or persistent triangle handle.

```ts
const surfaceHits = engine.pickDrawSurfaceHits(engine.camera.ray(0, 0), 256);
for (const hit of surfaceHits) {
  console.log(hit.vertices, hit.barycentric, hit.position);
}
```

Like the earlier geometric query, this does not render, test framebuffer
visibility or custom shader displacement, or return every intersected triangle.
A miss returns an empty owned list.

### Bounded world-radius picking of unstyled lines and points

Use `engine.pickRawRay(ray, { radius, near, far })` for indexed unstyled
`lines` and `points` in either Web entry. All bounds are explicit finite
world-unit values: radius and near are nonnegative, far is at least near,
and both ends are inclusive (zero radius and near equal to far are valid).
The direction is finite, nonzero, and normalized by the native query.

```ts
const ray = engine.camera.ray(0, 0); // or an arbitrary { origin, direction }
const hit = engine.pickRawRay(ray, { radius: 0.1, near: 0, far: 25 });
if (hit?.primitive.kind === "line") {
  console.log(hit.nodeId, hit.primitive.vertices, hit.primitive.fraction);
} else if (hit?.primitive.kind === "point") {
  console.log(hit.nodeId, hit.primitive.occurrence, hit.primitive.vertex);
}
```

Closest-pair selection returns the nearest eligible ray distance, the original
retained draw ordinal, segment or point occurrence (repeated indices remain
distinct), the source world position and UV before material transforms,
and the world-space separation. Each hit is an owned snapshot. It is not
a swept-radius entry test or framebuffer visibility test. Retained visible
draws at active layers participate even off-camera; the active camera can
be perspective or orthographic. The query does not render or advance frame
history. It does not select triangles, styled lines/sprites/points, particle
or splat draws and does not test alpha, occlusion or custom displacement.
Existing `pick`, `pickAt` and `pickPixel` semantics are unchanged.

### Picking raw indexed points by physical pixel

Use `engine.pickRawPointPixel(x, y)` in either Web entry for unstyled indexed
`points`, with integer physical viewport coordinates from the top left.
Unlike `pickPixel`, this query has no CSS element or coordinate scaling, and
unlike `pickRawRay`, it does not use a world-radius threshold.

```ts
const pointHit = engine.pickRawPointPixel(Math.floor(engine.width / 2), Math.floor(engine.height / 2));
if (pointHit) {
  console.log(pointHit.nodeId, pointHit.occurrence, pointHit.vertex, pointHit.depth, pointHit.position, pointHit.uv);
}
```

The owned result preserves the original retained draw and index occurrence
(repeated vertex indices remain distinct), the original vertex index and UV,
and the current posed world point itself, not a pixel-center position.
Unjittered depth is in `[0, 1)`, smaller is nearer; equal depths retain the
first draw then first occurrence. Visible draws and active layers participate
with either active camera projection. Coordinates must be numeric unsigned
32-bit integers; a miss or an outside pixel of a valid viewport returns `null`.
The viewport limit is 16,777,216 pixels. It does not render or advance frame
history. This uses the CPU raw-point raster convention, not framebuffer
visibility, GPU readback, alpha/compositing or custom displacement; triangles,
styled primitives, lines, particles and splats do not participate. Existing
triangle, styled-pixel and world-radius picking behavior is unchanged.

For nearest-neighbor artwork without changing every other texture:

```ts
const pixelArt = engine.textures.create(
  { width: 2, height: 1, data: new Uint8Array([255, 0, 0, 255, 0, 0, 255, 255]) },
  { wrapU: "clamp", filter: "nearest" }
);
```

An already loaded texture (including a model's texture ID obtained from
`materials.get(id)`) can be edited without decoding the image again:

```ts
const textureId = engine.materials.get(material).texture;
if (textureId !== null) {
  engine.textures.setSampling(textureId, { wrapV: "mirror", filter: "linear" });
}
```

The texture ID and every material reference remain live; any omitted value
stays as it was. Invalid edits leave the texture unchanged. Pixel updates
through `textures.update()` keep the edited sampler. Color interpretation and
internal imported UV selection stay unchanged. Distinct texture IDs retain
their own samplers, even when an imported asset shares the underlying image.
This API describes Tria's existing wrapping and single filter choices, not
independent minification/magnification settings or a GPU allocation guarantee.

To correct a decoded texture's color interpretation without decoding or
uploading the image again, set its explicit color-space tag:

```ts
const encodedImage = engine.textures.create(
  { width: 1, height: 1, data: new Uint8Array([128, 64, 192, 255]) },
  { colorSpace: "srgb" }
);
engine.textures.setColorSpace(encodedImage, "linear");
```

This reinterprets the original RGB bytes rather than converting them. The
same texture ID, RGBA bytes (including alpha), sampling options and imported
sampling-view metadata stay. All materials showing that texture use its new
interpretation; independently cloned textures are unchanged. A texture used
by any live normal, metallic-roughness or occlusion map must stay linear,
even if the material is not attached to a node. Invalid edits are atomic;
compressed textures and stored mip pyramids are rejected. This is an
in-memory decoded level-zero edit, not a color-management conversion,
compressed/GPU readback or a general mip-pyramid or GLB color-space override.

To inspect the actual decoded texture and edit its stored pixels without
retaining the original input, use `textures.readPixels(id)`:

```ts
const inspectableTexture = engine.textures.create(
  { width: 1, height: 1, data: new Uint8Array([255, 0, 0, 255]) },
  { filter: "nearest" }
);
const pixels = engine.textures.readPixels(inspectableTexture);
pixels.data[2] = 255;
engine.textures.update(inspectableTexture, pixels);
```

The snapshot includes independent top-row-first RGBA8 bytes, width, height,
color space, both wraps, filter and the explicit imported linear-level-zero
sampler flag. Mutating the snapshot cannot edit the engine; update explicitly
to change a texture that every referencing material still shares. It is
also usable for decoded imported model textures. It does not decode compressed
GPU textures, perform color conversion or read filtered, mip or render-target
pixels. The optional second argument is a payload budget of 0–64 MiB
(default 64 MiB), checked before the native copy. Other internal metadata
(e.g. imported UV selection) is not part of a texture recreation contract.

For a bounded inspection of an atlas, use
`textures.readRegion(id, x, y, width, height, maxBytes)`:

```ts
const readAtlas = engine.textures.create(
  { width: 2, height: 2, data: new Uint8Array(16).fill(255) }
);
const cell = engine.textures.readRegion(readAtlas, 1, 0, 1, 2, 8);
console.log(cell.textureWidth, cell.textureHeight, cell.x, cell.y, cell.data);
```

The nonempty rectangle is zero-based from the top-left, entirely inside the
stored image. `maxBytes` is a required integer selected-payload budget of
0–64 MiB, unlike `readPixels` and `updateRegion`, whose caps admit the whole
resident decoded payload. The region read can inspect a few texels of a legal
atlas whose entire decoded image exceeds that budget. It returns owned,
tightly packed original unpremultiplied RGBA8 bytes, its coordinates and
dimensions, the full texture dimensions and the current sampler/color
settings. It preserves even the RGB of zero-alpha texels and never edits
the source or its material bindings. Decoded stored mip pyramids are read
at level zero; compressed textures are denied. There is no filtering, color
conversion, GPU readback or full-image copy. The header, returned copy and
temporary transport memory are additional to the selected payload cap.

For inspection without copying any texels, use `textures.getMetadata(id)`:

```ts
const metadataTexture = engine.textures.create(
  { width: 1, height: 1, data: new Uint8Array([255, 0, 0, 255]) },
  { filter: "nearest" }
);
const metadata = engine.textures.getMetadata(metadataTexture);
console.log(metadata.width, metadata.height, metadata.storageFormat);
console.log(metadata.storedMipLevels, metadata.maxMipLevels, metadata.constantAlphaByte);
```

The constant-size record is independent of the texture and describes its
current stored dimensions, sampler/color interpretation, stored mip count,
theoretical maximum mip count and decoded or block-compressed storage family.
The alpha field is the exact cached common decoded alpha byte (including 0),
or `null` for varying or unknown alpha. Compressed textures have no decoded
alpha proof. This is metadata, not a texture pixel copy, compressed decoder,
GPU residency/device support query, or GPU mip-generation/readback guarantee.

For a bounded rectangular edit without replacing the full source on the
JavaScript side, use `textures.updateRegion(id, x, y, pixels, maxBytes?)`:

```ts
const atlas = engine.textures.create(
  { width: 2, height: 2, data: new Uint8Array(16).fill(255) }
);
// Replace the top-right pixel, retaining all other stored RGBA bytes.
engine.textures.updateRegion(atlas, 1, 0,
  { width: 1, height: 1, data: new Uint8Array([255, 0, 0, 128]) }, 16);
```

Coordinates are zero-based, top-left pixels; width and height must be positive.
The input is tightly packed, non-premultiplied RGBA8 in a genuine
`Uint8Array` or `Uint8ClampedArray` on an ordinary ArrayBuffer. It is
copied before the native edit. The optional cap (0–64 MiB, default 64 MiB)
applies to the **entire** resident RGBA payload, even for a no-op, not the
size of the rectangle. Temporary transport and rebuild memory is additional.
The size, texture ID, color space, wrap/filter and imported sampling-view
metadata stay; every existing material bound to this texture sees the edit.
Independent clones retain their pixels. Invalid, out-of-bounds and stale
edits change nothing; compressed, stored-mip and active CPU-mip views are
rejected. An exact no-op keeps the current allocation, while a changed
edit rebuilds the immutable backing. This is not a GPU subimage upload
or a partial-upload performance guarantee.

To give one material an independent texture instead of editing every material
that shares an image, clone the stored decoded texture first:

```ts
const sharedImage = engine.textures.create(
  { width: 1, height: 1, data: new Uint8Array([255, 0, 0, 255]) }
);
const sharedMaterial = engine.materials.create({ texture: sharedImage, unlit: true });
const uniqueImage = engine.textures.clone(sharedImage);
const uniqueMaterial = engine.materials.clone(sharedMaterial);
engine.materials.update(uniqueMaterial, { texture: uniqueImage });
engine.textures.setSampling(uniqueImage, { wrapU: "clamp" });
```

The clone has a new independently editable texture ID with initially shared,
immutable RGBA texels and unchanged color and sampling settings, including
imported complementary UV selection and explicit level-zero linear filtering.
It does not change existing material bindings. After explicit rebinding,
pixel, sampler or color-space edits affect only their texture ID and its users. Each
texture is released separately when its own material references are gone.

To inspect references before rebinding or removing a live texture, use
`textures.materialUses(id, maxMaterials)`. The owned records are ordered by
material ID, with one record per registered material handle and its authored
texture slots in the fixed order: `texture`, `normalTexture`,
`metallicRoughnessTexture`, `occlusionTexture`, `emissiveTexture`, `matcapTexture`.
A material referenced by several nodes still appears once; hidden, unbound
and imported materials count if registered and live. Independently cloned
texture views are distinct even when they share immutable texels. The
required whole-number budget (0–65536) covers **all** live material IDs,
including unrelated materials, not just matches. Zero admits only an empty
registry. Invalid/retired IDs, an exceeded budget or inconsistent registrations
throw without changing the engine. Repeating the query observes current
bindings without modifying earlier returned records. This is not a draw-use
count, texture-pixel/decode operation, GPU residency query or disposal action.

The clone API is for decoded level-zero textures, not compressed textures or
stored mip pyramids. It does not guarantee shared GPU allocations or clone a
browser image, video clock or render target.

### Model playback clocks and failed samples

For loaded models, `model.play(clip, {time: ...})` and
`model.time = ...` accept finite clock times in seconds. The clock is
mapped before evaluating the pose: once mode clamps, repeat wraps at
the clip duration, and pingpong keeps a two-duration phase and samples
forward then backward. A zero-duration clip stays at time zero.
This lets a long-running or externally synchronized timeline seek without
losing fractional frame times before wrapping. Call `play()` with a clip
name or index from `model.clips` before assigning `model.time` or
`model.speed`: both setters throw if no clip plays. A speed of zero pauses,
negative speed plays backward, and a once-mode clip at its end still counts
as playing. `model.stop()` returns to the authored rest pose (with an optional
nonnegative fade in seconds). Use `engine.update(dt)` or `engine.animate()`
to advance the clock.

Animations are sampled before committing their transforms, morph weights,
and clocks. If an authored interpolation cannot produce a finite valid
pose, the call throws and leaves the previous model pose and animation
state intact. If any animation sample in a tick fails, **all** active
models remain at their prior state. You can stop or seek a valid time rather than
recovering a partially applied pose.

### Retained model animation actions

On the asset-capable `@tria-rs/web/gpu` entry, call
`model.getAnimationActions(maxActions)` to inspect an owned array of the
currently retained actions in native list order. Pass an explicit primitive
integer cap from 0 through 4096: a smaller cap than the current list is an
error rather than a truncated result, and zero admits only an idle model.

For example, use `model.getAnimationActions(4096)` to populate an animation
timeline with each action's current clip index, phase, and fade progress.

Each `ModelAnimationAction` includes the original clip index, mapped clock,
folded sample time, native duration, speed, loop mode, stored fade weight,
target weight and movement/primary flags. In a crossfade, the outgoing and
incoming actions remain individually visible; after `stop(fade)`, fading
outgoing actions may remain even when `model.playing` is null. Zero-weight
incoming or not-yet-pruned actions can also be retained. The weight is the
raw stored fade weight, not a normalized effective layer influence.
Changing a returned object or the cached clip name/duration cannot edit
native action state. This bounded readback does not update time, sample a new
pose, render, export mixer state or add arbitrary animation-action handles.
The existing primary playback getters remain unchanged; removed models and
disposed engines reject the query.

### Manual model morph weights

On the asset-capable `@tria-rs/web/gpu` entry, a loaded model exposes
`model.getMorphWeights(nodeId)` as an owned `Float32Array` in authored target
order. The snapshot can inspect a live model-owned morph node even while it
plays or is skinned; changing the returned array does not edit the model.

Call `model.setMorphWeights(nodeId, weights)` with one finite number in
[0, 1] per authored target (a Float32Array or array), for a live, owned,
unskinned imported node whose attachments have consistent position-only
morph targets. It edits only the current weights of that node, not its
shared geometry or the weights of peers using the same geometry. It does
not render, advance time or rewrite the authored rest pose or clips.
Validation includes current local and world bounds and precedes the write.
Stale, foreign or replaced nodes, incompatible targets, skinned nodes,
invalid values and active or fading model actions are rejected; finish a
fade before editing.

A later `play()` takes over from the authored animation/rest data.
`stop()` after playback restores the authored rest; calling it with
no live action leaves the manual weights unchanged. GLB export keeps the
current unbaked pose and, with `animations:true`, the supported retained
original clip channels. This is not arbitrary morph-target authoring,
skin editing, normal/tangent morph editing or mixer-state baking.

### Editing imported model resources

An imported skinned or morphed mesh keeps its authored deformation streams
when updated in place with the same vertex count and vertex correspondence.
These streams are not writable through `geometries.update()`, so changing
that count throws before changing the mesh. To choose a different vertex count, create a new
geometry and call `scene.setMesh(node, geometry, material)`: this replaces the
mesh binding and detaches its old skin/morph drivers, while leaving the
model's node transform animation intact. To change only a material and keep
the deformation, use `scene.setMaterial()` for every part, or
`scene.setMaterialAt(node, partIndex, material)` to change only the zero-based
attachment listed by `scene.getMaterials(node)` and `scene.getGeometries(node)`.

```ts
const parts = engine.scene.getMaterials(mesh);
if (parts.length > 1) {
  const replacement = engine.materials.create({ baseColor: [0.2, 0.5, 0.9] });
  engine.scene.setMaterialAt(mesh, 1, replacement);
}
```

This does not clone a shared material or change another node's bindings,
geometry, render layers or animation. The replacement must be compatible
with the selected mesh's complementary UV stream. An invalid part or ID
throws without rebinding anything. Materials and textures retain their
existing ownership: explicitly release any unused user-owned resources,
or let an imported model retire its own unreferenced resources.

For a static triangular attachment, `scene.setGeometryAt(node, partIndex, geometry)`
instead changes only the mesh resource at its zero-based `getGeometries(node)`
index. Both selected meshes must be triangle lists, and no binding on the
node (even a hidden sibling) may carry skinning or morph targets/weights.
The existing material must accept the replacement's complementary UV stream.
Other parts, per-part draw masks, materials, transform, hierarchy, visibility
and shadow settings stay unchanged. Unlike `setMesh`, this does not collapse
the node's attachments or detach mesh animation. Invalid IDs or part indices,
unsupported deformation/topology and incompatible UVs throw without rebinding.
It neither renders nor clones, frees or transfers ownership of geometry:
keep shared users alive and release unused caller-owned geometry explicitly.
A caller-owned replacement on an imported static node remains caller-owned.

For an atomic change of one static triangular attachment's geometry, material
and draw mask together, use `scene.replacePart(nodeId, partIndex, geometryId,
materialId, layerMask, maxParts)`. Both Web entries accept this method; it
returns the scene for chaining. All arguments are explicit unsigned integer
values, with `maxParts` from 1 through 4096 for the complete current node
attachment list. The selected geometry must be a static triangle list before
and after the change, all current bindings must be live, and skinning or
morph targets/weights anywhere on the node are rejected. The final material
must accept the replacement geometry's complementary UVs; it is not tested
against the intermediate old pair. A fully validated identical tuple is a
no-op. Invalid requests leave the entire node unchanged. An edit preserves
visibility, other attached parts and resource ownership, and issues no render.
Layer mask zero is valid. Existing `setGeometryAt`,
`setMaterialAt` and `setDrawLayerMaskAt` remain separate operations.

When several such attachments on the same node must change together, use
`scene.replaceParts(nodeId, parts, maxParts)`. Unlike sequential calls to
`replacePart`, a late invalid record leaves every attachment unchanged:

```ts
import type { GeometryId, MaterialId, NodeId, Scene } from "@tria-rs/web";

function replaceTwoParts(
  scene: Scene, nodeId: NodeId,
  rightGeometry: GeometryId, rightMaterial: MaterialId,
  leftGeometry: GeometryId, leftMaterial: MaterialId,
): Scene {
  return scene.replaceParts(nodeId, new Uint32Array([
    1, rightGeometry, rightMaterial, 0,          // inactive part
    0, leftGeometry, leftMaterial, 0x80000000,  // layer 31
  ]), 2);
}
```

The packet is a nonempty array of unsigned 32-bit quadruples
`[partIndex, geometryId, materialId, layerMask]`; a plain number array or an
ordinary-buffer `Uint32Array` is copied before the raw call. Indices need not
be sorted, but duplicates are rejected. The explicit part limit (1..4096)
covers both the complete current list and the number of replacement rows
(up to 16,384 words); untouched ordinals stay in place. Every current and
replacement handle must be live and uniquely registered, including hidden
siblings. Only selected old and new meshes must be static triangle lists;
a static line or point sibling may remain unchanged. Skin or morph bindings
anywhere on the node and incompatible final UV pairs are rejected. A fully
validated equal request is a no-op. This is a single-node authored binding
transaction, not a cross-node transaction, resource transfer, disposal or
GPU buffer operation. It does not render, consume new resource IDs, change
the node's visibility or transform, or retire existing resources.

A file material name refers to its original imported material while it
remains live. If all its users have been replaced or removed and you free it
with `materials.remove(id)`, `model.material(name)` returns `undefined`
(or the next still-live material with that name). Replacing a node's material
does not rename or rebind the imported material lookup.

### Scene JSON and scene replacement

`engine.exportSceneJson()` is a deterministic structural scene document,
**not a lossless glTF export or a running-session save**. This export requires
a perspective camera; it rejects active orthographic mode. It records the
hierarchy, transforms, meshes, material parameters, camera and lighting.
Attached lights are saved at their resolved world pose even before drawing,
but their node attachments are not preserved by the JSON round trip.
Image texture bindings and UV transforms, custom shaders, HDR environment
images, skin and morph deformation, model clips/playback, physics runtime
bodies/joints, draw-layer masks, particles, splats and debug lines are not preserved by this
web API's JSON round trip. A textured or animated scene may look different
after import. Keep the original GLB/glTF and image files if you need to
reconstruct those assets.

A successful `engine.importSceneJson(json)` replaces the current scene and
retires the old model and resource handles. Resolve node names and obtain
new IDs from `scene.find()`, `scene.ids()` and the resource accessors. Runtime
particle emitters and splat clouds in the previous scene are discarded too;
the next `particles.stepBatch(dt)` or `splats.project()` cannot revive them.
Add or load them again if the new scene needs them. A failed import leaves
the current scene and runtime effects intact, including the active camera.
A successful import restores the document's perspective camera.

### Export a GLB for another 3D tool

Both Web SDK entries expose `engine.exportGlb()`. It returns an owned binary
glTF 2.0 snapshot using the native Tria GLB writer. This is a useful
interchange path for a scene authored or edited in Tria, rather than a
lossless copy of an imported file or a running-session save.

```ts
const glb = engine.exportGlb();
const file = new Blob([new Uint8Array(glb)], { type: "model/gltf-binary" });
// Save or upload the file, or pass the bytes to another glTF loader.
```

Set `engine.exportGlb({camera: false})` to omit the active camera. The default
includes the active perspective or supported symmetric orthographic camera.
If the active orthographic bounds are asymmetric, camera-inclusive export
rejects rather than moving the eye; explicitly omit the camera to export the scene.
The snapshot includes the currently visible hierarchy, supported
mesh and material streams, embedded RGBA textures (PNG), current morph
weights, live skin bindings and resolved punctual lights. Taking it does
not require rendering a frame or change the scene. Node-following light
positions/directions are resolved at the current world pose; their live
attachments are not preserved. Imported clips are omitted by default; the
asset-capable entry can explicitly include retained ordinary glTF clips:

```ts
const animatedGlb = engine.exportGlb({ camera: false, animations: true });
```

This preserves original selected TRS and morph-weight channels, names,
interpolation and duration, using the native writer's ordinary key
normalization and terminal holds. Hidden/retired targets and replaced
mesh-specific morph drivers are omitted; their remaining transform
channels stay intact. Clips are ordered by model ID and source clip order;
the current scene state is the file's default pose before playback. This is not
animation rebasing, mixer/playback/crossfade baking, arbitrary authoring
of new clips, or shared instanced morph export. The latter is rejected
explicitly, as is animation export on the base module without assets.
A conservative aggregate limit of 3 million accessor elements (including
terminal holds), 500,000 animation/map/visibility entries and 64 MiB of
retained clip-name bytes is checked before additional key cloning. It is
an animation-specific limit, not an overall memory limit.

Runtime playback state, hidden nodes, runtime physics, particles, splats,
debug geometry, rectangular lights, environment, shadows and post effects
are not exported. Renderer-specific materials may become standard glTF materials; line and
point sizes are not carried over. GPU-only compressed textures and
unrepresentable glTF values cause an error. Keep source assets for a
lossless editing workflow.

Effective Unlit materials export `KHR_materials_unlit` without dormant incompatible
physical extensions; supported texture transforms, alpha coverage and double-sidedness
are unchanged. Live authored material data is not edited. A visible Unlit draw with
positive optical transmission, or a line/point with an incompatible active
emissive-strength extension, throws rather than emitting a conflicting or silently
altered file. The bounded branch exporter already excludes nontriangles and applies
the same Unlit transmission admission only to selected active draws.

Use `engine.exportGlbBranch(nodeId, maxBytes)` on either Web entry to hand
off one currently visible static triangle branch, rather than the whole scene.
Ancestor shells retain their local transforms and included child edges, keeping
the selected branch in its current placement without reparenting the source.
Hidden subtrees, masked or empty draws, siblings and other roots contribute no
mesh resources. A visible masked-only node may remain as a transform-only node.
Active nonempty draws must have live mesh/material handles, ordinary triangle
topology, Standard/Physical/Unlit shading and decoded RGBA textures in the
writer's supported slots, with no skin or morph data. Invalid or unsupported
selected draws throw; cameras, lights, animation, physics and renderer-only
effects are not included. This is not a render bake or lossless source export.

The explicit integer `maxBytes` is between zero and 64 MiB inclusive and caps
the complete returned GLB. Fixed native work limits are 4,096 included nodes,
65,536 root/child candidates, 65,536 selected binding entries, 250,000 vertex
items, 750,000 index items, 64 MiB of decoded RGBA input and 1 MiB of included
UTF-8 node names. Geometry and texture input is charged per admitted binding
even when resources are shared. The candidate budget includes unrelated roots
and immediate children of included nodes, and the binding budget includes masked
and empty entries. These are not a total scene or peak memory limit. The returned
bytes are owned and independent; export does not draw or change scene identities.

### Physical pixel dimensions

`new TriaEngine(width, height)` and `engine.resize(width, height)` take
positive whole numbers of physical pixels, at most 16 Mi pixels in total.
GPU renderer canvases retain their own size rules, including zero width or
height while suspended. For a GPU canvas with zero initial size or a size
beyond the CPU viewport limit, initialize the engine at `1, 1` and let the
first successful GPU draw synchronize its viewport. Texture images must have positive whole
pixel dimensions and at most 64 Mi pixels. Invalid dimensions or RGBA byte
counts are rejected before copying pixels or allocating a scratch canvas,
leaving the previous viewport or texture image intact.

## Coming from three.js

Both sides assume a `scene`, a `camera` and a `renderer`, or an `engine` and a `renderer`.

<table>
<tr><th>three.js</th><th>Tria.rs</th></tr>
<tr><td colspan="2">A mesh</td></tr>
<tr><td>

```js
const mesh = new THREE.Mesh(
  new THREE.SphereGeometry(0.5),
  new THREE.MeshStandardMaterial({
    color: 0xe6a879, metalness: 1, roughness: 0.3,
  }),
);
scene.add(mesh);
```

</td><td>

```ts
const copper = engine.materials.create({
  baseColor: rgb(0xe6a879), metallic: 1, roughness: 0.3,
});
const mesh = engine.scene.addPrimitive("ball", "sphere", copper);
```

</td></tr>
<tr><td colspan="2">Own geometry</td></tr>
<tr><td>

```js
const geometry = new THREE.BufferGeometry();
geometry.setAttribute("position",
  new THREE.BufferAttribute(positions, 3));
geometry.setIndex(new THREE.BufferAttribute(indices, 1));
geometry.computeVertexNormals();
scene.add(new THREE.Mesh(geometry, material));
```

</td><td>

```ts
const geometry = engine.geometries.create({ positions, indices });
const own = engine.scene.addMesh("own", geometry, material);
```

</td></tr>
<tr><td colspan="2">Textures</td></tr>
<tr><td>

```js
const loader = new THREE.TextureLoader();
const map = await loader.loadAsync("wood.jpg");
map.colorSpace = THREE.SRGBColorSpace;
const normalMap = await loader.loadAsync("wood-normal.png");
const wood = new THREE.MeshStandardMaterial({ map, normalMap });
```

</td><td>

```ts
const texture = await engine.textures.load("wood.jpg");
const normalTexture = await engine.textures.load("wood-normal.png", {
  colorSpace: "linear",
});
const wood = engine.materials.create({ texture, normalTexture });
```

</td></tr>
<tr><td colspan="2">Sprites, wide and dashed lines</td></tr>
<tr><td>

```js
const leaves = await loader.loadAsync("tree.png");
const sprite = new THREE.Sprite(
  new THREE.SpriteMaterial({ map: leaves, alphaTest: 0.5 }),
);
sprite.center.set(0.5, 0);
sprite.scale.set(2, 3, 1);
scene.add(sprite);
const path = new LineSegments2(
  new LineSegmentsGeometry().setPositions([0, 0, 0, 4, 0, 0]),
  new LineMaterial({
    color: 0xffaa00, linewidth: 4,
    dashed: true, dashSize: 0.3, gapSize: 0.1,
  }),
);
path.computeLineDistances();
scene.add(path);
```

</td><td>

```ts
const leaves = await engine.textures.load("tree.png");
const tree = engine.materials.create({
  texture: leaves, alphaCutoff: 0.5,
  point: { size: [2, 3], anchor: [0.5, 1] },
});
engine.scene.addPrimitive("tree", "point", tree);
const segments = engine.geometries.create({
  positions: [0, 0, 0, 4, 0, 0], topology: "lines",
});
const dashes = engine.materials.create({
  baseColor: rgb(0xffaa00),
  line: { width: 4, dash: 0.3, gap: 0.1 },
});
engine.scene.addMesh("path", segments, dashes);
```

</td></tr>
<tr><td colspan="2">Lights and shadows</td></tr>
<tr><td>

```js
renderer.shadowMap.enabled = true;
const sun = new THREE.DirectionalLight(0xffffff, 3);
sun.position.set(5, 8, 4);
sun.castShadow = true;
scene.add(sun);
const lamp = new THREE.PointLight(0xffffff, 20, 10);
lamp.position.set(0, 3, 0);
lamp.castShadow = true;
scene.add(lamp);
mesh.castShadow = mesh.receiveShadow = true;
```

</td><td>

```ts
engine.lights.setSun([5, 8, 4], [3, 3, 3]).setSunShadow();
const lamp = engine.lights.addPoint({
  position: [0, 3, 0], color: [1, 1, 1],
  intensity: 20, range: 10, castShadow: true,
});
```

</td></tr>
<tr><td colspan="2">Groups and transforms</td></tr>
<tr><td>

```js
const arm = new THREE.Group();
arm.position.set(0, 1, 0);
arm.rotation.set(0, Math.PI / 4, 0);
arm.add(mesh);
scene.add(arm);
const box = new THREE.Box3().setFromObject(arm);
```

</td><td>

```ts
const arm = engine.scene.addGroup("arm", {
  position: [0, 1, 0], euler: [0, Math.PI / 4, 0],
});
engine.scene.setParent(mesh, arm);
const box = engine.scene.worldBounds(arm);
```

</td></tr>
<tr><td colspan="2">Animation loop</td></tr>
<tr><td>

```js
const clock = new THREE.Clock();
renderer.setAnimationLoop(() => {
  mesh.rotation.y += clock.getDelta();
  renderer.render(scene, camera);
});
```

</td><td>

```ts
const loop = engine.animate((dt, time) => {
  engine.scene.setEuler(mesh, 0, time, 0);
}, { renderer });
```

</td></tr>
<tr><td colspan="2">Orbit controls</td></tr>
<tr><td>

```js
const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
controls.maxPolarAngle = Math.PI / 2;
// and controls.update() in every frame
```

</td><td>

```ts
const controls = engine.camera.orbit(canvas, { minElevation: 0 });
```

</td></tr>
<tr><td colspan="2">A model with animation</td></tr>
<tr><td>

```js
const gltf = await new GLTFLoader().loadAsync("robot.glb");
scene.add(gltf.scene);
const mixer = new THREE.AnimationMixer(gltf.scene);
const walk = THREE.AnimationClip.findByName(
  gltf.animations, "Walk");
mixer.clipAction(walk).play();
const head = gltf.scene.getObjectByName("Head");
// and mixer.update(dt) in every frame
```

</td><td>

```ts
const robot = await engine.models.load("robot.glb");
robot.play("Walk");
const head = robot.find("Head");
engine.camera.fit(robot.root);
```

</td></tr>
<tr><td colspan="2">Picking</td></tr>
<tr><td>

```js
const raycaster = new THREE.Raycaster();
canvas.addEventListener("click", (event) => {
  const pointer = new THREE.Vector2(
    (event.offsetX / canvas.clientWidth) * 2 - 1,
    1 - (event.offsetY / canvas.clientHeight) * 2);
  raycaster.setFromCamera(pointer, camera);
  const [hit] = raycaster.intersectObjects(scene.children);
  if (hit) console.log(hit.object.name, hit.point);
});
```

</td><td>

```ts
canvas.addEventListener("click", (event) => {
  const hit = engine.pickAt(event.offsetX, event.offsetY, canvas);
  if (hit) console.log(engine.scene.getName(hit.nodeId), hit.position);
});
```

</td></tr>
<tr><td colspan="2">Cleaning up</td></tr>
<tr><td>

```js
scene.remove(mesh);
mesh.geometry.dispose();
mesh.material.dispose();
controls.dispose();
renderer.setAnimationLoop(null);
renderer.dispose();
```

</td><td>

```ts
engine.scene.remove(mesh);
engine.materials.remove(copper);
renderer.free();
engine.dispose(); // ends the controls and the loop as well
```

</td></tr>
</table>

Differences to know: of the directional lights only the sun casts shadows. Lights are no objects of
their own, so give a light a `node` to move it. UVs start at the top left as in glTF, so there is no
`flipY`. Every mesh casts and receives shadows until `engine.scene.setShadows()` says otherwise.

## Image effects

```ts
engine.postProcess.set({
  toneMap: "neutral",
  bloomEnabled: true,
  dofEnabled: true,
  dofFocusDistance: 4,
});
engine.scene.setSelected(mesh, true); // draws an outline around it
```

`PostProcessOptions` lists all of them. `postProcess.set()` reads declared top-level
settings once, including class accessors and nonenumerable properties.
Omitted or `undefined` settings stay; invalid options leave the previous
configuration unchanged. A disposed engine rejects the write before entering WASM.
Temporal smoothing, reflections and light shafts need WebGPU, the others also
work with WebGL2 and on the CPU.

## On the CPU

```ts
import { initTria, TriaEngine } from "@tria-rs/web";

await initTria();
const engine = new TriaEngine(640, 360);
engine.camera.lookAt({ eye: [0, 1.5, 4.5], target: [0, 0, 0] });
engine.lights.enableStudioIbl(0.9).enableCsm(4, 1024, 120);
engine.postProcess.setCinematic(true);

const mat = engine.materials.create({
  baseColor: [0.85, 0.35, 0.12, 1.0],
  metallic: 0.75,
  roughness: 0.25,
  clearcoat: 0.4,
});
engine.scene.addPrimitive("copper_sphere", "sphere", mat, [0, 0, 0], [1.2, 1.2, 1.2]);

const rgba = engine.renderCpu();
const png = engine.exportPng();
const json = engine.exportSceneJson();
engine.dispose();
```

In Node, pass the bytes yourself:

```ts
import { readFileSync } from "node:fs";
import { initTriaSync } from "@tria-rs/web";

initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))));
```

### First animated GLB in Node: render, inspect, and pick

No window, browser or GPU needed. The model-loading API lives in `@tria-rs/web/gpu`,
whose `renderCpu()` uses the Rust software renderer. Use the project's small synthetic
`crates/tria-assets/fixtures/ribbon.glb` fixture (2,664 bytes,
created by `crates/tria-assets/fixtures/build_ribbon.py` in the [source repository](https://github.com/OnourImpram/tria-rs),
Tria.rs Contributors, MIT OR Apache-2.0; see [LICENSE-MIT](LICENSE-MIT) and
[LICENSE-APACHE](LICENSE-APACHE)). It has a two-joint skin, a morph target and the
one-second **Lift and billow** clip. There are no third-party model downloads.

With Node 22.18+ and the built Web package (see [Building](#building)), run this
one command from the repository root:

```sh
node packages/tria-web/examples/ribbon.mjs crates/tria-assets/fixtures/ribbon.glb ribbon-output
```

Or, after installing the Web package from a tarball, supply the same fixture from
your checkout:

```sh
node node_modules/@tria-rs/web/examples/ribbon.mjs /path/to/ribbon.glb ribbon-output
```

[`examples/ribbon.mjs`](examples/ribbon.mjs) uses only the public SDK and Node
standard library. It writes three **192 × 144 PNGs** and `witness.json` to the
output directory, also printing that JSON. The camera is fitted once to the
terminal pose (the complete envelope of this fixture), then rewound; no refit
hides the changes in pose. At seconds 0, 0.5 and 1, the Lift joint's Y
position is 0, 0.5 and 1; the world bounds grow from `[2,1,0]` to `[2,2,1]`,
and the geometric pixel hits identify different Ribbon triangles. The witness
records bounds, import warnings, changed pixels relative to an empty render,
their screen extent, selected triangles, and source/RGBA/PNG hashes. Counts and hashes describe the
actual run; they are not a performance measurement or a GPU parity claim.

Optional browser preview from a **source checkout**: after building the Web package,
serve the repository root with `python3 -m http.server 8000 --bind 127.0.0.1` and
open <http://127.0.0.1:8000/packages/tria-web/examples/ribbon.html>.
Use `?backend=webgpu` to require WebGPU or `?backend=webgl2` to require WebGL2;
the default auto mode reports the actual backend, label and fallback reason.
Buttons sample the same three pose times; click the canvas for a geometric hit.
The browser preview is a recipe, not a measured GPU comparison. The direct CPU
Node and packed-consumer tests were exercised independently; this particular
browser page has not been verified on a browser GPU yet.

Use the documented TypeScript argument types. Rejected values and operations
throw an `Error` (sometimes a `TypeError`) with context about the problem,
for example ``"`sun direction` is [0, 0, 0], expected a finite vector that is not zero"``.
TypeScript types are not a runtime validator for untrusted input; validate it
before packing into typed arrays, which may already have converted values.

## Batches

A call between JavaScript and WebAssembly has a fixed cost, so large data crosses in one packed
`Float32Array`, `Float64Array` or `Uint32Array`: `scene.readTransformsBatch`, `scene.updateInstancesBatch`, `scene.updateTransformsBatch`,
`splats.loadPacked`, `particles.stepBatch`. `bench_runner.mjs` exports the benchmark functions
(`sampleCurvesBatch`, `bezier3dBatch`, `traverseFlat10k`, `traverseHier10k`,
`updateInstances10k`, `stepParticles100k`). From a source checkout,
`node scripts/benchmark-web.mjs` verifies and measures these six kernels; it does not compare rendering performance.

## Loading Gaussian splat PLY

The strict 3DGS PLY loader accepts vertex-only float32 ASCII or binary
little-endian data with complete degree 0–3 spherical harmonics. It accepts a
local file's bytes, not an image or an arbitrary model URL. For an initialized
engine, load and explicitly project:

```js
// `file` is a user-provided standard 3DGS .ply file (not a mesh PLY).
const bytes = await file.arrayBuffer();
engine.splats.loadPly(bytes, 250_000); // optional smaller splat-count limit
engine.camera.lookAt({ eye: [0, 0, 3], target: [0, 0, 0] });
engine.splats.project(); // repeat after camera movement, before rendering
```

Use `shDegree()` to read the loaded schema degree and `telemetry().splats` for
its count. A failed load leaves the old cloud and projection intact. Successful
PLY loads clear old projected batches. Count, input and decoded-storage budgets
apply; raw transfer copies and projection work are separate.

## Loading standalone SPZ v3

Both CPU-capable Web entries also admit explicit standalone gzip SPZ v3 data
through the same bounded native decoder. Pass local bytes, not a URL:

```js
const metadata = engine.splats.loadSpzV3(await file.arrayBuffer(), 250_000);
// { count, version: 3, antialiased } — the original source flag is metadata only.
engine.splats.project(); // with the active perspective camera
```

This replaces the resident cloud only after successful decoding and clears old
projected batches. It does not change the camera or antialiasing mode. The
compressed input, declared packed stream and decoded resident splat/SH storage
each have a separate 256 MiB cap; the gzip metadata cap is 64 KiB. The SDK
checks the two-million count ceiling and input byte length before the WASM copy.
No SPZ versions 1/2/4, automatic format detection, Gaussian-specific glTF
extension importer or SPZ exporter is implied. Numeric SH colors follow the
existing linear renderer (not every producer's display convention).
See [asset format boundaries](../../docs/ASSETS.md) for the full contract.

## Building

From a source checkout, use Rust with the `wasm32-unknown-unknown` target,
Python 3.11 or newer, Node 22.18 or newer, and the pinned wasm-bindgen CLI
(0.2.105; see the crate manifest). Install the target and matching CLI if
needed:

```sh
rustup target add wasm32-unknown-unknown
cargo install wasm-bindgen-cli --version 0.2.105 --locked
```

Then, from the repository root:

```sh
python3 scripts/web_sources.py --build   # both WebAssembly modules, from the repository root
cd packages/tria-web
npm ci                                   # installs the pinned TypeScript compiler
npm run build                            # generates dist; npm pack checks the fresh WASM binding first
npm test                                 # Node 22.18 or newer, no browser
```

`npm test` typechecks every TypeScript block of this file when it finds the
compiler, and runs the Tria table examples using local fixtures and headless
stubs. Node tests exercise the CPU renderer of both modules; browser GPU
drawing is tested separately. Run the remaining repository scripts below
from the repository root again (`cd ../..` from `packages/tria-web`).

`python3 scripts/web_sources.py` checks the fresh build binding against the committed Rust build inputs
and the exact CPU/GPU generated file inventory. It is a local integrity check, not a signed attestation.
For local debugging with manually built or reused bytes, `python3 scripts/web_sources.py --update`
records a **manual/unverified** binding; `python3 scripts/web_sources.py --allow-manual` explicitly
checks its integrity without asserting a fresh compilation. CI, source ZIPs and npm packing require
the fresh `--build` mode. A fresh build can recreate missing known Web-generated files in a checkout; missing Rust inputs or extra generated files remain errors. From a checkout, npm prepack also runs the Rust source check; from a standalone
package it can verify the recorded generated outputs only. After rebuilding in a checkout, stage the
new `wasm/BUILD_BINDING.json` and `wasm/SOURCES.sha256` and generated modules before packaging.
`TRIA_PAGE=web node scripts/browser-smoke.cjs` draws the example in a browser with Playwright. `docs/RELEASE_VALIDATION.md` in the [source repository](https://github.com/OnourImpram/tria-rs) describes forced backends and the flat-canvas negative control.

From the repository root, `python3 scripts/npm_consumer.py` packs a clean tracked-source
stage without prebuilt JavaScript and rejects extra, missing, unsafe or changed tarball
members. It installs only that tarball in a clean consumer, checks the actual emitted
declarations with strict Bundler and NodeNext TypeScript settings, renders through both
exported entry points, runs the fixture-free first image and animated ribbon examples,
and writes the byte-derived `web-package-report.json`. It does not publish to npm.

## Licences

`@tria-rs/web` is MIT OR Apache-2.0. `THIRD_PARTY.txt` has the notices of the crates inside the
WebAssembly files, wgpu, naga and others. `python3 scripts/notices.py --web` writes it from the
lockfile and the crates, and `scripts/web_sources.py --build` runs that.
