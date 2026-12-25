# R41 test-first: Web SDK local triangle outlines

This is a proposed additive Web SDK capability, not a regression of an
earlier working method. At accepted R40 source
`f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9` (tree
`aebc9276aad0ab4cf0e75bda904a1238936015f0`), the existing
`MaterialOptions.line` JSDoc mentions `geometries.edges()`. The Web
`Geometries` class and raw WASM geometry facade do not expose it. The
native `MeshData::edges(angle)` implementation already exists.

## Proposed bounded contract

`engine.geometries.edges(geometryId, angleRadians = 0.02): GeometryId`
would derive a new, independent line geometry from a live, stored local
triangle mesh. The angle is a finite number in [0, pi], in radians. Validate
the input ID and angle before narrowing to native integer/float parameters;
a retired ID or non-triangle geometry is rejected. Use the existing native
algorithm, including open boundaries, positional edge matching, sharp
adjacent faces and nonmanifold handling. A result with no edges is a valid
empty geometry, with zero vertices/indices and null bounds. At a coplanar
quad's diagonal, positive angles exclude it; the exact zero control uses
axis-aligned faces with normal dot product exactly one. The threshold
tests deliberately avoid equality near a floating-point crease.

The source may be instanced or transformed; this is **not** a world-space,
currently skinned/morphed, live-linked or deformed outline guarantee.
Source updates/removal and derived-resource ownership are independent.
Line materials, pickPixel coverage, and geometry removal remain the
existing APIs. No wireframe, hull, raycast, render-backend, scene schema,
or vertex-stream redesign is part of this proposal.

## Deterministic acceptance fixture

Self-authored indexed quad, 64×64 viewport, fixed perspective camera,
linear tone map, opaque black clear and red unlit four-pixel line. Two
separate CPU modules (base and asset-capable; **not** hardware GPU rendering).
Manual border, border+diagonal, and filled triangle controls are genuinely
constructed using existing public methods. Analytic border samples at
(32,45), (45,32), (32,18), (18,32), blank center/corner, geometric
`flatTriangle` picks and actual full RGBA are checked. A separately
translated source instance demonstrates local bounds vs actual world bounds.
Before any missing-method verdict the same engine draws an unchanged,
visible prior outline. The expected original method absence is the actual
`typeof === "undefined"` and direct initial call
`TypeError: g.edges is not a function`, with scene/telemetry, same pixels,
source geometry and next geometry ID unchanged.

When implemented, the same fixture exercises derived 8/8 quad counts and
full same-entry exact RGBA against the independently authored reference;
a 90-degree folded pair (10/10 indices/vertices at .5 radians and 8/8 at 2),
unit cube (24/24 at .02), empty cube outline at pi, local/source bounds,
numeric exact-ID validation and wrong-topology/angle rejection, failure
atomicity and next ID, source update/removal, and independent derived removal
while used and after unlinking. No synthetic/mock engine, stale native
pointer, external asset or network is part of this test.

The independent receipt parser decodes every raw RGBA witness, recomputes
each digest, sample pixels and coverage; it requires both real manual
controls, all exact tests, process exit, intended assertion, complete TAP
counts, and either both exact additive absence or both full target passes.
Any setup, rendering/geometry mismatch, mixed case, skipped test,
unexpected diagnostic or incomplete receipt is inconclusive.

## Exact run protocol (root-owned later)

Use the actual accepted R40 Web npm artifact
`e743e641a575b38215aba157d3c839aae2cd02f7ff0be4ac03a9d827f9bc7727`,
65 exact members, offline installation into a fresh ESM consumer with
all package members verified before and after. This fixture does not
replace the external provider, archive, package and WASM binding audits.

Source run after an actual fresh build:

```sh
cd packages/tria-web
node --test --test-reporter=tap test/r41-geometry-edges.test.mjs
```

Installed run from consumer root, using only four literal substitutions
in an isolated copy of the exact original fixture (verify inverse bytes):

- `"../src/index.ts"` → `"@tria-rs/web"`;
- `"../src/gpu.ts"` → `"@tria-rs/web/gpu"`;
- `new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)` →
  `new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))`;
- `new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)` →
  `new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))`.

Run `node --test --test-reporter=tap <installed-fixture>`; capture the
original log and native process exit separately. The receipt verifier is
`python3 -B scripts/verify-r41-geometry-edges.py runtime LOG EXIT_FILE RECEIPT`.
Its process exit 0 means the classification is valid and interpretable,
**not** that the product passed. Require intended baseline
`confirmed_guarded_red`, original exit 1, 4 tests, 2 control passes and
2 target failures, or corrected `no_gap_observed`, original exit 0, 4/4.
Never treat an arbitrary nonzero process exit as a valid red.

The same script `run-types PROJECT /exact/typescript/lib/tsc.js EVIDENCE_DIR`
compiles six exact ESM consumer fixtures with strict TypeScript 6.0.2,
Bundler/NodeNext resolutions, skipLibCheck false, noEmit true. Each mode
has an existing API positive, four proposed direct calls typed as
GeometryId, and independent negative wrong-ID/angle-type calls. Baseline
expects target TS2339 on the four specific `edges` sites per mode; corrected
expects target exit0 and the exact TS2345 string→number negative controls.
Both modes independently resolve exactly to each actual installed public
entrypoint. Capture original type runner exit and re-evaluate all source,
config, diagnostic, traceResolution and exit bytes with
`python3 -B scripts/verify-r41-geometry-edges.py types EVIDENCE_DIR EXIT_FILE RECEIPT`.
Baseline expected type-runner exit1; corrected exit0. In each mode original
compiler exit triplets expected [0,2,2] and [0,0,2], respectively.
No declaration assertion is inferred from runtime JavaScript.

**Status of this source-only test proposal:** locally checked JavaScript
syntax, Python syntax, four purely synthetic classifier branches and 19
negative guard controls. Actual SDK, WASM, npm installed execution and
TypeScript diagnostics have not been run for this round. No runtime
implementation, new raw ABI, package publication or workflow launch.
