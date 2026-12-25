# Comparative engineering scorecard — R43

**Baseline:** Tria.rs main `3793ab7149d50dbcf3ca07986e700577ff80d0aa`
(tree `1cc68b55fdf1850c744e3a3cfe5edd992e240ad9`), 25 December 2026.
The comparison target is **three.js r188**, npm `three@0.188.0`, not its
moving development branch. The annotated Git tag resolves to
`ef8cc6431ec0caea30aa9326dcf5d55d83f77391`. Official [home](https://threejs.org/),
[documentation](https://threejs.org/docs/), [examples](https://threejs.org/examples/),
[editor](https://threejs.org/editor/), and
[pinned source](https://github.com/mrdoob/three.js/tree/r188) were examined
as references. Independently developed Tria code is not a source port or
an API-compatible substitute.

## How progress is judged

Compare defined user tasks and equivalent output, not repository size alone.
For each capability record **supported**, **bounded/partial**, **not supported**,
or **not measured**, with the precise backend and test evidence. An unsupported
feature cannot be declared superior. A newly implemented feature is not proven
until a meaningful positive control and a tested boundary pass. A local
software adapter is not a physical GPU or device-compatibility claim.

| Dimension | R42 baseline | What a credible improvement must prove |
|---|---|---|
| Authoring and frame extraction | Independent Rust Stage/immutable Frame, native and CPU/WASM, typed resource handles, scene inspection, MCP. Three.js provides a mature JS scene graph and extensive extensions. | Public API examples, deterministic behavior for fixed inputs and stable lifetimes; no fabricated compatibility claim. |
| Browser rendering | GPU-capable WebAssembly/TS plus WebGPU/WebGL2, with genuine CPU backend. Three.js has mature WebGL/WebGPU and TSL. | Same camera, geometry, color, effects, target and sample count, pre/post pixel controls and actual configured device, no fallback leakage. |
| Native rendering | Rust wgpu on Vulkan/Metal/DX12 and headless CPU. Three.js official build targets browser renderers, with addon HTML/SVG routes. | Real platform runs plus physical adapters and mobile devices; distinguish compilation from runtime. |
| Materials and effects | PBR factors/maps, shadows, light clusters, post-processing and bounded material graph. Three.js has richer material maps, custom TSL/compute, general refraction and effects. | Independently authored test image/analytic oracle; unchanged legacy defaults and documented backend limits. |
| Assets | Bounded glTF/GLB, Draco triangle base, optional KTX2, OBJ/STL/PLY, native data-only SPZ v3. Three.js has a broader loader/exporter catalog. | Valid upstream/standard or self-authored fixtures, fallback behavior, malformed-input rejection, precise import/export losses. |
| Geometry, animation, picking | Pose-aware triangle picking, BVH, native physics, LOD; some line/sprite support. Three.js exposes richer filtering, attributes, controls, XR and addons. | Measurable editor/selection improvement and unchanged pose/tie/coverage behavior; public API tests. |
| Developer web workflow | Ten live Studio scenes, original renderer, examples and local package install path; Three.js has searchable examples, editor, categorized docs, huge ecosystem. Its [r188 example manifest](https://github.com/mrdoob/three.js/blob/r188/examples/files.json) lists 618 entries across 14 categories (manifest count, not independently executed); the [example index](https://github.com/mrdoob/three.js/blob/r188/examples/index.html) filters text/tags and restores query state. | Searchable accessible navigation, direct working examples, mobile/desktop keyboard and actual-render tests; no registry install claim until publication. |
| Performance | Earlier measured lanes are scoped (see [same-scene](SAME_SCENE.md)); 4,096-cube historical software pairing failed; no universal speed claim. | Pin official r188 package; exact identical workload, setup vs submission vs queue completion, full raw timings, pixel/adapter validation, clear non-comparability. |
| Reliability and release | R42 seven platform CI jobs, 28 actual native and 22 browser controls, 364 SDK and 98 installed checks, 9 cold offline gates; redesigned Pages live. | Preserve strict gates and actual artifact identity; separate source, distribution, and registry availability. |
| Ecosystem | Tria is a young project; Three.js has many integrations, examples, contributors, docs and community projects. | Usable docs, independent contributions/adoption, maintained releases and interoperability. Source line count or synthetic stars are not adoption. |

The detailed ["feature by feature" inventory](THREEJS_REFERENCE.md),
[release controls](RELEASE_VALIDATION.md), [asset contract](ASSETS.md)
and [architecture](ARCHITECTURE.md) define the underlying boundaries.

## R43 work in progress

These are **selected implementation targets**, not shipped features or verified
speed wins. Actual results must be recorded against the candidate and verified
before marking a row complete.

| Workstream | Target and acceptance gate |
|---|---|
| Renderer | Opt-in native CPU texture minification with trilinear mip sampling; use generated linear/sRGB mip data correctly, measure aliased checkerboard vs analytic reference and preserve default/nearest bytes. |
| Asset interoperability | Valid Draco-compressed base primitive with ordinary aligned glTF morph target deltas. Prove independent fixture, optional fallback, malformed limits and unchanged behavior; no unsupported compressed target stream claim. |
| Scene interaction | Filtered closest triangle picking on Frame and prepared FramePicker; prove foreground exclusion, depth/ties, transformed/posed geometry and unchanged existing path. |
| TypeScript SDK | Backwards-compatible NodeOptions for primitive insertion; actual both-module tests, parent and TRS behavior plus TS compilation, preserve existing tuple signature. |
| Reproducible benchmark | Separate local exact official `three@0.188.0` tarball lane using existing verified module input and strict comparison gates. Never silently substitute an older development build. |
| Pages and examples | Original searchable/filtered ten-scene gallery and practical interaction/learning guidance; preserve deep links, progressive enhancement, existing CPU and desktop/mobile tests. |

## Isolated R43 validation results (before integration)

The following controls were run on the individually changed sources. They are
not substitutes for verification of the final combined revision. Counts include
existing controls unless stated otherwise; ignored adapter-only tests are not
passes.

- **Renderer:** opt-in CPU mip surface sampling passed all 40 originally
  failing checkerboard witnesses with zero reference difference over 39,592
  covered pixels. Seven focused integration tests and one private derivative
  control passed, including fractional LOD, independent lower/upper levels,
  rectangular rotation discrimination, slot/UV2, NPOT, mask, and unchanged
  default/nearest controls. All-feature native debug passed 236 tests (five
  pre-existing ignored); targeted release and strict lint/format passed. See
  [native CPU mip profile](CPU_TEXTURE_MIP_SAMPLING.md). This opt-in profile
  does not imply complete GPU or Web material filter parity.
- **Assets:** the test-first default configuration rejected seven valid
  Draco-base/morph cases. Corrected native suites passed 111 (default), 104
  (no default features), and 120 (all features), including doctests; the
  minimal facade passed 29 tests. An ordinary decompressed GLB round-trip
  preserved the named morph target and animation keys and matched baked
  geometry/normal/UV at four sample times. No claim that Draco encodes morph deltas.
- **Picking:** four new tests, including 256 deterministic eligible-draw subsets,
  passed in debug and release. Each complete renderer profile passed 232 tests
  (five existing opt-in tests ignored), and related core suites passed 393
  (five ignored). The existing 1,391 physics marker lines matched the prior
  accepted evidence. The external scope is closest eligible geometric triangle,
  not all Raycaster object types, near/far controls, or alpha-aware pixel selection.
- **TypeScript:** the original two legacy placement controls passed while four
  targeted calls failed on the base. Corrected tests passed on both entry points
  and in the offline packed consumer: 6/6; 148 red pixels and full RGBA bytes
  equalled the independently constructed explicit mesh. The existing+new Node
  collection passed 370/370; strict Bundler and NodeNext declaration checks passed.
  The exact installed regression and compile-only fixture now run in the
  canonical offline package consumer as well; its existing package, PNG and
  ribbon controls remained unchanged.
- **Browser discovery:** all ten actual Studio scenes remain linked and visible
  without JavaScript. Actual desktop and mobile Chromium tests exercised text,
  topic, empty result, reset, query restoration, guides, CPU Studio interaction,
  and legacy deep links. The independently tested refined input/button boundary
  contrast is 4.96:1 (from 2.54:1), with reduced-motion animations/transitions
  disabled; keyboard and malicious-query handling were also exercised. This is discovery of the existing ten-scene catalog,
  not parity with 618 upstream manifest entries.
- **Performance:** verified official r188 archive and browser module identities;
  independently validated the two CPU image controls. A direct native dual-device
  probe on the same local headless browser failed even without either engine.
  Thus no comparable WebGPU timings were produced locally. The separate
  [official release comparison](SAME_SCENE.md) records the strict headed
  software-Vulkan workflow and raw evidence. No speed ranking follows from the
  failed environment.

## Explicit longer-horizon gaps

WebXR, arbitrary custom compute and full TSL-equivalent surface/effect
programmability, true scene transmission/refraction and GI, additional asset
formats, GPU culling and advanced render submission, direct device coverage,
public registry ownership, interactive editor breadth, and independent user
adoption are separate milestones. They should be planned and measured, not
inferred from a successful build or a count of code lines.

The immediate goal is durable, evidence-backed improvement for actual developer
tasks. No single finite test suite can establish that one library is superior
to another in every use case.
