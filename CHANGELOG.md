# Changelog

## [Unreleased]

### Round 32: explicit joint transport, raw BLEND ordering and bounded GLB sidecars
- Include only the explicit dynamic endpoint of an actually moving kinematic joint as a separate seed for the existing exact sticking-contact imminent-sleep rule. Leave spatial wake flags, solver response and ordinary no-drive traversal unchanged. Actual guarded baseline in both profiles reproduced 1,170 dormant steps and relative divergence 0.7800083. Corrected actual full profiles each passed 209 tests (5 pre-existing opt-in tests ignored), zero dormant steps, exact same-order awake pose/velocity/rotation/contact response, zero difference, and prior R31/contact/nonsticking controls; strict Clippy passed. Original wrapper failed only test formatting; exact six test-only formatting hunks included. [Physics receipt](docs/evidence/r32-joint-transport/manifest.json).
- Treat raw explicit BLEND lines and points as depth-testing but never depth-writing, including alpha one; order them with the existing stable back-to-front standard transparent batches across topologies. Preserve Opaque/MASK coverage and alternate buffers, selection exclusions, shadow and cache policy, original IDs, and shaders. Guarded actual baseline exposed invisible alpha-zero GPU depth occlusion and near raw blend ordering errors; CPU near-opaque BLEND depth writes also failed. Actual corrected CPU / three software Vulkan modes and cache transition controls passed, all prior scoped controls passed; first wrapper retained its exact selection-fixture and formatting failures. Later exact test-control/formatter-only correction passed actual 42 regular unit tests, 6 shader tests and strict Clippy/fmt; the second wrapper's multiline shader-name matcher-only failure is retained with offline reclassification. [Detailed scope](docs/RAW_BLEND_DEPTH_ORDER.md), [corrected actual receipts](docs/evidence/r32-raw-blend-corrected/README.md), [common raw baseline evidence](docs/evidence/r32-guarded-baselines/README.md).
- Add assets-enabled raw GLB manifest and map-based import, with bounded asynchronous model URL sidecars resolved relative to the final retrieval URL. Share native container/BIN validation, known logical buffer budget, required-extension checks, exact literal deduplication and existing final adoption. Preserve synchronous standalone loadGlb and no-sidecar progress, and leave standalone texture transport unchanged. Native actual 15/15 targeted across three feature sets, full 84/78/93 and strict Clippy all three passed; wrapper failed only formatting and exact three reported hunks included. Fresh integrated WASM declarations, runtime sidecar tests and installed package remain required. [Scoped native receipt](docs/evidence/r32-native-glb-manifest/README.md).
- Reject explicit rendering of a disposed engine before entering the raw renderer, after wrong-module validation and without changing live renderer state or independent engine ownership. Both real CPU-side WASM wrapper/spy baselines red, correction 2/2 plus 58 existing controls and strict TypeScript passed against the same R31 module bytes. No stale native pointer, device, allocation or browser claim. [Owner receipt](docs/evidence/r32-disposed-render-owner/README.md).
- Add a test-only real WebGL2 loss-before-event changed-size witness; the genuine barrier was observed on the exact final R31 package, no rejection or user-facing harm, actual trusted context lost/restored, typed loss controls and six visible stages/13 RGBA passed independent audit; first operation retained requested size and exact recovery/fresh reference. No speculative production lifecycle change; scoped JS entry-point observations are not GPU driver allocation/performance measures. [Actual evidence](docs/evidence/r32-gl2-first-resize/README.md).
- Joined R32 source with inherited R31 generated outputs still stale: current-stable full strict native/format, fresh dual Web binding, full SDK and installed package, final native/Studio/crate distribution+repack and exact combined browser replay are all required. No physical hardware or general renderer/performance parity claim.

### Round 31: bounded asset transport, selective sleep and verified lifecycle
- Defer imminent sleep of an awake, co-moving dynamic load only on existing exact, sticking frictional contacts reachable from a genuine moving-kinematic seed. No new spatial query or general wake policy. Guarded debug/release baseline reproduced 119 skipped advances and relative drift −0.15865517 in both 3,600-step insertion-order tests; corrected both profiles 206 passed/5 existing opt-in ignored, drift and skipped advances zero, old stack/graph/joint/sensor and frictionless/sliding controls preserved. [Raw scoped red and green receipts](docs/evidence/r31-sticking-transport/manifest.json).
- Expose a native metadata-only glTF dependency manifest using the same parser, required-extension checks and limits as ordinary loading. Preserve exact ordered literal URI deduplication, declared external-byte lower bounds, meshopt/Draco/KTX2 feature gating and final native resource resolution. Corrected actual named manifest 30/30 across three feature selections, complete suites 79/73/88, strict Clippy and format pass. [Native receipt](docs/evidence/r31-native-dependency-manifest/README.md).
- Add optional bounded model URL and dependency transport with streamed bytes, concurrency/progress/abort, disposal-safe adoption and direct GLB pre-copy limits. Use shared native preflight before external resolution, no separate JS extension allowlist; leave standalone texture-loading transport unchanged. Actual fresh dual WASM raw manifest seam, strict TypeScript, transport 14/14 source and installed, pure helper 11/11 and aggregate SDK 280/280 passed. [Transport evidence](docs/evidence/r31-web-asset-transport/README.md).
- Reject stale PLY facade calls before generated WASM byte marshalling after engine disposal without affecting an independent live engine. Actual small safe spy regression was red in both CPU module variants, then green 2/2; 18/18 focused Node checks passed against the same R30 module bytes. This is not a native-pointer, allocation or leak claim. [Lifecycle receipt](docs/evidence/r31-splat-disposal/README.md).
- Extend native raw MASK alternate-cache/depth interaction and strict projected PLY test coverage. Actual four named software Vulkan/CPU tests and strict Clippy passed (50 recorded cases) but format failed; exact formatter-only recovery included and joined format/Clippy passed on the final source. [Scoped receipt](docs/evidence/r31-native-raw-cache-cross/README.md).
- Add an actual test-only browser loss/resize/transfer witness on verified R30, both forced software backends passed; the first resize enters typed loss and recovers, without reproducing a user-facing defect. [Raw recovery evidence](docs/evidence/r31-ply-recovery/README.md). The exact final R31 [combined replay](docs/evidence/r31-final-ply-replay/README.md) subsequently verified all 53 actual PNG and 108 RGBA files. BFCache not run.
- Preserve R30 [installed CPU PLY](docs/evidence/r30-installed-ply-replay/README.md), [strict browser PLY](docs/evidence/r30-browser-ply/README.md) and [named native](docs/evidence/r30-native-named-final/README.md) raw receipts, plus an actual [single-host CPU ribbon baseline](docs/evidence/r31-r30-installed-ribbon-cpu/README.md). Add stricter same-scene eligibility, official-release provenance and synthetic Alpha diagnostic tools; historical comparison failure remains, no new renderer ranking, imported official Alpha asset render, or external-provider fidelity claim.
- Exact joined source passed full current-stable strict Clippy, all five formatting gates, Python60, 19 crate staging inventories, fresh dual WASM, SDK280/280 and the audited 65-member installed npm package; original formatting and documentation failures are preserved. [Fresh integrated Web receipt](docs/evidence/r31-hosted-integrated-web/README.md). The exact final R31 [full seven-mandatory-job run](https://github.com/OnourImpram/tria-rs/actions/runs/51627844444), independent byte-identical distribution repack and separate final combined browser/recovery replay all passed. The original scoped receipt remains unchanged.

### Round 30: contact wake propagation, precise raw MASK coverage and strict 3DGS PLY
- Traverse already-proven dynamic contact edges through awake intermediaries only from genuine wake/drive seeds. Preserve omitted-dormant exact queries, held/sensor controls and selective restored-support timer synchronization, without regenerating ordinary active-active pairs. Scoped hosted debug and release each passed 295 tests (five pre-existing opt-in tests ignored), including the previous stack controls; separate current-stable strict Clippy succeeded, and the exact reported format-only changes are included. [Physics evidence](docs/evidence/round30-awake-contact-intermediary.md).
- Reflect only the projected Gaussian conic cross term when the CPU raster changes from Y-up coordinates to downward pixel rows; the existing GPU orientation and raw fallback are unchanged. All nine scoped native orientation cases and prior ordering/opaque controls passed on the tested software adapter. [Projected-splat evidence](docs/PROJECTED_SPLAT_CPU_Y_UP.md).
- Add bounded strict standard vertex-only 3DGS PLY parsing (ASCII and binary little-endian, SH degree 0–3) and transactional WASM/Web cloud replacement, preserving the old packed and permissive native paths. Scoped parser 11/11, raw WASM-boundary 1/1, fresh both-module build, 18 SDK checks and strict Clippy passed; the retained evidence distinguishes file interchange from photometric parity and parser limits from total process memory. [Strict PLY evidence](docs/evidence/r30-strict-ply/README.md), [browser witness](docs/R30_BROWSER_PLY_WITNESS.md).
- Honor built-in raw point/line MASK thresholds without allowing interpolated alpha outside each authored primitive's extrema to leak coverage through clipping/MSAA. Preserve existing vertex color, original vertex IDs for posing, contiguous draw order and non-MASK paths. Actual scoped CPU 28, GPU 84 constant and 27 segment/singleton rows and three pose/cache/order modes passed on software Vulkan Full 1×/4× and forced downlevel 1×; retained rejected interpolation attempts and separate stable-lint diagnostics are not hidden. [Native raw MASK evidence](docs/evidence/r30-raw-mask-native-verification.md).
- Explicitly relocate the allowlisted raw MASK shared Rust fixture into the extracted GPU crate and add compile gates for both raw GPU regressions. Scoped synthetic relocation/negative guards and exact staged fixture bytes passed; actual extracted compilation remains required. [Packaging evidence](docs/evidence/r30-raw-mask-shared-helper.md).
- The first integrated helper passed current-stable strict Clippy but stopped on one projected-conic formatting-only difference. The exact corrected source passed strict Clippy, all five format manifests, 60 Python tests, 19 staged crates, fresh joined CPU/GPU WASM binding (208 inputs/11 outputs), 253 SDK and 15 pure lifecycle checks, and installed npm verification. [Integrated Web receipt](docs/evidence/r30-hosted-integrated-web/README.md). The exact final R30 [full seven-platform gate](https://github.com/OnourImpram/tria-rs/actions/runs/51613390369), six extracted crate gates, byte-identical distribution repack and separately [strict browser PLY](docs/evidence/r30-browser-ply/README.md) and [named native evidence](docs/evidence/r30-native-named-final/README.md) passed. These results do not certify physical hardware, universal speedup or Three.js parity.

### Round 29: moving-kinematic wake closure, imported-resource cleanup and scoped interchange
- Snapshot actual dynamic and kinematic wake causes before mutating sleeping flags and restore exact dormant contacts for eligible moving-kinematic seeds. Scoped hosted debug and release each passed 293 tests (five pre-existing opt-in tests ignored) and strict Clippy. The clean source applies the exact reported format-only corrections; departed-support, sensor/miss and ordinary active traversal controls are preserved. [Physics evidence](docs/evidence/round29-kinematic-contact-wake.md).
- Retire all co-removed model-owned materials before attempting their imported textures. Surviving material references and separate-call cleanup retain their existing contract. The actual prior native/SDK failures became 65/65 asset-native and 247/247 SDK/diagnostic passes after rebuilding both modules; strict Clippy and TypeScript succeeded. The clean test includes the exact reported format-only correction. [SDK differential](docs/evidence/r29-hosted-sdk/README.md).
- Add an actual pinned Three.js r188 GLB export to an installed R28 Tria CPU import, render and geometric-pick witness. The procedural triangle preserves its names, transforms, material and bounds; this one interchange test is not renderer/API parity, publication or a performance claim. [Bridge and receipt](docs/THREEJS_GLB_BRIDGE.md).
- Keep lifecycle tracing passive and the strict Studio pixel/backend gate unchanged. The scoped Apple WebKit replay verified all ten scenes; separate deliberate lifecycle controls verified native calls and actual headed software-Vulkan pixels, retaining the failed headless and earlier device-loss observations. This is not a causal device-loss fix. [Lifecycle trace](docs/STUDIO_GPU_LIFECYCLE_TRACE.md).
- Unresolved varying near-clipped raw MASK controls are excluded from this round. The scoped physics and SDK jobs' overall format-only failures are retained in their evidence. After two separate current-stable lint compatibility corrections, the exact integrated source passed full workspace strict Clippy, five formatting gates, 58 Python tests, 19 staged crate inventories, fresh Web binding, 247 SDK and 15 pure lifecycle tests, and installed npm consumer. [Integrated Web receipt](docs/evidence/r29-hosted-integrated-web/README.md). Full cross-platform native, browser, Studio/crate builds and package/source archive gates remain required.

### Round 28: dynamic contact wake closure, point-shadow seams and practical SDK first use
- Restore exact dormant-dynamic contact chains after energetic impacts, including attached joint peers, while preserving fixed-support logic and no-impact/sensor controls. Only genuine restored contact components synchronize the relevant rest timers. Dense overlapping contact graphs can remain quadratic; no acceleration claim.
- Select point-shadow cube faces from the already biased receiver coordinate on CPU and GPU, preserving existing overscan/PCF and spot behavior. Actual targeted software Vulkan Full 1×/4× and Tier1 controls agree with the CPU fixture.
- Detect authored custom vertex stages with bounded WGSL token/trivia scanning rather than substring matching; preserve backend validation and shader ABI. The independent hosted grammar and native both-tier controls retain the real old mismatch and exact corrected images.
- Stop animations registered with a freed SDK renderer, even when a hidden page has no frame scheduled; keep listener cleanup, reentrancy, and structural custom-renderer polling scoped to their ownership contracts.
- Add an installed-package CPU example, measured WASM byte reporting, exact tracked archive membership, verified installed declaration resolution, and repository metadata. The fresh R28 hosted rebuild verifies both module bindings and the actual 61-member packed consumer; its byte-derived inventory is archived.
- Keep cross-crate shared Rust test modules canonical in the source checkout and explicitly map the allowlisted module into the packaged crate; reject unknown or unsafe paths. The original full candidate stopped at Linux archive preflight; the corrected 19-crate staging proof, 58 Python checks, and fresh Web binding/242 SDK tests passed. The corrected full R28 candidate later passed the actual extracted GPU test compile and all seven mandatory hosted release gates.
- Scoped real hosted debug/release physics, CPU/Vulkan renderer/lexical and 242 SDK/package tests passed. Two native scoped jobs failed formatting only; the exact reported whitespace-only changes are integrated. [Original scoped receipts](docs/evidence/r28-hosted-scoped/README.md), fresh integrated Web rebuild and 242 SDK tests passed; exact corrected R28 full cross-platform validation passed. [Final R28 hosted run](https://github.com/OnourImpram/tria-rs/actions/runs/51598424882).

### Round 27: exact line interpolation, restored fixed support, resource ownership, and stronger runtime evidence
- Interpolate line color and alpha perspectively, preserving equal-w, clipping and depth behavior.
- Restore omitted fixed-solid and plane support contacts for bodies newly awakened by an energetic contact, with narrowly scoped rest-timer synchronization. Do not claim the separate dormant-dynamic contact closure.
- Acquire WASM batch scratch views after allocation and memory growth, use the actual final model/image response URL for relative resources, and preserve cross-realm and resource cleanup controls.
- Record passive WebGPU validation and device-loss diagnostics and distinguish the splat scene's actual clear region from a near-stale prior frame. The hosted strict Apple witness still requires verification.
- Provide fixture-free ribbon and same-scene exercises with actual qualified software-renderer examples, retain the failed 4,096-instance strict image comparison, and make no Three.js comparator claim.
- Two cloud workspace resets required exact source archives and hosted Web regeneration. Fresh hosted 237 Node/SDK tests and 207-source/11-output binding passed; complete integrated release gates are pending. See [recovery evidence](docs/evidence/r27-hosted-web/README.md).

### Round 26: first-response correctness, reliable temporal recovery and legacy material interoperability
- Separate ordinary mesh-line strict depth comparison from read-only scene-tested and overlay diagnostic lines. Preserve nearer mesh writes and ordinary debug visibility; avoid diagnostic depth writes that can hide later lines.
- Propagate an awake dynamic member to its joint island before first joint substeps, including external impulse/force and directly driven kinematic joints, and after energetic contact wakes before paired solver iterations. Preserve separate immovable-anchor branches and awake timers. Previously omitted dormant contact candidates are not retroactively regenerated; the exact manual-wake tests are scoped to free islands and direct drive controls.
- Do not advance or swap TAA/froxel histories after backend rejection. Retain a private backend-fault notification across public diagnostic consumption and invalidate temporal history at the next frame boundary, without altering portable frame-validation semantics. Actual native cold/warm recovery compares whole images; browser asynchronous attribution is not independently established.
- Normalize genuine public SDK typed-array views using intrinsic buffer/offset/length instead of overridable metadata. Preserve plain local no-copy behavior, support genuine foreign-realm model bytes and reject incompatible view kinds. Leave raw generated ABI and separate benchmark scratch interfaces unchanged.
- Preserve authored glTF IOR zero, the legacy specular-glossiness compatibility sentinel, using a finite high effective IOR consistently across existing CPU/GPU paths without changing shader layout. Keep authored zero in interchange, accept only zero or finite at least one, and validate before narrowing. This is the existing finite rendering approximation, not a new optical transport model.

### Round 25: resource-bounded masking, genuine alpha coverage and stable world-space interaction
- Skip provably fully masked draws during GPU resource preparation on both tiers, avoiding irrelevant uploads, binding-limit failures and residency changes. Preserve custom-material validation and reveal-path resource ownership.
- Wake sleeping dynamic loads before a moving kinematic solid no longer supports their previous pose. Preserve filter rules, static support and normal contact handling; exact manual-wake controls cover both insertion orders.
- Synchronize physics positions through invertible sheared scene ancestors while preserving the local rotation and scale. Continue to reject unrepresentable full world-space rigid rotation; the private native bridge combines departing support with sheared positional synchronization.
- Extend conservative camera culling to minimum-pixel world sprites and world line miters. Account for f32 clipping cancellation on translated and zoomed cameras, retain previous visible styles and still cull ordinary far objects.
- Separate optical-only glTF transmission from BLEND alpha coverage. Preserve truly zero or small authored coverage without an artificial opacity floor, while retaining existing MASK, opaque optical-transmission and flat-primitive semantics in native CPU and both GPU tiers.
- Integrated local checks: 837 workspace tests each in debug and release, 84 minimal tests, 63 native WASM tests and 199 generated SDK tests; 72 actual software Vulkan tests. These checks do not imply production-hardware or universal rendering parity.

### Round 24: exact mask boundaries, signed normal maps and finite contact responses
- Preserve exact normalized alpha from proven immutable, uniform decoded RGBA data in explicit GPU masks, including color, selection and shadow paths. Retain sampled RGB and genuinely varying alpha, compressed/no-proof paths, strict cutoff comparison and the existing material-table footprint. Use the canonical multiplication order for the proved branch, with non-dyadic one-ULP controls. Local actual Vulkan cases pass; the same-driver hosted Mesa 25.2.8 aggregate suite passed on the exact R24 commit, all seven required jobs passed. Raw hosted per-row alpha stdout was not retained.
- Honor authored vertex alpha in CPU directional, spot and point shadow-map masks, with perspective-correct interpolation in local shadows, near-plane clipping and exact constant boundary behavior. Preserve depth fitting, biases and PCF.
- Accept finite signed normal-map scale as specified by glTF; preserve sign through import, native material/JSON and exported geometry, CPU and GPU tangent-space paths. Zero retains bypass behavior; nonfinite values remain invalid and occlusion-strength range is unchanged.
- Detach attached regular lights at the current resolved world pose when pose fields are omitted, independent of whether an intervening draw occurred. Explicit field overrides and existing rollback behavior remain, including explicit recovery from an invalid former node pose.
- Solve finite normal contact rows below the previous absolute inverse-mass cutoff while preserving successful ordinary f32 operations. Stage both normal and friction impulse responses and accumulator changes; use wider finite fallback for transient cross-product or response overflow where final represented velocities are finite, otherwise avoid corrupting body state. The regression suite covers actual previously reachable nonfinite friction output; no promise of arbitrary extreme-coordinate simulation.

### Rounds 21–23: precise world synchronization, pipeline identity and selective reuse
- Add checked, transactional world-space scene/physics synchronization alongside the existing local-space bridge. Stage parent-first poses, preserve local scale, reject singular/sheared/unrepresentable transforms without applying partial changes, and avoid unchanged revision or wake transitions.
- Reuse exact adjacent shared skin bounds within a single frame extraction for sufficiently large shared palettes, recomputing world bounds per instance. Keep morph and unknown-bound paths conservative and preserve older frame snapshots. Scope timing evidence to the actual repeated-pose fixture, not general rendering speed.
- Accept genuine cross-realm byte-typed arrays for RGBA texture creation and updates; reject other typed-array brands and forged objects. Actual iframe controls compare exact pixels with same-realm reference data.
- Resolve node-attached regular light positions and directions into exported document copies without rendering or modifying live lights. Document the export as resolved world-space lighting, not preservation of runtime attachment relationships.
- Key native custom GPU pipelines by exact WGSL source and complete render state rather than public advisory hashes; retain one source text across pipeline variants. Native full/downlevel software Vulkan gates cover hot reload, intentional hash collisions, opaque/transparent variants and captured frame stability.
- When glTF triangle normals are omitted, validate but discard authored tangent and tangent-morph streams as required by published glTF 2.0.1. Preserve authored-normal and nontriangle behavior and validate malformed core/Draco accessors.
- Record paired scaling and timing evidence for implicit-zero mixed morph export and broad-phase active/static workloads, distinguishing measured cases from general performance claims.

### Rounds 18–21: boundary-equivalent rendering and reliable interactive state
- Preserve mathematically constant alpha through CPU clipping, triangle interpolation and texture sampling, plus the primary GPU mask threshold. A proven per-mesh flag and exact flat vertex alpha retain the 160-byte draw record across both tiers. No epsilon; genuine varying alpha and already-correct shadow/selection paths unchanged.
- Treat absent joint or weight stream as rest geometry on GPU, matching the CPU renderer without retiring shared palettes; warm stream edits and reattachment retain correct color and culling.
- Replace orbit controls transactionally, preserving pending motion, listeners and previous touch settings when configuration or listener installation fails. Reject NaN distance and styled material sentinel values before they can silently disable valid controls/styles; real null removal remains supported.
- Observe the actual native WebGPU device-loss promise on canvas contexts without an optional configuration getter, using one temporary instance-scoped property and restoring its descriptor. No global hook; explicit error if native observation is impossible. Browser compatibility simulation is required before claiming runtime verification.
- Normalize positive legacy GPU shadow requests below 16 to the existing physical minimum, keeping zero/off and explicit CSM intact.
- Accept targetless sibling primitives when importing newer glTF specification-source semantics; preserve true static runtime geometry. Export published glTF 2.0.1-compatible shared implicit-zero accessors without BIN padding; reimport may expose explicit zero targets.
- Release the SDK scratch image canvas after an image draw/read exception, preserving original errors and unmodified resource state; no claimed physical memory measurement.
- Correct uniform capsule transverse inertia and the exact spherical limit. Zero-half-height capsules use existing precise sphere discrete geometry and full-radius fixed-mesh sweep, with bitwise paired contact controls; positive-height capsule/box center sweeps and discrete sensors are unchanged.

### Rounds 12–17 and R18 planar sensor control: cross-feature hardening and recovery
- Keep precise ray parameters through nearest-hit selection and max-distance checks, and bound existing static-mesh CCD candidates by conservative swept bounds. A 131,072-candidate synthetic mesh audit reaches the same result after 128 narrow-phase probes; this is not a universal speedup or expanded CCD support.
- Bound KTX2 mip allocation before inflating data, retain exact mixed Basis/PNG glTF interchange controls, and test truncation and mutation failure isolation. Document separate compressed manual GPU upload versus decoded texture paths.
- Validate compressed mip counts and reinterpret compatible linear/sRGB formats without copying block storage. Sort animated translucent mesh and mixed perspective splat draws in the correct posed/view space; retain the static lightweight path and honor only weighted active skin joints for transparent pose ordering.
- Reject invalid skin-weight totals before deforming meshes and require finite representable primitive mass properties at checked native and SDK construction boundaries. Reject SDK mass underflow to zero without changing deliberate zero-mass statics; invalid creation does not consume slots or link the scene.
- Validate raw texture dimensions before multiplying and JavaScript dimensions before converting to WASM. Stress resource cleanup, scene replacement, serialization and model ownership; document intentionally lossy canonical scene JSON and explicit resource lifetime.
- Respect actual whole-storage binding limit during geometric GPU buffer growth, precheck morph payloads and clear frame-group bindings after any partial upload failure. A 49,152-byte constrained software Vulkan device now accepts 40,000-byte valid draws and rejects 64,000-byte storage requests; the next valid frame matches fresh output without manual cache clear.
- Bind canonical CLI guide/schema and required shared fixtures explicitly in archive preflight; run a real archive-local CLI gate, including cold missing-input negative controls. No full vendor closure claimed.
- Accept the full glTF finite nonnegative alpha-cutoff range. Values above one remain authored exactly but contribute no visible, outline or shadow fragments, without changing geometric picking or ordinary thresholds.
- Stabilize sphere-sphere geometry and physically radial contact arms using represented-input precision, avoiding spurious torque and squared-distance overflow; independent translated, elastic and friction controls verify the result. Planar sensor queries now include kinematic solids under the same event filters as finite sensors, with no impulse or solver changes.

### Round 11: fixed-step precision, mixed asset streams and bounded binding retention
- Preserve exact fixed-step accumulator boundaries and stabilize near-parallel capsule contact calculations with translated analytic controls.
- Decode mixed Draco and core glTF vertex streams together, retaining core UV and color attributes; include the exact shared fixture in archived crate validation.
- Retire particle and splat resources during successful scene replacement while preserving live state when replacement fails.
- Fit directional shadow casters to receivers beyond the caster-only bound, restoring actual shadow coverage with regression controls on both native Vulkan tiers.
- Bound dormant material bind-group wrappers without altering active draw statistics or texture residency. On the controlled 68-frame software WebGPU churn sequence, maximum reachable material groups fell from 4,096 to 320 while all full image hashes, 4,352 pixel samples and 129 texture uploads matched. This measures reachable wrapper objects, not GPU VRAM.
- Harden portable archive paths and add explicit hosted Linux headful Chromium WebGPU diagnostics with raw native and composited readback evidence; a software headless timeout remains visible in the evidence even when an unchanged strict retry passes. Actual hosted Xvfb, Apple and Windows checks remain separately required.

### Round 10: precise contacts, robust resource edits and bounded GPU uploads
- Compute sphere–box closest features and friction arms in precise local coordinates. The 480 translated analytic controls fix 53 missed contacts, 16 false hits and 161 incorrect manifolds without broadening CCD.
- Honor valid glTF skin inverse-bind accessors with additional matrices: retain the required joint prefix, validate and budget the entire declared accessor. Real Blender-imported original and extended fixtures deform identically.
- Preserve every odd texture edge during mip filtering using a proportional footprint, retaining even-sized byte behavior and existing straight-alpha/color-space policy. Explicit native Vulkan minification controls match generated mips on both tiers.
- Reject geometry vertex-count changes that would silently discard imported skin/morph streams, detach prior deformation on successful mesh replacement, and stop returning retired model-material IDs.
- Reuse sequential draw IDs and upload at most one exact changed draw-record span in the full-tier storage path, with a 16 MiB bounded mirror and full-write fallback. Across 23 actual fenced WebGPU frames IDs fell from 390,340 to 69,184 bytes; draw records from 15,613,600 to 10,358,400 bytes. All active-byte hashes, draw stats and 14 full images are exact. Camera reorders and scattered edits still require larger spans; CPU compare and mirror cost are explicit.
- Require fresh source and output binding for both committed WASM SDK modules; manual stamps remain explicit local integrity-only records, not release acceptance. Normal clean regeneration and npm tarball output verification covered.
- Avoid feature-unification-dependent Bytemuck array casts for packed material keys. The actual R9 hosted iOS compile error was reproduced using derive-only Bytemuck; the replacement retains all 60 exact bit words. Hosted iOS rerun remains required.

### Round 9: resource sharing, transactional animation and fresh artifact verification
- Intern equivalent GPU material records by exact numeric representation plus five ordered texture binding identities, leaving draw order, draw IDs and shader semantics unchanged. In the measured 4,096-instance software WebGPU fixture, material uploads fell from 15,237,360 to 9,120 bytes over 17 fenced frames; all 12 full image hashes and draw statistics matched.
- Share one immutable GPU-rest mesh payload across instances while retaining independent handles, joint palettes, morph weights and previously captured frames. The synthetic 64-instance fixture uses 219,216 rather than 14,029,824 unique CPU stream bytes.
- Keep moving kinematic-contact bodies awake before the solver even below the sleep-speed threshold; stationary platforms and moving sensors retain their prior behavior.
- Make playback clock updates precise before f32 sampling; prepare all active model poses and morph results before committing a tick. Reject invalid play, seek and fade input without partial state mutation.
- Apply every nonzero morph weight consistently in bounds, CPU rasterization/picking and GPU color and shadow shaders. Tiny weighted large-displacement controls exactly match baked images on both Vulkan tiers.
- Bind fresh Studio HTML and crate artifacts to source-controlled build-input snapshots, tool options and actual output checksums; distinguish reused/unverified builds from fresh releases. This detects stale local artifacts, not authorship or cryptographic authenticity.
- Specify the installed software Vulkan ICD explicitly on Linux Chromium WebGPU CI. This does not weaken pixel, backend, distinctness or completion controls; hosted Linux verification still required. Apple WebKit and Windows graphics and pinned Rust 1.88 hosted R8 checks passed.

### Round 8: stable joints, absolute camera jitter, and less repeated work
- Solve rank-deficient joint rows and extreme represented mass ranges without discarding valid constraint directions; use scale-conditioned local solves.
- Set absolute subpixel jitter for GPU presentation, retaining unjittered CPU reference pixels, picking, cluster and shadow camera inputs.
- Share immutable CPU texture RGBA backing across sampler views; preserve independent alpha, color-space, filter and mip policies. A controlled nine-view fixture retains one rather than nine 4 MiB base allocations.
- Add atomic packed authored TRS updates in the web SDK, preserving zero and signed scales, and reject invalid batch IDs rather than coercing them to live nodes.
- Cache graph-scoped post-processing and SSAO bind groups, preserving full image bytes in the measured 44-frame WebGPU comparison (330 to 33 group creations).
- Add exact five-workspace dependency inventory, cold offline fixture and separate pinned Rust 1.88 CI lane. The complete real vendor closure is not yet available in the local cache.
- Keep Studio browser evidence strict: reject stale distinct-scene duplicates, wait for the actual configured GPU queue before composited capture, and preserve blank/timeout negative controls. Hosted compositor retest remains pending.

### Round 7: scalable raster bands, texture residency, and asset interchange
- Index CPU raster work by row bands, with exact color and depth controls and bounded fallback for small or unfavorable workloads.
- Update GPU bind groups by affected texture residency rather than rebuilding all material groups; preserve exact sampled pixels and draw statistics in the measured 22-frame software WebGPU workload.
- Correct coupled Coulomb friction and native camera up/ray behavior; retain pose-aware picking.
- Verify synthetic morph-target/weight-key interchange through actual Blender 4.5.18 LTS, including Unicode and quoted target names.
- Require complete tracked source and generated crate inventories, deterministic archive-local includes and a fresh consumer/library/doctest/asset/viewer gate; canonicalize staging paths for Windows and macOS aliases.

### Round 6: throughput, developer APIs and resource boundaries
- Prepare immutable viewport geometry once with a bounded tile index for allocation-free repeated pixel picks; one-off and prepared results agree in the measured regression corpus.
- Prune ineligible BVH subtree pairs in the physics world rather than materializing static-static and dormant pairs; retain unrestricted public broadphase pair enumeration. Use exact external capsule/box segment clearance with tested contact semantics.
- Honor caller image limits through native glTF/GLB import; choose and bound the actual RGB layer when decoding multipart OpenEXR.
- Expose native geometric viewport pixel picking and nearest texture filtering in the web SDK as additive APIs.
- Coalesce public WASM initialization, prevent concurrent live canvas owners and reject unsigned-size overflow before mutation.
- Check local archive includes and build/test archive-native docs, assets and viewer; provide a reproducible, provenance-aware six-workload WASM benchmark without synthetic competitor results.

### Round 5: independently tested hardening
- Preserve geometric world-space picking under translated cameras, constant depth across triangle interiors, nearest repeated texels across negative UV seams and asymmetric stereo shadow coverage.
- Validate CCD candidates against their actual mesh feature, carry the swept sphere manifold through world-coordinate rounding, handle approaching initial overlap, and make primitive ray intersections robust at distant and small scales.
- Make motion CPU/GPU switches transactional and preserve unrelated draw bindings, layer assignments and palettes. Retain authored inactive UV0 for GLB export when the active sampling set is UV1; derived geometry has explicit loss boundaries.
- Choose the supported core texture fallback for optional compressed/AVIF alternatives, use glTF implicit material defaults and retain clip terminal hold on export.
- Keep web shader IDs distinct across scene replacement; synchronize parent/child bodies in hierarchy order; prune retired selected nodes; prevent stale skin palette reuse and failed model/light updates from corrupting the scene.
- Fix constant-UV styled primitives on GPU: select level-zero sampling for zero texture footprint instead of undefined anisotropic derivatives. Software Vulkan wide-line error dropped from 15.5502 to 0.0839 on the same fixture.
- Prevent a freed renderer's asynchronous WebGPU restoration from rebinding a replacement renderer's canvas.
- Validate isolated canvas pixels, per-scene backend and viewport width, exact parity scene inventory and real installed npm tarballs. Fix mobile Shader Graph overflow. Distinguish actual software WebGPU controls from physical device coverage.

### Round 4: rendering and simulation extensions
- Native `CubeCamera` (six oriented faces) and parallel-axis `StereoCamera` with explicit convergence; no reflection texture generation or WebXR.
- Native `Frame::pick_pixel` selects clipped mesh triangles and styled line/sprite geometry without arbitrary ray thickness. It does not model transparency, shader displacement, particles or splats.
- Add native level-zero nearest texture sampling; linear remains the default. GLB exports the sampler correctly; importing authored non-default filters still warns.
- Preserve tangent morph deltas in CPU poses and normalize exported base tangents and deltas consistently.
- Sweep fast spheres against fixed mesh faces, edges and corners. This is not general capsule/box swept-volume CCD.
- Web physics exposes capsule colliders and ray queries with stable body IDs.

### Round 3: correctness and web integration
- Correct AgX in linear sRGB with reference-color regressions, matching the CPU and WGSL tone curve. No second sRGB encode.
- Pose-aware triangle picking for GPU morphs and skins; snapshot-owned BVHs are reused by identical instances.
- Catch fast centre crossings of thin dynamic bodies against fixed one-sided mesh faces. This is not full shape CCD.
- Isolate unsupported glTF UV fallback to the affected drawable primitive, preserving compatible textures elsewhere. A drawable still samples a single UV set.
- Web SDK supports fixed triangle terrain and ball, hinge and distance joints with stable body and joint handles.

### Added
- `tria` command: `new`, `schema`, `check`, `render` and `export` work on JSON scenes without a GPU or window. `check` and `render` also open `.glb` and `.gltf` models. `AGENTS.md` is a tested guide for coding agents.
- `tria mcp` serves the scene tools to AI agents over the Model Context Protocol, also as `tria::mcp::serve`.
- `tria::inspect` reports what the camera sees and why a node is missing. Errors name the field, its value and what is accepted, and have a stable `code()`.
- Scene files need only `nodes`. Unknown fields and wrong types are errors with the full path and a suggestion, and `docs/scene.schema.json` describes every field.
- Scene files hold meshes, hemisphere and ambient light, a procedural sky, rectangular lights, `cast_shadow` on spots and points, all built-in shading models, specular, anisotropy and every image effect. `SceneDocument::from_stage_with_left_out` lists what does not fit.
- Materials in scene files name image files with `base_color_texture` and five more slots. `SceneDocument::into_stage_with` gets their bytes from a callback, and the command reads only files inside the folder of the scene.
- `ShadingModel::{Toon, Matcap, Normal, Depth}`, `Material::{specular, specular_color, anisotropy, anisotropy_rotation, matcap_texture}` and `ToneMapMode::{Cineon, Neutral}`, on the CPU and the GPU.
- `RectAreaLight` in `LightingRig::rects`, and shadows for spot and point lights with `LightingRig::{spot_shadows, point_shadows}`.
- `LightingRig::directionals`: any number of directional lights without shadows next to the sun. glTF files keep all their directional lights, the first one is the sun.
- `Stage::set_node_shadows` turns casting and receiving of shadows off for one node.
- `PostProcessConfig` has depth of field, camera motion blur and film grain, and an outline around nodes chosen with `Stage::set_node_selected`, on the CPU and the GPU.
- `Material::line` gives line meshes a width in pixels or world units and dashes. `Material::point` turns points into sprites with a size, rotation and anchor. Both renderers draw the triangles of `Frame::flat_triangles`.
- `EnvironmentCube`, `split_sum_table` and `EnvironmentMap::sample`, the environment lighting tables of both renderers, `Scene::revision` and `Frame::shadow_bounds`.
- `tria::export::GlbExport`, which reports a value that glTF cannot hold as `ExportError::Invalid`, `to_stl`, `parse_stl`, `to_ply`, `parse_ply`, `to_obj`, `encode_png`, `SoftwareFramebuffer::{to_png, write_png, compare, checksum}`.
- `Imported::gltf` opens JSON glTF with files from a callback. `KHR_materials_specular` and `KHR_materials_anisotropy` are imported and exported, without their textures. `tria_assets::{load_gltf_from, decode_image}`.
- `PointerControls` with inertia, zoom to the cursor, ground panning, limits and auto-rotation, `TrackballControls`, `ArcballControls` with roll and focus, and `DragControls`, which move nodes with the pointer.
- `triangulate`, `shape`, `extrude_shape`, `polyhedron`, `disc`, `ring`, `rounded_box`, `convex_hull`, `MeshData::{welded, transformed, edges, wireframe}`, `Mat4 * Mat4`, `Vec3::{splat, from_array, distance}`.
- `extrude_with` adds steps and a bevel, `extrude_along_curve` sweeps a shape, `cylinder` takes two radii, open ends and an angle, and `sphere` ranges of longitude and latitude.
- Ball, hinge and distance joints with `PhysicsWorld::{join_ball, join_hinge, join_distance}`.
- `PhysicsWorld::add_static_mesh`: triangle meshes that spheres, boxes, capsules and rays hit.
- `@tria-rs/web/gpu` draws a `TriaEngine` on a canvas: `GpuRenderer.create(canvas)` with WebGPU or WebGL2, `render`, `resize`, `free`, errors with a `code`, and recovery from a lost device or context. It is a second WebAssembly module, `@tria-rs/web` stays CPU only.
- `@tria-rs/web` builds scenes: `engine.geometries`, `engine.textures`, `engine.materials` with every material option, all lights and shadows, a scene graph with names, visibility and bounds, `engine.camera.orbit`, `engine.animate`, `engine.pickAt`, every image effect and `engine.scene.setSelected`. `engine.models` of `@tria-rs/web/gpu` loads GLB and glTF with clips, skins and morph targets.
- `scripts/web_sources.py` tells whether the WebAssembly modules are current, and `--build` rebuilds them. `THIRD_PARTY.txt` of the web package has the licence notices.

### Changed
- **Breaking:** `tria_wgpu::Options::shadow_size` and `shadowMapSize` of `GpuRenderer` default to 0, so that the GPU draws the same picture as the CPU. Sun shadows come from `Stage::csm` or `enableCsm()`.
- **Breaking:** `PhysicsWorld::new` takes only the gravity, without a cell size.
- **Breaking:** `FrameError::{InvalidMaterial, InvalidEffect, Lighting}` hold a `FieldIssue`.
- **Breaking:** `TextError` has the new variants `TooLong` and `GlyphTooComplex`, `SerializeError` has `Item` and `Image`.
- **Breaking:** struct literals need the new fields of `Material`, `LightingRig`, `PostProcessConfig`, `Frame`, `Draw`, `SceneDocument`, `SerializedMaterial`, `SerializedNode`, `MaterialPbrExtensions` and `GltfExtensionReport`, or `..Default::default()` where there is one. A `match` on `ShadingModel`, `ToneMapMode` or `ColliderShape` needs the new variants.
- **Breaking:** `extrude_polygon` refuses more than 16,384 points. It accepts concave contours and needs fewer cap triangles.
- **Breaking:** HDR maps, splats and particles are shared between stage and frames through `SharedBuffer`. Build one with `vec.into()` and change it with `to_mut()`.
- **Breaking:** the web package throws `Error` objects, not strings, and `exportPng` needs a CPU render at the current size.
- **Breaking:** in the web package `PhysicalMaterial` is now `Materials`, the default roughness is 0.55 as in Rust, and `importSceneJson` gives new ids. The raw WebAssembly methods for lights, materials and primitives have new names.
- **Breaking:** `tria_assets::Primitive::mesh` keeps the UVs of the file, and each glTF texture transform moves its own map only. A map on another UV set than the rest is left out with a warning.
- **Breaking:** `SceneDocument::ambient` holds even light, also from `setAmbient` of the web package.
- FXAA is the same filter on the CPU and the GPU, so CPU images with FXAA change slightly.
- `check_scene` and `render_scene` of the MCP server refuse scenes that would take minutes and name a size that fits.
- A node without a name in a scene file is called `node` and its index, such as `node 3`.
- `IblData::intensity` scales the diffuse light on the CPU as on the GPU.
- `Stage::extract` and the CPU renderer are faster. The CPU renderer uses all cores and gives the same bytes on any number of them.
- `Stage` reuses world matrices and bounds while nothing on it changes, also when the camera moves.
- `PhysicsWorld` finds body pairs with a tree, which stays fast for crowded worlds and gives the same simulation. The tree is `Broadphase`.
- `SceneDocument::into_stage` shares meshes and materials between equal nodes, so renderers draw them as instances. Scene files may have 64 MiB.

### Fixed
- Culling changed the picture: objects outside the view lost their shadows, and skinned and morphed meshes were culled by their rest pose. `Frame::shadow_casters` now holds casters outside the view.
- Shadows moved with culling for orthographic cameras and frames from `Stage::frame`. `Frame::caster_bounds` holds the box to fit the shadow map to.
- The CPU renderer could leave a one pixel hole on the edge between two triangles.
- The CPU and the GPU renderer agree on normal maps without tangents and on reflections of an environment.
- Normal maps without authored tangents were turned on the GPU and ignored mirrored texture coordinates on the CPU.
- Ambient occlusion darkened flat floors and was missing on WebGL2, and bloom differed between the CPU and the GPU.
- A node with a scale of 0 failed the whole frame. It is now left out.
- `torus` and `tube_along_curve` faced inward, so renderers showed their inside.
- `merge_meshes` dropped topology, colors, second UVs, tangents and skin weights without an error, and `JointPalette::deform` dropped the same and failed on line meshes.
- Vertex colors of OBJ files were taken as linear. They are sRGB, as other tools write them.
- Huge segment counts, bodies and texts ran out of memory or never finished, and long strings in scene files took minutes.
- The web SDK ignored, clamped or replaced wrong values, such as a sun without a direction, unknown node ids, NaN and splat data of the wrong length. They throw an `Error` at the call that names the value.
- `importSceneJson` stretched the picture if the file had another aspect ratio, and splats kept their old size in pixels after `resize`.
- A browser that has WebGPU without a usable device spoiled the canvas for WebGL2. `Presenter` opens the device before it touches the canvas.
- CPU sun shadows put stripes on surfaces under a low sun.
- Pixels at the rim of round shapes were lit as if seen from behind, which left bright dots on the outline.
- Opaque materials with a see-through image made holes in the alpha of the picture.
- GLB export writes images in the color space of their slot.
- Lines and points of one pixel ignored `emissive` on the CPU and did not blend on the GPU.
- `shade_pbr_surface` takes the sun direction as documented, towards the light.
- Joints with small or very light parts between heavy ones blew up, and bodies of a few millimeters sank through mesh floors.
- `inspect` finds glass behind any number of panes within a budget and says when it did not look.
- `tria` ends quietly when its output is closed, and prints import warnings to stderr.

### Removed
- **Breaking:** `tria_physics::SpatialHash3D`. `Broadphase` finds the pairs without a cell size.
- **Breaking:** `Stage::octree_enabled`, which nothing read.

## [1.0.0] - 2026-12-21

### Added
- **Unified v1.0.0 Frame & Asset Contracts**: Extended `MeshData` (`Topology::{TriangleList, LineList, PointList}`, tangents, `uv1`, vertex colors, joints/weights, morph targets), `Texture` (`ColorSpace::{Srgb, Linear}`, mipmaps), `Material` (5 PBR maps, UV transforms, clearcoat, sheen, iridescence, IOR, transmission, `ShadingModel::CustomShader`), `IblData` (SH9 + equirectangular HDR), `CsmSettings`, `PostProcessConfig`, `SkinPalette`, `ParticleBatch`, `SplatBatch`, and `DebugLineBatch`.
- **7-Pass `tria-wgpu` Renderer & CPU Parity**: Real `CompiledGraph` + `TransientPool` physically aliasing `ssao_raw` and `bloom_mip_0`, 128×128 GGX split-sum BRDF LUT + 6-mip prefiltered IBL (`ibl.rs`), texel-snapped 4-cascade CSM (`tria-shadows`), Clustered Forward+ (`64`–`128` lights), GPU skinning/morphs, custom shader pipeline cache (all 7 `tria-shader` presets + `SampleTexture2D`), anisotropic EWA 3DGS splats, billboard particles, HDR SSAO/Bloom/ACES/AgX/Reinhard/FXAA. Verified on RTX 5080 **Vulkan and DX12** (`27/27` tests each, `PSNR 60.79 dB`, `SSIM 1.0000`, `MAE 0.05`, `max_diff=3` vs upgraded `SoftwareFramebuffer`).
- **Asset & Motion Pipeline (`tria-assets`, `tria-animation`)**: Default-on pure-Rust Draco decoding (`draco-core 2.6.0`, `forbid(unsafe_code)`), opt-in `--features ktx2` (`ktx-rs 4.4.4`, `deny(unsafe_code)`), `EXT_meshopt_compression`, `EXT_texture_webp`, `KHR_mesh_quantization`, `KHR_texture_transform`, `EXT_mesh_gpu_instancing`, `LINES`/`POINTS` topologies, HDR/TGA decoding, glTF §5.8 normalized integer animation outputs, `allow_duplicate_key_times` option, and image-dedup texture caching (`kira.glb`). Three.js 72-asset corpus reaches **`65/72` strict / `67/72` `allow_dup`** (default `draco`) and **`68/72` strict / `70/72` `allow_dup`** (`draco+ktx2`), **`43/47` GLBs**.
- **6-DOF Physics, Anisotropic 3DGS, QEM LOD, Spatial Audio & Extras (`tria-physics`, `tria-splats`, `tria-lod`, `tria-particles`, `tria-audio`, `tria-extras`)**: 15-axis OBB-OBB SAT with Sutherland-Hodgman face clipping, capsules, sleep/wake, `raycast()`, `PhysicsBridge`; exact 2D EWA Jacobian + eigenvalue 3-sigma splats + binary LE `.ply` SH deg 1–3; `f64` Garland-Heckbert QEM simplification + `Octree` frustum culling; `fountain`/`galaxy` particles + 100k stress preset; new pure-Rust `tria-audio` 3D mixer (azimuth pan, Woodworth ITD, Doppler, `tanh` limiter); new `tria-extras` line helpers and `Stage` adapters.
- **Shader DAG, App Builder, Deterministic JSON & Web SDK (`tria-shader`, `tria`, `tria-wasm`, `packages/tria-web`)**: Expanded DAG (`SimplexNoise3D`, `Voronoi2D`, `SampleTexture2D`, vertex displacement, 7 presets, `naga 24` validated), `SceneBuilder` (`tria::app`), zero-dep canonical RFC 8259 JSON (`tria::serialize`), stateful `TriaEngine` WASM module (`527,364` B, `+simd128`), and `@tria-rs/web` TypeScript SDK + `bench_runner.mjs`.
- **Real 10-Scene Offline Studio & Native Viewer**: Single-file `dist/Tria-Studio.html` (`6,023,215` B, SHA-256 `e5a0fe95e4259cc709cfe329d13bc57f7f0eadef6d92cd139b2be27caaf044e3`) running real Rust/WASM `WebGPU · 4× MSAA` (verified on RTX 5080 Blackwell Chrome 159: `197.0 FPS` / `0.5 ms`, `10/10` scenes, `0` console/page/HTTP errors) and CPU fallback, plus upgraded 10-scene native `viewer.rs`.
- **Verification & Anti-Facade Tooling**: Added strict `scripts/wiring_gate.py` + `scripts/test_wiring_gate.py`, `docs/VALIDATION_REPORT.md`, `docs/THREEJS_V1_BENCHMARK_REPORT.md`, paired 5-trial benchmarks (`docs/evidence/v1_paired_bench.json`), and 72-asset sweep (`docs/evidence/v1_corpus_sweep.json`).

### Changed
- Bumped all 4 workspaces (`18` crates + `apps/studio`) to `1.0.0`, switched `rust-toolchain.toml` to `stable` with `wasm32-unknown-unknown`, and removed offline `.cargo/config.toml` redirect.
- Removed obsolete duplicate shader/HTML facades (`apps/studio/index_v4.html`, `apps/studio/index_v5.html`, `crates/tria-wgpu/src/{forward,present}.wgsl`, `crates/tria-wgpu/shaders/pbr_v4.wgsl`).

### Fixed
- Resolved all remaining Rust 1.97.1 `clippy -D warnings` lints (`tria-math/src/mat3.rs`, `tria-geometry/src/{advanced,procedural_v5}.rs`, `tria-audio/src/lib.rs`) and `rustdoc -D warnings` private intra-doc links (`tria/src/{import,serialize}.rs`).

## [0.5.0] - 2026-12-21

### Added
- **`tria-shadows` (new crate)**: 4-cascade Cascaded Shadow Maps (PSSM splits, texel-snapped light frustums eliminating shadow swimming, deterministic CPU 3x3 PCF shadow rasterizer).
- **`tria-physics` (new crate)**: Deterministic, `unsafe`-free 3D rigid-body physics engine (`SpatialHash3D` broadphase, Sphere/Box/Plane narrowphase manifolds, sequential impulse solver, Coulomb friction, Baumgarte stabilization).
- **`tria-splats` (new crate)**: 3D Gaussian Splatting engine (`GaussianSplat`, 3D covariance, 2D EWA Jacobian projection, deterministic back-to-front depth sorting, bounded ASCII `.ply` loader).
- **`tria-lod` (new crate)**: Mesh vertex-clustering simplification (`simplify_mesh_grid`), hysteresis `LodGroup`, hierarchical 3D `Octree`, and frustum-culled `InstancedBatch`.
- **`tria-render` v0.5 upgrades**: Clustered Forward+ 3D froxel `ClusterGrid` light assignment + `PhysicalMaterialV5` with EON (Energy-Preserving Oren-Nayar) rough diffuse, Charlie sheen, thin-film iridescence, and transmission/IOR.
- **`tria-animation` v0.5 upgrades**: Analytical Two-Bone IK (`solve_two_bone_ik`), multi-joint `solve_fabrik`, `BlendTree1D`, and `SpringDamper3` secondary motion.
- **`tria-geometry` v0.5 upgrades**: Deterministic `fbm_heightmap`, `terrain_from_heightmap`, 2D `extrude_polygon`, and `surface_nets_sdf` implicit isosurface mesher.
- **`tria-wgpu` v0.5 WGSL shaders**: Added `csm_shadow_v5.wgsl`, `gaussian_splat_v5.wgsl`, `clustered_pbr_v5.wgsl`, and 16-byte aligned `CsmUniformV5`/`PhysicalMaterialUniformV5` — all verified with `naga 24`.
- **Tria Studio v0.5 (`apps/studio/index_v5.html`)**: 100% offline 8-scene interactive 3D studio including Gaussian Splats, live Rigid-Body Physics sandbox, SDF Terrain, CSM, EON PBR, Shader Graph, Particles, and OBJ/PLY loader.

## [0.4.0] - 2026-12-21
- Added `tria-shader`, `tria-particles`, expanded `tria-math`, `tria-geometry`, `tria-camera`, `tria-render`, `tria-scene`, `tria-assets`, and `tria-wgpu` v0.4 shaders.
