# R32 explicit disposed-engine renderer guard

A renderer and an engine have independent owners. The R31 explicit renderer
method checked the renderer and module identity, then could pass the
disposed engine's raw wrapper to the raw renderer. The test replaces the
raw renderer factory with a JavaScript spy. It uses real WASM engine owners
and compares the retired wrapper only by identity. The spy stops any
attempt before native rendering; no stale native pointer was invoked.

Actual baseline run 51632110293 / job 159593706823, artifact 17786893300:
both simulated backend wrapper cases reached that spy (0/2 passing, each
expected zero stale entries, observed one; exit 1). All earlier fixture
controls ran through the terminal assertion, including independent live
engine rendering/pixels, renderer state, wrong-module rejection and one-time
cleanup. The original combined baseline ZIP is preserved once in the
integrated evidence under
`docs/evidence/r32-guarded-baselines/tria-r32-web-baseline.zip`;
this correction does not duplicate it.

The minimal correction is `0845ae25277f6b0d8f75dde366bbb71562d2585a`.
It reuses the existing internal engine lifetime check after the freed
renderer and wrong-module checks, before renderer state skipping or
entering the raw render try/catch. A disposed engine rejects without
affecting the renderer or independently live engines. No new public ABI,
native code, generated module or test changes.

Actual corrected run 51632837233 / job 159596131089 passed using the same
committed R31 WebAssembly modules (208 bound source files / 11 generated
outputs verified before and after), Node 24.22.3 and pinned TypeScript
6.0.2 strict typechecking. Both previously red fixtures passed, together
with all 58 unchanged relevant controls: 5 renderer loop, 2 disposed
splats, 14 asset transport and 37 GPU SDK tests. Total **60/60**, no failed,
skipped, cancelled or todo cases. The raw corrected artifact is original
provider ZIP 17787821016, 9,453 bytes, SHA-256
`a36cfbf0af9ad510d2ab513fcf174c9ebbf50a92c125e34c8422b9605858dd2d`;
all 25 manifest digests and exact 26 ZIP entries were independently
verified.

The fixture uses simulated raw GPU rendering and actual CPU-side WASM
engine controls. This is not real WebGPU or WebGL2 drawing, a browser test,
a stale-pointer crash or memory-leak measurement, or final integrated R32
release verification. The full new release must still pass its own gates.
