# R27: resolve glTF sidecars from the final document URL

The published [glTF 2.0 specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html)
defines relative buffer and image URIs in relation to the current glTF
asset. [RFC 3986 §5.1.3](https://www.rfc-editor.org/rfc/rfc3986.html#section-5.1.3)
identifies the URI after redirects as the retrieval base. Loading a
versioned model through a redirecting CDN alias is an ordinary example.

## Actual defect

The original audit used emitted integrated Web SDK (Node 24.24.0;
GPU-capable module rendering through its CPU renderer) and a real local
HTTP server serving a valid triangle glTF and two relative sidecars,
`mesh.bin` and `pixel.png`. The final version has width one and a blue
one-texel map. One alias directory intentionally serves stale sidecars
of the same byte length: width two and a red map. All requests were
loopback; no external service or GPU was involved.

| Source | Actual old result | Sidecar requests |
|---|---|---|
| `/direct/model.gltf` | Width 1, center RGBA [0,0,255,255] | `/direct/mesh.bin`, `/direct/pixel.png` |
| `/alias/model.gltf` → `/release/v1/model.gltf` | 404; prior scene unchanged | Wrong `/alias/...` |
| `/stale/model.gltf` → same final file | **Success with wrong width 2 and red center [255,0,0,255]** | Wrong `/stale/...` |
| `/chain/start.gltf` → `/middle/next.gltf` → same final file | 404; prior scene unchanged | Wrong `/chain/...` |

The stale geometry is not the content referred to by the returned
document. This silent wrong-asset result is more consequential than
the clear 404. The old emitted models JS SHA-256 was
`d2298afcbfac3edd3438093c2e5dcb5cb1596e4c7f40ef7a1089ae91df32bc81`;
the fresh R26 module WASM SHA-256 was
`d983a5fd7c371f6a583aa889557a7f362e131e1bb6e4f01984e46588038adb5b`.
Exact R26 source verified the same path: the fetch helper discarded
response metadata and `Models.load` used the original caller URL for
every sidecar.

## Correction and reproducible regression

Preserve the successful Fetch Response in the internal status-checking
helper. Use its `url` as the base for the relative sidecars of a JSON
glTF document. Fall back to the requested URL only when the response
has no retrieval URL (for instance a synthetic Response in a test).
Continue to derive the default display name from the initial URL,
honor the caller's explicit name, detect embedded GLB by magic,
reject failed fetches before adopting the asset, and pass exact
source URI strings to the caller's `loadGltf` resolver. Other file
fetches still return bytes and use the same HTTP errors, credentials,
CORS, and cancellation behavior as before. The base is taken from
the actual Fetch Response, not arbitrary document metadata. This
does not add GLB sidecar support, change transport policies or
fetch additional arbitrary sources outside the existing URI logic.

```sh
node --test packages/tria-web/test/r27-model-redirects.test.mjs
```

Before the cloud workspace reset, the source fixture yielded five
intended red tests and four passing controls. After the TS-only
correction all nine passed: direct, missing redirect, stale redirect,
chained redirect, cross-port loopback origin, embedded GLB redirect,
caller resolver, failed final-sidecar state preservation, and mock
Response without URL. The corrected version requests real final
resources; width and center RGBA exactly match the direct reference.
The cross-port Node case checks URL resolution, **not browser CORS**.
Existing immutable fresh R26 WASM bindings were used without recompiling:
38/38 focused model/animation/ownership/cross-realm tests, 19/19 selected
texture/fetch and GPU-module lifecycle tests, no-emit TypeScript,
JS syntax and diff checks passed.

The cloud workspace was subsequently reset. The published R26 source
was restored as tree `a122bb8a7edd2b3ff41dac6cb967de644477a407`,
commit `05def4d7035620640fe47b5587e93b96335187ab`.
The original unmerged R27 commit IDs are not claimed to survive.
Exact source and regression code were reconstructed from retained
review records. Fresh WASM module SHA above matches the restored bytes;
`python3 scripts/web_sources.py` verifies 207 bound sources and 11
outputs. The post-recovery tests are recorded below.

## Original developer demonstration seed

The synthetic repository asset `crates/tria-assets/fixtures/ribbon.glb`
(2,664 bytes, SHA-256
`c142cc4b0112792ed5278516504d102ffe0d2b42089a681681bca1824c127cc0`)
contains the one-second skin/morph clip **Lift and billow**. The original
Node witness at 192×144 in the module CPU renderer used one rest-fit
camera and sampled t=0,0.5,1: Lift Y=0,0.5,1; bounds [2,1,0], [2,1.5,.5],
[2,2,1]; changed pixels 5512/6184/6625; Ribbon triangle 0/1/2 picks
at (43,72)/(87,57)/(112,40). The improved actual developer example
uses a fixed terminal-pose fit to avoid the detected top clipping; see
[ribbon first-use](r27_ribbon_first_use.md).

The original rest-fit RGBA SHA-256 hashes were:
`0f09d47ce2fb7257ea684863872ffceaa09aee2b9e3885b52a158816afc88976`,
`70eedf994bfa58bc1553f533048bf02a8e4c91980b6c9d4a4a3a57e2e4a91e7e`,
`6ddcaeeb7d1e6c0485c783159c0e9c1d880ba2230fafcb3492088c98761cd3de`.
The existing native example
`cargo run --release -p tria --example check_glb < crates/tria-assets/fixtures/ribbon.glb`
uses per-pose camera fits, so those pixel counts are not directly comparable.
No npm publication, GPU drawing or competitor performance claim is made.

## Post-reset re-verification

Restored exact R26 source and unchanged fresh WASM were used on Node
24.24.0. The recovered full Git blob IDs are
`24d4bb1d34069f2ffb227c3b4d766c45114bf15c` (`images.ts`),
`4957f214973e3e36c304b77930579cd6afcfdd7e` (`models.ts`),
`3dd6fe885da622bc05b6b91012630c640e1a2be4` (286-line test), matching
the retained original diff. Replaying the unmodified test on the
restored published baseline returned 4 pass / 5 fail, including the
stale width-2 instead of width-1 error, and after the exact patch 9/9.
All 38 model/animation/ownership/typed-boundary checks passed; all 52
texture/image scratch/GPU-module lifecycle JS checks passed. Pinned
TypeScript 6.0.2 no-emit check and diff checks passed. No native rebuild.
