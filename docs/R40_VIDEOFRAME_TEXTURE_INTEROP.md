# R40 direct WebCodecs VideoFrame texture interoperability diagnostic

This is a **test-only** additive API investigation, not a claim that direct
WebCodecs frames were explicitly promised in prior documentation. The earlier
SDK described video images generally and supported HTMLVideoElement's current
frame. Its public ImageSource union does not include VideoFrame, and its
image-size helper has no display-dimensions branch. A genuine direct frame
could therefore be rejected before native texture admission. No product
change, actual runtime outcome, compiler result, or performance improvement
is claimed by adding these tests.

## Exact baseline and separate scopes

- Final R39 bound candidate: `1f5a977e8ba2483683a30eb0477fcaf36140da16`,
  tree `66008101d278b87d60c81bd4cd431864d75f2cb4`.
- Actual prior fresh producer: run 51703811442, job 159831301524, artifact
  17816762699. Original archive 4,969,057 bytes, SHA-256
  `59a7960afd5a57898a195c2312485d2008894ef3150b674ffab524e273b8ab9d`.
- Prior actual npm archive: 2,426,951 bytes, SHA-256
  `9ad289284523729e57b30fb07013977c1c0d55e1a532ce80170411d36e75b7e7`,
  exactly 65 files. Report SHA-256
  `b2eb234194b975df7cbbc8670175408045f4b5dd3dff0e6605d1692e0e755655`.
  Actual 208/11 binding, exact two modules; no new Tria build for baseline.
- Source anchors: `src/images.ts` Git blob
  `8bdfbd8c2221a47d8bac744d15f50b6eab0e02e1`, sizeOf branches current
  `videoWidth`, `naturalWidth`, or `width`, and then readPixels validates
  dimensions before scratch/native. `src/types.ts` blob
  `bccc6bd6b011e13f48655e0a6fc29bfa6512ea6c`, ImageSource union.
- [WebCodecs](https://www.w3.org/TR/webcodecs/) and
  [HTML Canvas](https://html.spec.whatwg.org/multipage/canvas.html) provide
  the normative platform image-source oracle. Actual pinned browser support
  and implementation behavior must still be observed.

The outer runner should independently verify the original archive and its
complete member manifest, offline install this exact package into one fresh
ES-module consumer, pin Playwright and TypeScript 6.0.2, and give both lanes
that same installed tree and its exact npm report. The embedded package verifier
checks the 65 members, source blobs and full binding outputs before and after
each lane. No source imports, artifact substitution or product rebuild.

## Genuine browser target

Four separate Chromium pages, each with an actual requested installed entry:
window CPU, window asset-capable CPU path, dedicated module worker CPU, and
dedicated module worker asset-capable CPU path. No renderer fallback, WebGPU
renderer, physical-device claim, video decoder, encoder, external asset,
network media, or transfer/zero-copy claim.

Each context must expose the genuine platform VideoFrame and 2D APIs. The
fixture establishes independent native drawImage and opaque nonuniform actual
source readback. One direct frame has ordinary 2×2 display dimensions. The
other has actual coded 4×2, cropped visible 2×2 and display 6×2, verified
metadata. The SDK actual texture size, unlit nearest full CPU render, four
pick samples and retained node/material must match independently populated
PixelSource references for the matching display geometry. Existing
OffscreenCanvas and PixelSource create/update controls are actual; both
window lanes also use a genuine HTMLVideoElement playing a stable self-authored
canvas stream. The video's intrinsic media size differs from its DOM size,
and its genuine direct reference is separately drawn. No media download or
audio. Caller-owned frames remain drawable after every attempt and the fixture
closes them exactly once in cleanup.

The live raw texture spies only count and forward real calls on valid live
engines. The old direct-frame-error path must reach exactly the existing
pre-native unsupported image-size message, with no actual raw attempt;
the fixture then creates an explicit healthy PixelSource fallback (not a
substitute target success) and independently attempts the direct update.
The successful direct-create/update path must use the genuine caller frame,
retain the same texture ID when updating, and match the independent render.
For the rejected direct create and update, prior render and scene/pick/texture
state must remain exact, and next valid texture IDs must show no allocation.
A genuine caller-closed frame must fail a direct native draw and both SDK
create and update must reject before native admission without changing the
previous texture. Cleanup/unsupported API/partial setup are inconclusive.

The independent guard reads all local request and raw files, rehashes exact
bytes and reconstructs reference equality/scene unchanged and no-native
conditions. Four complete lanes imply 66 RGBA files and 46 scene exports.
Actual old predicted classification is `confirmed_guarded_red` with eight
specific create/update failures across four lanes, all positive and closed
controls green; original exit 1. Actual corrected classification is
`no_gap_observed`, eight exact target successes, original exit 0. Any
mixed/partial/unrelated result, or missing genuine native capability, is
inconclusive and cannot pass the guard.

## Strict installed declarations (separate compile-only lane)

Use both strict Bundler and NodeNext, TypeScript 6.0.2, noEmit,
skipLibCheck false and no source resolver escapes, with actual traces to
the audited two dist declarations. Each mode has three explicit programs:

1. Existing HTMLVideoElement, OffscreenCanvas, ImageBitmap and ImageData
   inputs, both SDK create/update APIs; the ambient DOM VideoFrame also
   passes to genuine CanvasRenderingContext2D.drawImage in the type-only
   program. Zero diagnostics.
2. Direct caller-owned VideoFrame, four calls (create/update with each SDK
   entry) at exact pinned lines. Old predicted four TS2345 diagnostics
   specifically VideoFrame versus ImageSource; corrected zero diagnostics.
3. Invalid dimensions-only object, four precise TS2345 diagnostics,
   unchanged by the additive feature.

No application runtime executes in this type lane. Both modes must exhibit
the same exact target classification; compiler configuration, stdout/stderr,
source and all actual resolution rows are preserved. Compiler unavailable,
unexpected diagnostics, mixed or missing controls are inconclusive.

## Commands (inside an authorized exact prior-package helper)

Browser evidence uses a new nonexistent directory; type evidence also needs
a clean consumer project and compiler path with the exact installed package.
The runner writes original exits separately; do not lose the exit in a pipe.

```sh
# TRIA_PACKAGE_DIR = real offline-installed node_modules/@tria-rs/web
# TRIA_R40_PACKAGE_REPORT = exact report extracted from prior actual archive
# TRIA_R40_VIDEOFRAME_EVIDENCE_DIR = new browser evidence directory
# TRIA_R40_TYPE_PROJECT = same offline consumer, package.json type: module
# TRIA_R40_TSC = pinned TypeScript compiler entry file
# TRIA_R40_TYPE_EVIDENCE_DIR = new type evidence directory
set +e
node scripts/verify-videoframe-textures.cjs > browser.log 2>&1
browser_rc=$?
node scripts/verify-videoframe-types.cjs > types.log 2>&1
types_rc=$?
set -e
printf '%s\n' "$browser_rc" > browser.exit
printf '%s\n' "$types_rc" > types.exit
python3 -B scripts/verify-r40-videoframe-receipt.py browser \
  "$TRIA_R40_VIDEOFRAME_EVIDENCE_DIR" browser.log browser.exit \
  "$TRIA_R40_PACKAGE_REPORT" browser.receipt.json
python3 -B scripts/verify-r40-videoframe-receipt.py types \
  "$TRIA_R40_TYPE_EVIDENCE_DIR" types.log types.exit \
  "$TRIA_R40_PACKAGE_REPORT" types.receipt.json
```

The guard's independent validation exit 0 means a complete and specifically
classified actual witness (red or green), not that the target passed. Report
the actual original exit and classification. Its synthetic self-test checks
classifier branches only; pure tests are never product evidence. Any later
corrected reference adaptation must establish the exact fresh or causal
package provenance, preserve all non-reference test/guard behavior, and
rerun actual browser and compiler tests.

## Candidate boundary after actual decision

If root accepts the observed target gap, narrowly add VideoFrame to
ImageSource and select its displayed extent after the existing video/image/
canvas branches. Maintain dimension caps, scratch draw and cleanup, and
caller ownership; use genuine platform argument recognition rather than
blind duck typing. No broader CanvasImageSource union, raw ABI change,
direct GPU residency or performance promise.
