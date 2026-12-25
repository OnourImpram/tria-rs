# R36 test-only: CSS content-box ray and pixel queries

Status: **test-only pinned baseline, no actual R36 browser or correction run**. This witness
targets the existing public coordinate contract, not a new rendering feature. The runner is bound
to independently audited final R35 source/package evidence. Do not derive expected pins from the
runtime report or a candidate's package bytes.

Final R35 candidate `8ddb7fa709a0bbf0122143e6a5ab8f1b3995a54b`, tree
`63c88f31b2bdd3512353b1bf6251c839c90cd92e`. Fresh successful run 51667174298/job
159710371133, artifact 17801893627 (4,872,600 bytes, SHA-256
`a0e8db3228bf7ef3ea221a9efa83b741f6a99234112d98d12534adfc336853db`), npm 65
members, 2,417,726 bytes, SHA-256 `3ea3fd123000b83b670d0c7d937e215ef593d95be9a2deb8e1a13b8d0543747a`.
The source engine bytes are unchanged from the joined commit below.

## Source-backed hypothesis

Current joined R35 source: `a33a6c9db66edbfacb0b170a12b2d2a06b3ab32a`, tree
`551e286c78712466cd5bc885eec445d7d05cc2ed`. Exact `packages/tria-web/src/engine.ts` is blob
`3e3dce26cdabf2c98616b99c2d5f209b436b22d1`, 66,807 bytes, SHA-256
`8d294be51c283e74e4ee82d644341bd12c4125260ddfddbdf56d35c4e2371592`.
It retains the exact R34 RayAt/pickPixel source behavior:

- Camera.rayAt lines 152–165 advertises continuous top-left physical pixels or CSS
  **content-box** offsets, and null for a no-size element. Its element branch uses
  `element.clientWidth` and `element.clientHeight`.
- EngineBase.pickPixel lines 1727–1753 advertises CSS **content-box** offsets, floors
  after conversion to physical pixels and returns null outside. It also bounds/scales by these
  padding-inclusive client dimensions.
- Both methods already validate finite input; existing Node tests use structural client-size
  objects. That does not prove real CSS layout. `clientWidth/Height` include padding.

For an actual canvas with `64×48` CSS content and `128×96` physical pixels, 16px left/right
and 24px top/bottom padding produce `96×96` client dimensions. Input content center
`(32,24)` should map to physical `(64,48)` and NDC `(0,0)`; the current math instead maps
to physical pixel `(42,24)` and NDC `(-1/3,+1/2)`. True right-edge `x=64` is outside
the content box; current math accepts it and selects `(85,24)`. A collapsed canvas with
zero CSS content width but the same padding has positive `32×96` client dimensions;
`(0,24)` may produce a ray and pick when no drawable content width exists.

These are mathematical source predictions, **not measured red**. The test below independently
proves whether they occur on the actual package before any production change. The exact absence
of legacy API tests here is intentional. Do not change `pickAt`, `toScreen`, orbit, DOM event
coordinate conventions, CSS transforms, scrolling, fractional dimensions, or general element
layout policy in this tranche. A supplied content offset is not automatically `PointerEvent.offsetX`
(which is padding-edge relative); the fixture supplies content coordinates directly.

## Actual two-entry CPU/DOM witness

The test uses a single independently audited installed `@tria-rs/web` package, no product
compilation. Run one genuine Chromium browser with two separate browser contexts and pages to
load the exact base entry and the assets-enabled entry. Both call the CPU renderer only. No GPU
renderer/adapter, worker, cross-browser, performance, physical-device, or event-gesture claim.

The test-only files are:

- `scripts/r36-css-content-box-fixture.mjs` (actual DOM setup and SDK calls).
- `scripts/verify-css-content-box-queries.cjs` (exact package witness, HTTP server, raw guards,
  exit classification and pure target guard self-test).

Final pins cover the exact final R35 candidate, fresh producing run/job/artifact, archive and npm
SHA, exact npm report SHA, inventory count, binding SHA/input digest and counts, engine emitted JS,
both raw WASMs. The outer authorized helper will download only that exact prior fresh artifact,
validate its full archive and install its exact npm tar. The runner checks every installed member
against the pinned report and rechecks after both browser cases; the same source and emitted
identities, package exports, raw binding outputs and intended module request must match.

Command after final pins and approved helper setup:

```sh
node scripts/verify-css-content-box-queries.cjs --self-test
TRIA_R36_PACKAGE_DIR="$VERIFIED_PACKAGE" \
TRIA_R36_PACKAGE_REPORT="$AUDITED_NPM_REPORT" \
TRIA_R36_CONTENT_BOX_EVIDENCE_DIR="$EVIDENCE/css-content-box" \
node scripts/verify-css-content-box-queries.cjs
```

The first command is only synthetic target-classification logic (2 positives and 6 failure controls).
It does not initialize Tria or Chromium. The second opens a genuine browser; evidence directory
must not already exist. The server is same-origin loopback, only the fixture and pinned package
modules are served. No external requests or browser interception. Actual per-entry request lists
account for the intended generated WASM and no other module's WASM; favicon timing is the sole
excluded incidental request.

## Exact independent geometry, raw image and layout guards

Set fixed camera [0,0,4] looking at [0,0,0], +Y up, fovY π/3, near .1, far 10; physical viewport
128×96; opaque black clear, linear tone map. Three unlit opaque ordinary triangles share one
triangle geometry, with red, green and blue individual materials. Red is centered at world origin.
Green is centered at the analytic perspective-plane intersection of physical pixel center
(85.5,24.5), blue at (0.5,24.5), with the latter crossing the left viewport boundary. The analytic
placement uses only the known FOV/aspect/distance, not SDK ray or CSS picking. The independent
guard checks numeric positions against the analytic formula and actual world-matrix translations
against their f32 representations. Require actual
direct native `pickPixel` hits at (64,48) red, (85,24) green and (0,24) blue with distinct exact
engine node IDs, triangle primitive and finite hit geometry; direct (42,24) must miss. Require
actual raw CPU image at those points exactly red, green, blue and black respectively, black corner,
full-alpha and nonblank frame. This makes the wrong right-edge and zero-content selections
**nonvacuous**, not merely a mistaken call that happens to return the same null.

Every real HTML canvas has the actual physical 128×96 image placed by native 2D ImageData
from that independently rendered CPU buffer. No SDK rendering is used for the layout copy.
Read each full canvas RGBA and verify exact equality to the direct reference. Require connected
actual HTMLCanvasElement, actual computed dimensions, border 3px and no CSS transform:

| layout | declared sizing | width × height | padding | actual client | actual border box |
|---|---|---|---|---|---|
| plain | content-box | 64×48 | 0 | 64×48 | 70×54 |
| padded | content-box | 64×48 | 24px vertical, 16px horizontal | 96×96 | 102×102 |
| borderBox | border-box | 102×102 | same | 96×96 | 102×102 |
| zeroContent | content-box | 0×48 | same | 32×96 | 38×102 |
| zeroPlain | content-box | 0×48 | 0 | 0×48 | 6×54 |

Both padded layouts have the same true 64×48 content. The zero layouts demonstrate that
a real physical canvas can have zero displayed content width. The runner requires exact actual
client/offset/rect/computed widths, heights and padding before measuring the gap.

Independent direct NDC query `camera.ray(0,0)` must equal direct physical `rayAt(64,48)`;
the actual predicted old-ray values use independent direct NDC inputs, not the target CSS helper:
`camera.ray(32/96*2-1,1-24/96*2)`, `camera.ray(-1,1-24/96*2)`. Both finite unit rays differ
from center. The plain CSS center ray and full pixel hit equal the direct values, plain right-edge
and direct physical outside are null, plain outside continuous ray equals the direct NDC outside
ray; all actual zeroPlain queries are null. All layouts reject negative X and bottom-outside
pixel coordinates. No scene changes, camera changes, viewport changes or implicit frames during
the queries: actual scene IDs, world matrices, camera/up, canonical scene JSON, node count and
frame count remain exact; one explicit rerender advances by exactly one and full RGBA is unchanged.

For each module independently, all three measured target guards must simultaneously be old
behavior or simultaneously correct behavior:

| target | strict predicted old behavior | strict documented behavior |
|---|---|---|
| padded center + right edge | old padded NDC ray, center null, right equals exact direct green hit | direct center ray/full red hit, right null |
| equivalent borderBox | identical old guarded values | identical correct values |
| zeroContent at (0,24) | old zero NDC ray and exact direct blue hit | ray null and pick null |

The runner serializes the complete direct and CSS query objects, not just flags. Strict old
classification requires all direct controls and both real padded/zero layout cases plus exact old
rays/picks in **both** public modules. Strict no-gap requires all controls and all six target
outcomes correct. A mixed result, unsupported browser, setup or generic failure is inconclusive.

- `OBSERVED_CONTENT_BOX_QUERY_MISMATCH`, original exit 1: guarded measured red only.
- `CONTENT_BOX_QUERIES_SUPPORTED`, original exit 0: actual no-gap/desired behavior only.
- `INCONCLUSIVE`, original exit 2: any failed prerequisite, mixed case, or cleanup error.

Retain original exits and full evidence. Successful complete run writes `report.json`, two
case JSONs, and 14 raw RGBA files (before, after and five actual canvas copies per entry, each
49,152 bytes). The pure exported `validateCase` replays all raw/geometry/layout classifications
without executing a browser or Tria. The separate independent archive parser is supplied to the
authorized helper, reads actual case JSON and all 14 raw images, independently reconstructs
the geometry/analytic direct NDC rays, full image, layout, request, scene and target guards, and
verifies exact original status/exit. Its CLI is
`python3 <guard.py> <raw-dir> <original-exit-file> <original-log-file> <receipt-json>`.
Parser exit 0 means valid guarded classification (red or green), not necessarily target pass.
Its pure self-test has 2 target positives/6 negatives, 2 join positives/2 negatives and
one RGBA positive/3 negatives. No fixture expectation changes to force red or green.

## Future bounded correction if actual guarded red and root approves

A shared CSS content-size helper for the two explicitly content-box methods only. Use real
element's owner-document realm computed style to subtract padding from client dimensions, while
preserving existing structural size fallback for Node/mock tests and zero-size/null behavior.
Ordinary integer-sized content and border-box layouts are in scope. Do not promise universal
fractional/transform/scroll behavior, alter legacy pickAt/toScreen semantics, or change native
render/pick/ray algorithms. Re-run exact unchanged fixture and independent raw guard against the
later correction, then final fresh integrated package. No production work is authorized by this
draft itself.
