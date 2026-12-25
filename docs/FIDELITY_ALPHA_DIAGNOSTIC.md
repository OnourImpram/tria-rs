# Alpha Blend Mode Test: readiness for render-fidelity comparison

**Scope:** a test-only local CPU diagnostic and source-format oracle. No
Tria render of this official asset, new renderer submission, HDR-equivalent
image, conformance certification or speed comparison has been produced.
The combined R30 bound source candidate is
`8a15dc8e8f639b41ebd7b7a6259104af2d0b24c9`; its release gates are pending
at preparation. Earlier scoped R30 PLY and R29 GLB bridge evidence is
separate.

## Official pins and attribution

The [Khronos contribution page](https://github.khronos.org/glTF-Render-Fidelity/contribute)
directs new-renderer work to
[glTF-Render-Fidelity-Generator](https://github.com/KhronosGroup/glTF-Render-Fidelity-Generator).
Its [FAQ](https://github.khronos.org/glTF-Render-Fidelity/faq) describes
a comparison, not a best-renderer ranking. The live site uses generator
commit `21b24a12c7299790993a1afe1ec1a069b91faa61`, whose sample
submodule is pinned at `e124e8d8d7330a5372bc2b4d00d39a4a9d7997ea`.

- Asset: [Alpha Blend Mode Test, Ed Mackey, © 2018 Analytical Graphics, Inc.](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/e124e8d8d7330a5372bc2b4d00d39a4a9d7997ea/Models/AlphaBlendModeTest/README.md),
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/legalcode).
  [Exact sample file](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/e124e8d8d7330a5372bc2b4d00d39a4a9d7997ea/Models/AlphaBlendModeTest/glTF-Binary/AlphaBlendModeTest.glb),
  2,978,812 bytes, SHA256
  `37c3577d143071b42dd46e9d942b157837eb25c6340112171d7faecaa987b14e`,
  Git blob `f2483d76fa9c97af61a1c2c5b4f7ce548afcf60b`.
  Keep attribution, source/license link and identify diagnostic changes
  when sharing output. No model/texture binary is copied into this proposal.
- Exact [generator configuration](https://github.com/KhronosGroup/glTF-Render-Fidelity-Generator/blob/21b24a12c7299790993a1afe1ec1a069b91faa61/test/config.json)
  and [defaults](https://github.com/KhronosGroup/glTF-Render-Fidelity-Generator/blob/21b24a12c7299790993a1afe1ec1a069b91faa61/src/config-reader.ts):
  `khronos-AlphaBlendModeTest`, CSS1024×512, devicePixelRatio2,
  physical2048×1024, target[0,1.1,0], orbit theta0°/phi90°/radius6,
  vertical FOV45°, eye[0,1.1,6], no skybox, default
  `environments/lightroom_14b.hdr`. Near .012/far12 in the diagnostic
  follow the pinned Three adapter radius heuristic for this scene.
- Actual upstream capture uses transparent background and encodes lossless
  WebP. Tone maps differ by renderer; the
  [Three adapter](https://github.com/KhronosGroup/glTF-Render-Fidelity-Generator/blob/21b24a12c7299790993a1afe1ec1a069b91faa61/src/components/renderers/three-viewer.ts)
  uses HDR-derived PMREM and ACES Filmic, while the
  [Sample Viewer adapter](https://github.com/KhronosGroup/glTF-Render-Fidelity-Generator/blob/21b24a12c7299790993a1afe1ec1a069b91faa61/src/components/renderers/gltf-sample-viewer.ts)
  uses ACES Hill exposure boost. Current Tria Web exposes procedural
  studio IBL, not caller-supplied HDR. Native `decode_hdr` and
  `IblData::from_equirectangular_hdr` exist, but a Web HDR input
  and transparent GPU capture need further implementation/verification.
  Current Tria diagnostic therefore uses procedural studio intensity1,
  its own ACES/exposure1, explicit transparent clear and CPU output.
  This is deliberately **not** an official comparison image.
  The upstream HDR's independent redistribution license was not
  separately established; no environment or reference render is
  redistributed here.

## Actual independent structural/texture checks

The exact licensed GLB was read in memory for a source audit. Independent
byte hashing and wire parsing verified JSON 12,148 B, BIN 2,966,636 B;
49 views/45 accessors, 9 nodes/meshes, 6 lit PBR materials, 137 vertices,
183 indices (61 triangles), one embedded buffer, no external resources
or required extensions. Three JPEG maps are 2048², one alpha-label
PNG is 1024² RGBA8. RGBA8 texels of the four images total 52 MiB;
56 MiB is the inferred native logical stage sampling-view budget with
separate opaque/alpha-preserving views, not an observed runtime allocation.
The diagnostic's input bound is 4 MiB and exact byte count/hash are
verified before importing Tria. Texture/view/storage caps are not a
total process or framebuffer/GPU memory cap.

The alpha-label PNG (58,424 B) was independently decoded using bounded
Node zlib, chunk CRCs and PNG filter reconstruction. Actual decoded RGBA
SHA256:
`f472d6ed8de13d4b9b6a147aadcb0e218b7077169397da773eece5ed6fb56758`.
The embedded PNG SHA256 is
`19c705f7e207384ca1ab01e0665601c051ca33c5848c03ce4fffad625b416b53`.
The exact diagnostic PNG decoder also reproduced the same digest/probes.
Source texture at UV u=.4, v=.2/.4/.6/.8 has alphas 29/95/161/227
(actual); ±1 in 7×7 neighborhoods. At v=.2 and .8 RGB [223,229,71]
is stable in that neighborhood despite the different alphas.

The test-only auxiliary coverage predictions with isolated cards,
transparent background, fixed camera and no bed behind:

| Node | Alpha mode or cutoff | Expected output alpha, four probes |
|---|---|---|
| TestOpaque | OPAQUE | 255,255,255,255 |
| TestBlend | BLEND | 29,95,161,227 (sampling tolerance ±4) |
| TestCutoff25 | MASK .25 | 0,255,255,255 |
| TestCutoffDefault | MASK implicit .5 | 0,0,255,255 |
| TestCutoff75 | MASK .75 | 0,0,0,255 |

Unlit opaque RGB check at v=.2/.8 expects [223,229,71,255] ±2 RGB,
not premultiplied hidden color. These are **source-derived, not
observed Tria pixels**. The original full model separately tests the
visible green checks, blend ramp and distinct cutoff levels; the
author documents a thin-border mipmap exception. Do not turn this
diagnostic into an official PBR comparison claim.

## Local test recipe (no automatic fetching)

[`scripts/fidelity/alpha-blend-mode-cpu.mjs`](../scripts/fidelity/alpha-blend-mode-cpu.mjs)
contains test-only wire/PNG checks, a pure synthetic self-test and a
future installed CPU diagnostic. Exact script SHA256
`ab4522dd8eac6f2a88fe5e5068d7eecbf78626ad754a5b5c012b92afaf7dcf74`.
Actual pure self-test: **15/15 passed** using existing Node24.24.0
with the script source evaluated directly and no Tria module loaded.
Negative controls include wrong pin/size, broken GLB/chunk/view/external
resource, PNG CRC/truncation/inflate/filter cases, plus hidden RGB,
alpha and camera geometry. No hosted build or actual rendered result.

After the materialized source is available:

```sh
node scripts/fidelity/alpha-blend-mode-cpu.mjs --self-test
node scripts/fidelity/alpha-blend-mode-cpu.mjs --inspect-only /absolute/path/to/pinned/AlphaBlendModeTest.glb
```

After release gates and the owner's actual-test authorization, obtain
the exact licensed file locally and install the verified local Tria
tarball in a fresh consumer. Copy the script into that consumer and run:

```sh
node alpha-blend-mode-cpu.mjs /absolute/path/to/pinned/AlphaBlendModeTest.glb new-diagnostic-output
```

This uses `@tria-rs/web/gpu` and the matching WASM, yet calls CPU
rendering only. Expected new-directory outputs after all checks:
`tria-studio-cpu.png` (unmodified model under Tria studio lighting),
`tria-opaque-unlit-control.png` (modified isolated diagnostic), both
2048×1024, and `receipt.json` (source/wasm hashes, attribution,
actual backend, camera, scene/material metadata, alpha/RGB probe
results, image/raw-RGBA hashes and stated lighting mismatch).
No input downloads, model binaries, official golden, workflow or
submission are introduced by this source.

## Later upstream work

After actual local diagnostic results are reviewed, implement/verify
bounded caller-supplied HDR Web IBL and real transparent screenshot
capture with a completed GPU frame. The pinned generator requires
Node >=26/npm >=12, Git LFS/submodules and renderer tooling; do not
treat existing Node24 proof as upstream execution.

A later independently authored adapter would add `tria` to
`test/config.json`, a test renderer HTML page/harness entry,
build bundle and CLI renderer choices. Apply resolved scenario camera,
physical size, actual environment, transparent backdrop and explicit
tone mapping; signal model-ready only after real render/presentation
fence, model-error on failure. Record actual backend, explicitly
exclude unimplemented scenarios, no blank fallback screenshots.
Only after those steps would the pinned generator's
`npm run render-goldens -- --renderer=tria --scenario=khronos-AlphaBlendModeTest`
and `npm run test -- --renderer=tria --scenario=khronos-AlphaBlendModeTest`
be relevant. Its same-renderer regression threshold is not an official
glTF conformance verdict. The
[contributor agreement and AI-assisted review](https://github.com/KhronosGroup/glTF-Render-Fidelity-Generator/blob/21b24a12c7299790993a1afe1ec1a069b91faa61/CONTRIBUTING.md)
require owner review and separate authorization. No CLA, PR or other
external contact was undertaken.
