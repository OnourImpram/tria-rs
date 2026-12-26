# Find a Web SDK task

The landing page's task finder is a small, task-oriented guide to six tested
public method sequences. It is not a complete API reference or equivalent to
the extensive Three.js documentation. It supplements the ten Studio scenes,
the two [native scene recipes](STUDIO_SCENE_RECIPES.md), and the
[full Web SDK README](../packages/tria-web/README.md). Use the task finder to
search by intention (e.g. *ownership*, *hierarchy* or *outline*) or public
method name (e.g. `pickPixel` or `geometries.edges`).

Each expanded card has the complete Node ESM snippet, its exact native
`.mjs` download, a concrete expected result, and a pinned example/test source
hyperlink. The page neither executes
user-entered code nor imports external models or dependencies. Without
JavaScript the code disclosures and same-site file downloads remain usable;
text search and clipboard enhancement require JavaScript. Copy-denial displays a visible
readonly field containing the exact snippet for manual copy.

## Prepare and run

From a fresh local Node 22.18+ project, install an available local Tria
package tarball (this is not a claim that public npm registry installation
is available).

```sh
npm install /path/to/tria-rs-web-1.0.0.tgz
```

Download the exact `.mjs` file or copy the complete card into its suggested
filename, then run it in that local consumer. Five tasks require no asset.
For the model clip task, download both
`sample-a-model-clip.mjs` and the original 2,664-byte
[ribbon.glb](../crates/tria-assets/fixtures/ribbon.glb) from the same lesson,
save them in the same local consumer project, and run:

```sh
node sample-a-model-clip.mjs ./ribbon.glb
```

The fixture is the repository's original synthesized, self-contained GLB. No
additional model URLs are needed, and the installed recipe reads the two
files locally. The asset-capable `@tria-rs/web/gpu` module is needed for GLB
parsing, but that snippet renders on the CPU in Node. No GPU adapter or
renderer is created.

| Task | Expected bounded witness |
|---|---|
| [render-and-pick](../scripts/pages-tasks/snippets/render-and-pick.mjs) | Red generated sphere, center pixel [255,0,0,255], correct selected node |
| [derive-mesh-edges](../scripts/pages-tasks/snippets/derive-mesh-edges.mjs) | 24 edge vertices/indices, source geometry unchanged |
| [parent-and-place](../scripts/pages-tasks/snippets/parent-and-place.mjs) | Child world position [6,2,3] after moving parent |
| [batch-node-transforms](../scripts/pages-tasks/snippets/batch-node-transforms.mjs) | Two updates with exact world positions [−2,1,0] and [3,2,0] |
| [share-and-release](../scripts/pages-tasks/snippets/share-and-release.mjs) | Referenced geometry denied, both geometry and material released after last node |
| [sample-a-model-clip](../scripts/pages-tasks/snippets/sample-a-model-clip.mjs) | Lift and billow fixture joint height 0→1 and different CPU render bytes |

## Follow the model clip into an exported GLB

After sampling the original ribbon, download the separate
[export-model-clip.mjs](../scripts/pages-tasks/advanced/export-model-clip.mjs)
verifier beside the same 2,664-byte ribbon in the installed consumer:

```sh
node export-model-clip.mjs ./ribbon.glb ./ribbon-animated.glb
```

The verifier intentionally compares the default static export with
`engine.exportGlb({camera:false, animations:true})`. It inspects the output
GLB 2.0 JSON/BIN and the original fixture's named LINEAR
`Lift.translation` and `Ribbon.weights` channels at times 0 and 1. It then
loads the export in an independent CPU engine and compares exact full RGBA
and world bounds at times 0, 0.5, and 1 seconds. The expected lift heights
are 0, 0.5, and 1; the expected extents are [2,1,0], [2,1.5,0.5], and [2,2,1].
Only after these checks does it write a new GLB using an exclusive file
create. Existing outputs and the input are not overwritten.

This is one optional follow-on, not another task card, public API or SDK
unit test. It tests the exact original ribbon fixture, not arbitrary
import/export, a byte-for-byte GLB converter, or an exporter in Studio.
No GPU is initialized, the downloaded verifier and GLB are local, and
the existing tarball installation is sufficient. The accepted R55 package
was exercised offline with socket creation denied; the resulting GLB was
3,432 bytes, SHA-256
`7de34de74a233222e2f22c44251d7087fd61a104cf76dac900747831c2dea5d9`,
with identical source/reopened RGBA at all three times. A second run with a
new output name reproduced the output exactly. Missing input, an occupied
output, input-as-output and a previously exported filename all failed
without modifying the input or existing output. This is a historical
actual CPU fixture witness, not a guarantee about other renderers.
The package-consumer gate runs the separate verifier on the same
verified installed package and rechecks every package member before and
after, without building or packing again.

## Follow-on: inspect and explicitly edit a stored mesh

In the existing edge task, download `inspect-and-edit-mesh.mjs` into the
same local consumer with `@tria-rs/web` installed. Run
`node inspect-and-edit-mesh.mjs`. No asset, browser, GPU or output file is
needed. The example measures local triangle area 2, edits an independent
owned snapshot to area 4, confirms the original engine's bounds and CPU
pixels/picks are unchanged, then explicitly updates the stored geometry.
The updated frame matches an independently authored wider rectangle,
while an earlier snapshot retains its area 2.

This is stored local xyz/index/topology only, not a live GPU/WASM view,
world-space or currently skinned/morphed positions, or any other attributes.
The 72-byte budget covers 48 bytes of positions and 24 bytes of indices;
71 bytes is rejected. Temporary transport memory is additional. Updating
a shared geometry affects every node using it. See the package README
for the API contract. Three.js r188's
[BufferGeometry](https://threejs.org/docs/pages/BufferGeometry.html) and
[BufferAttribute](https://threejs.org/docs/pages/BufferAttribute.html)
are useful conceptual references for arrays and editing, not evidence of
identical API or implementation behavior.

## Follow-on: choose an authored material ordinal

The Local material lab has a separate Node CPU exercise. Download
`select-material-variant.mjs` and run `node select-material-variant.mjs`
in the installed asset-capable package consumer. The original self-contained
GLB is constructed entirely in memory; no model download, network access
or output file is required. Ordered names are `["Finish","Finish",""]`,
so select by ordinal, not by matching names. Default/ordinal 2 preserves
the core red, ordinal 0 selects green and ordinal 1 blue; an unmapped
yellow triangle remains unchanged. The four CPU frames are compared
byte-for-byte with independently authored ordinary-material references.
The lesson also checks metadata inspection does not adopt a model and
invalid fractional/out-of-range choices leave the existing scene and pixels
unchanged.

The [pinned r188 Three.js material-variant example](https://github.com/mrdoob/three.js/blob/r188/examples/webgl_loader_gltf_variants.html)
illustrates runtime material replacement. Tria's bounded
[authored variant import contract](ASSETS.md#authored-material-variants-load-time-selection)
is a distinct load-time choice, not a Studio selector, runtime switch,
configuration authoring or variant-table re-export. The example is original
and does not use the Three.js model or HDR assets.

## Follow-on: group a selection atomically

In the existing parent-placement task, download
`group-selection-atomically.mjs` into the installed local Node consumer
and run `node group-selection-atomically.mjs`. No asset, canvas, GPU,
network request or output file is required. The original two authored
tiles move under a translated, uniformly scaled parent in caller order;
stable node identities, descendant world matrices and full CPU frames
are checked against a directly authored reference. They are then
promoted back to the root list without changing representable world poses.

The second example deliberately uses a nonuniform destination.
The rotated selection would require a sheared local transform; an
ordinary sequential scalar loop succeeds for the aligned tile and
then fails for the rotated one, leaving a partial hierarchy edit.
The atomic operation rejects both orders of that mixed request,
duplicate selection and ancestor/descendant overlap, with unchanged
serialization, ordering, IDs, telemetry, world matrices and CPU pixels.
World pose preservation does not guarantee inherited visibility; this
is not a generic affine decomposition, undo stack, or Studio selector.

The [pinned Three.js r188 Object3D.attach source](https://github.com/mrdoob/three.js/blob/r188/src/core/Object3D.js)
provides a related single-object preserving-world operation and documents
its nonuniform-scale limitation. This original Tria lesson demonstrates
its own bounded multi-selection contract, not a claim about all
Three.js editor or scene-graph operations.

## Follow-on: make one shared geometry unique before editing

Open the optional native disclosure in the existing resource-ownership
task, download `make-geometry-unique.mjs` into the installed Node
consumer, and run `node make-geometry-unique.mjs`. The two original
procedural tiles share one textured static mesh. Recreating geometry
from the partial `readMesh` snapshot loses authored UV/color data in
this example; updating the shared source widens both tiles.

The lesson uses `geometries.clone` and `scene.setMesh` to attach a
distinct geometry to the right node, then explicitly widens its
positions only. The right tile's measured local triangle area doubles
from 0.25 to 0.5 while the left geometry, stored snapshot and both
node identities stay unchanged. The texture/picks and whole CPU frames
match independent directly authored references. The original geometry
can be retired after its last user; the clone survives. Premature
removal of either geometry, shared material or retained texture is
rejected without modifying the witnessed scene.

This is static stored geometry, not a material, node, skin, morph,
animation or currently posed clone. The material remains shared; an
owned readback is not an entire geometry clone. No external models,
files, GPU or network execution is needed. The
[pinned Three.js r188 BufferGeometry source](https://github.com/mrdoob/three.js/blob/r188/src/core/BufferGeometry.js)
and [official clone documentation](https://threejs.org/docs/pages/BufferGeometry.html#clone)
provide related conceptual guidance, not a claim of identical APIs
or all-attribute/backend behavior.

## Follow-on: inspect and explicitly edit a stored texture

From the existing **Render a first frame and pick an object** task, open the
optional follow-on and download `inspect-and-edit-texture.mjs` into an
installed Node CPU consumer. Run `node inspect-and-edit-texture.mjs`.
The authored 2×2 RGBA8 image is top-row-first. Two shared materials use one
stored texture on four tiles; the unrelated fifth tile uses another texture.

`textures.readPixels` returns an owned copy of the stored decoded pixels and
current sampler/color settings. Inspect and edit that copy; neither the original
input array nor mutations of the snapshot change the stored texture. The
explicit `textures.update` call deliberately changes both shared materials.
A 16-byte read cap accepts the 2×2 image, and a 15-byte cap rejects it. The
lesson checks analytic UV picks and compares complete CPU RGBA frames with
independently authored untextured constant-color references. The unrelated
tile remains unchanged. Release is denied while a material still uses the
texture, and retained snapshots remain usable after release and disposal.

The example is not a live WASM/GPU view, compressed-image decoder, filtered
or mipmapped GPU readback, or color-conversion API. It uses no external assets
or output files. This ownership and explicit-update distinction is related to
Three.js r188's [DataTexture](https://github.com/mrdoob/three.js/blob/r188/src/textures/DataTexture.js)
and [Texture.needsUpdate](https://github.com/mrdoob/three.js/blob/r188/src/textures/Texture.js)
workflow, but the two libraries' texture storage interfaces are not identical.

## Follow-on: save and reopen a structural scene

From the existing **Move two nodes with a single batch** task, open the
optional follow-on and download `save-reopen-static-scene.mjs` into an
installed Node CPU consumer. Run `node save-reopen-static-scene.mjs`.
The authored red and green tiles are arranged under a named group.
Move the group, then export the structural scene before the next draw.
The unchanged scene exports deterministically without drawing. A second
engine reopens the document and compares the restored pixels with both
the moved source scene and independently authored world-space references.

`importSceneJson` replaces the existing scene. Malformed JSON leaves the
previous scene, resources and pixels unchanged in this exercise.
On a successful replacement, old node, geometry and material handles
are retired; resolve the named group and children and obtain the current
resource handles. Do not treat IDs from the old scene as persistent keys.

A separate textured tile demonstrates a deliberate limitation: the image
texture binding is **not** preserved. Red stored texture pixels restore as
the white untextured base material, and the old texture handle is retired.
This is a structural document exercise, not a lossless GLB export or
running-session save. Original images and models, custom shaders,
animation, skin/morph deformation and runtime effects require separate
handling. No external assets, network or output files are needed here.
The related Three.js r188
[ObjectLoader](https://github.com/mrdoob/three.js/blob/r188/src/loaders/ObjectLoader.js)
workflows use that library's own scene format; file compatibility or
equivalent serialization coverage is not implied.

## Follow-on: repair authored base normals after editing a mesh

In the existing stored-mesh lesson, open **Next: repair lighting after editing
a mesh**, download [repair-mesh-normals.mjs](../scripts/pages-tasks/normals/repair-mesh-normals.mjs)
into the installed local consumer, and run `node repair-mesh-normals.mjs`.
Two original indexed triangles begin as a flat sheet with authored +Z normals.
Move one vertex to fold the sheet. The new cross products are +Z and 2×+Y;
the two shared vertices therefore have the independently calculated unit
normal (0, 2, 1)/√5, with +Z and +Y on the outer vertices. Positions-only
updates leave authored normals unchanged until
`geometries.recomputeSmoothNormals` explicitly rebuilds them.

The verifier compares the stale and repaired full CPU RGBA buffers with
independently authored geometry/normal references. It parses the exact GLB
unit-normal representation and verifies unchanged positions, indices, UVs
and colors, an unchanged caller-owned snapshot, and the same geometry, node
and material IDs. In the historical actual accepted R62 CPU run, the folded
face center pixel changed from [49,45,41,255] to [170,159,147,255]; the full
repaired frame matched its independent reference exactly. The repeated
rebuild and rejected line-mesh operation left the repaired frame unchanged.

The operation repairs **stored base normals**, not posed skin/morph normals,
tangent-space normals, or topology/welding. Other existing users of the
same geometry see the change; clone static geometry first when independent
users must remain unchanged. The
[pinned Three.js r188 computeVertexNormals implementation](https://github.com/mrdoob/three.js/blob/r188/src/core/BufferGeometry.js#L1018-L1078)
is a related conceptual reference for indexed face contributions. Its handling
of unused vertices differs from Tria's
[checked normal-reconstruction contract](RECOMPUTED_SMOOTH_NORMALS.md);
this is not a claim of universal implementation parity. No external asset,
GPU, browser or output file is needed.

## Maintenance and verification

The canonical code lives in `scripts/pages-tasks/snippets/`, outside the
published package. `python3 scripts/pages_tasks.py` prints the deterministic
escaped landing fragment, and `--check` verifies its exact embedded bytes.
The Pages builder adds exactly six named output-only snippets under
`recipes/` from those tracked canonical sources, after verifying the landing
section and source inventory. For the one asset-backed recipe it also copies
the exact existing tracked `crates/tria-assets/fixtures/ribbon.glb` to the
output-only `recipes/ribbon.glb` path, requiring 2,664 bytes and SHA-256
`c142cc4b0112792ed5278516504d102ffe0d2b42089a681681bca1824c127cc0`.
The additional advanced verifier is admitted from exactly one tracked
regular source under `scripts/pages-tasks/advanced/`, with a pinned length
and digest, and emitted to `recipes/export-model-clip.mjs`. No other
fixture or advanced file is included. The independent geometry follow-on admits
exactly one digest-pinned tracked regular file from
`scripts/pages-tasks/geometry/`, emitted as `recipes/inspect-and-edit-mesh.mjs`.
The material choice follow-on admits exactly one digest-pinned tracked regular
file under `scripts/pages-tasks/materials/` as `recipes/select-material-variant.mjs`.
The independent hierarchy follow-on admits exactly one digest-pinned
tracked regular source under `scripts/pages-tasks/hierarchy/` as
`recipes/group-selection-atomically.mjs`.
The unique-geometry follow-on admits exactly one digest-pinned tracked
regular source under `scripts/pages-tasks/ownership/` as
`recipes/make-geometry-unique.mjs`.
The texture inspection follow-on admits exactly one digest-pinned tracked
regular source under `scripts/pages-tasks/texture/` as
`recipes/inspect-and-edit-texture.mjs`.
The structural scene JSON follow-on admits exactly one digest-pinned tracked
regular source under `scripts/pages-tasks/scene-json/` as
`recipes/save-reopen-static-scene.mjs`.
The stored normal repair follow-on admits exactly one digest-pinned tracked
regular source under `scripts/pages-tasks/normals/` as
`recipes/repair-mesh-normals.mjs`.
Neither the scripts nor the fixture are
automatically executed, fetched by the landing, or added to the npm package.
There are no duplicated tracked recipe files or fixtures under
`apps/site`. Retain the exact source links when the examples remain unchanged. Re-pin only
after checking the intended source revision and line ranges.

The actual installed package runner accepts an already provisioned isolated
consumer and the corresponding real package report. It checks every installed
member against the report before and after, runs each exact complete snippet,
and verifies the named results independently:

```sh
python3 scripts/pages_tasks.py --check
node scripts/pages-tasks/run-snippets.mjs /path/to/consumer /path/to/web-package-report.json
python3 scripts/pages-tasks/verify-animation-export.py /path/to/consumer /path/to/web-package-report.json
python3 scripts/pages-tasks/verify-mesh-snapshot.py /path/to/consumer /path/to/web-package-report.json
python3 scripts/pages-tasks/verify-material-variant-lesson.py /path/to/consumer /path/to/web-package-report.json
python3 scripts/pages-tasks/verify-atomic-grouping.py /path/to/consumer /path/to/web-package-report.json
python3 scripts/pages-tasks/verify-unique-geometry.py /path/to/consumer /path/to/web-package-report.json
python3 scripts/pages-tasks/verify-texture-inspection.py /path/to/consumer /path/to/web-package-report.json
python3 scripts/pages-tasks/verify-scene-json-lesson.py /path/to/consumer /path/to/web-package-report.json
python3 scripts/pages-tasks/verify-normal-repair-lesson.py /path/to/consumer /path/to/web-package-report.json
```

These are six original checked learning recipes and eight separate follow-ons,
**separate from** the SDK unit-test totals. The original six recipes were
exercised against the exact local R44 fresh package tar
(2,457,395 bytes, SHA-256
`ae292b469ea0a9a95f38405eeccbf7b851f7988e1a84f4b0b6863bf12b46c173`),
all 65 members. The fresh package's 212 input / 11 output binding matched
the referenced R44 commit.

The R45 candidate adds five dynamic example members. Its local canonical tar
(2,473,970 bytes, SHA-256
`797f863a6fd247bcf87568dff37bbf10108d5d6e449060b1e1bd975dc88ca66f`)
has 70 members and a 213 input / 11 output build binding. The six recipes
also passed on that exact offline-installed package, with all 70 member
hashes identical before and after. The recipe runner deliberately pins the
current 70-member inventory; update that count only with a verified change
to the packed package inventory. The existing npm consumer gate runs the
six original recipes and eight later follow-ons on the same isolated installed
package and exact report before writing the final report, without repacking
or reinstalling. The R44 and R45 receipts establish the original six only.
Each follow-on has a separate installed-package receipt; the current
integrated fresh gate must verify all of them on the new canonical package
rather than rely on historical receipts.

Browser checks independently compare every
displayed code byte, actual clipboard contents and native downloads (even
without JavaScript) with these same canonical snippet files on desktop and
mobile. The model clip lesson additionally verifies the native fixture
download, original bytes, local command and accessible controls without a
preemptive network request. They also check method/topic search,
shareable state, no-JavaScript disclosure, keyboard navigation, reduced motion
and a separate injected clipboard-denial scenario. These controls do not
measure GPU performance, cross-device pixel parity, or full API coverage.
