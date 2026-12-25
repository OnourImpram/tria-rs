# R46 sampler editing: test-first diagnostic

This is an additive capability proposal, not a claim that existing texture
updates violate their contract. The current Web SDK accepts wrapping/filter at
creation and changes pixel data with `textures.update()`, preserving options.
A decoded or imported texture does not expose its original pixel buffer or
internal UV selector to the caller. Editing its sampler is therefore useful
without re-decoding or rebinding all material slots.

The official released Three.js r188 [Texture class](https://github.com/mrdoob/three.js/blob/ef8cc6431ec0caea30aa9326dcf5d55d83f77391/src/textures/Texture.js)
exposes mutable wrapping and min/mag filtering, with a later update signal.
This proposal uses Tria's own existing three wrapping modes and one
nearest/linear filter. It does not claim the reference's broader sampler API.

Proposed public method: `engine.textures.setSampling(id, options): Textures`;
`TextureSamplingOptions` contains optional `wrapU`, `wrapV`, `filter` only.
Omitted/undefined options retain current settings. Invalid supplied values
(including null), stale IDs and disposed owners reject. A successful mutation
keeps the texture ID and existing references. It does not change color
interpretation or source UV selection. No whole-payload zero-copy or GPU
re-upload/performance promise is implied.

## Before any implementation

Run the exact self-contained JS source fixture against the already bound
modules using:

```sh
node --test --test-reporter=tap packages/tria-web/test/r46-texture-sampling.test.mjs
```

Both entry points are initialized with their actual WASM binary and render
on CPU. Three prior independent controls pass: both entries create nearest,
linear and distinguish all wrap pairs, and the asset entry imports a genuine
self-contained glTF texture with separate nearest/linear views. The seven
missing-capability tests must fail only at the precise assertion
`R46 public and raw texture sampling setters are required`, expected both
types to be `function`, actual both `undefined`. An unrelated fixture/runtime
failure is inconclusive. Every target test establishes existing pixel/pick
controls first. There is no stale actual native pointer call. The live-owner control also
covers a structural option getter that synchronously disposes the owner
during validation, using an intercepted raw method as a safe sentinel.

The two-axis wrapping oracle uses 2×2 RGBA texels R/B top and G/W bottom.
Nearest samples at U=1.25/2.25, V=.25 yield exact pairs R/R (repeat), B/R
(mirror), B/B (clamp). At V=1.25/2.25, U=.25 the pairs are R/R, G/R, G/G.
Analytic physical pixel positions come from a fixed fronto-parallel camera,
not SDK screen projection. Unlit sRGB at [.4,.25] yields red for nearest;
bilinear mix predicts 218/0/149/255 within two display codes. A freshly
created texture with the target sampler is the independent full-RGBA
control. Imported image fixture uses the original R35-generated small PNG.

For installed-package replay, only six literal import/WASM URL substitutions
from the source fixture may change. Reverse them and require byte equality.
Verify the exact package inventory before and after. Strict public installed
type fixture `r46-texture-sampling.types.ts` uses both entry points in Bundler
and NodeNext resolution, with strict/noEmit and skipLibCheck:false. Baseline
expected exactly two missing-export TS2305 and two missing-method TS2339
errors per mode, not extra diagnostics.

## After an authorized implementation

All ten public tests must pass on genuinely fresh WASM, with exact historical
prior-control RGBA hashes within the same verified fixture/profile. Verify
both source and installed routes, strict installed positive and negative
types, prior full SDK and package checks. Add the fixture to the canonical
packed consumer after correction; do not weaken existing gates.

The native private tests in `crates/tria-wasm/src/engine_tests.rs` use
the raw `set_texture_sampling(id, Option<String>, Option<String>,
Option<String>)` method. A missing method is an expected native compile
absence before implementation, not a runtime failure. Only actual corrected
native compilation/run establishes Arc identity, immutable RGBA sharing,
mip chain and CPU mip opt-in retention, hidden secondary UV, unchanged peer,
live material users, post-pixel-update sampling, and atomic no-op/rejection.
A supplemental test checks the retained complementary MR/AO alias and that
the hidden authored UV0 geometry guard still rejects incompatible resizing
after the sampler edit. Do not treat source inspection as native runtime proof.

No GPU draw is tested here. Before claiming GPU sampling mutation correctness,
run a separate genuine warm-device WebGPU and WebGL2 fixture with native
backend/fence evidence, same-device before/after/invalid/no-op/repeat frames,
and independently created desired-sampler references on each backend.
Keep the previous browser gates, compare fixed complete frames within
backend and appropriate analytic pixel tolerances; no cross-backend
whole-image equality or speed claim.
