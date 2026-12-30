# tria-wgpu

Draws a `tria_render::Frame` with wgpu into a desktop window, a canvas, a texture or an RGBA buffer. The CPU renderer in `tria-render` reads the same frame. This crate has its own Cargo workspace and lockfile, so that the core builds without graphics packages.

Run these commands from `crates/tria-wgpu`.

## Try it

```sh
cargo run --locked --features window --example viewer
cargo run --locked --features demo --example offscreen -- orrery.ppm
```

The viewer has ten scenes. The keys 1 to 9 and 0 choose one, drag or the arrows turn the camera, the wheel zooms, R resets and Escape ends. `TRIA_VIEWER_FRAMES=3` ends it after three frames.

The second command writes a picture of 1280 x 800 and prints the adapter. It needs an adapter but no display. A software driver is enough, for example Mesa lavapipe with `WGPU_BACKEND=vulkan`.

For a page of your own, use [`@tria-rs/web`](../../packages/tria-web/README.md). The small demo of this crate needs WebGPU:

```sh
rustup target add wasm32-unknown-unknown
cargo install wasm-bindgen-cli --version 0.2.105 --locked
./build-web.sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory web
```

## Use from Rust

Keep one renderer for all frames. `pollster` can drive the future on native targets.

```rust
use tria_render::Frame;
use tria_wgpu::{GpuError, Options, Renderer, RenderedImage};

async fn capture(frame: &Frame) -> Result<RenderedImage, GpuError> {
    let mut renderer = Renderer::headless(Options {
        sample_count: 4,
        ..Options::default()
    }).await?;
    renderer.render_to_rgba(frame, 1280, 720)
}
```

- `render_to_rgba` waits for the GPU. The bytes are tightly packed, top row first, with sRGB color and linear alpha. It exists on native targets only.
- **Window or canvas:** pass an `Arc<winit::window::Window>` or `wgpu::SurfaceTarget::Canvas(canvas)` to `Presenter::new(target, width, height, options).await`. Call `resize` with physical pixels. `render(&frame)` returns `Ok(None)` when it skips a frame, for example at size zero. A lost surface is set up again once, a lost device needs a new presenter.
- **Browser backends:** build with the feature `webgl` and call `Presenter::new_with_backends` to get WebGL2 where WebGPU is missing.
- **Texture of your own:** use `Renderer::headless_with_format`, make a texture with `renderer.device()` and call `render(&frame, &texture)`. The format is 8-bit RGBA or BGRA, with or without sRGB.
- **Native packed clearcoat factors:** `render_with_clearcoat_factors` admits explicit original-draw requests on a bounded ordinary static Full1/Full4 orthographic direct-light frame. Each borrowed linear RGBA8 nearest level-zero source multiplies authored clearcoat amount by red and roughness by green before the existing clamp. Primary or complementary coordinates, transform and source wrap are explicit; B/A and source view UV metadata do not select the chart. All original primary UV streams and the five ordinary untextured-slot transforms must also remain within the conservative finite chart bound; bounded nondefault transforms are allowed. Unbound ordinary draws remain ordinary. Empty requests delegate unchanged; nonempty requests on Tier1 and unsupported authored profiles are typed denials. The route bounds 256 draw requests, 16 MiB of unique source Arc logical RGBA8 payload and 4,194,304 logical target pixels, not physical VRAM or aggregate renderer cache. A backend failure can invalidate its staged cache; a submitted caller target is not rolled back. No portable material field, shader ABI, Web API or arbitrary r188 BRDF parity is claimed.
- **Native smooth-screen absorption:** `render_with_screen_refraction_absorption` explicitly applies linear RGB Beer factors to the existing admitted native Full1 HDR screen-transmitted sample only. For positive finite distance and nonnegative finite ray length, the factor is `color^(ray_length / distance)` per channel; zero path or positive infinite distance is exactly neutral. The old bounded color/depth snapshot, guarded straight/exit choice, single glass draw and separate reflection/direct/IBL equations remain. Valid unsupported scenes, Full4 and Tier1 return the existing no-optical/legacy fallback, never switch modes. Invalid medium, frame or target settings are denied before caller-target writes; a consumed backend diagnostic also invalidates strict completion. An observed error after submission is not rollback. This is an opt-in screen approximation, not general authored volume thickness, multilayer transmission or full Three.js parity; ordinary rendering, portable material and Web APIs do not change.
- **Native direct diffuse roughness:** `render_with_diffuse_roughness` selects original static opaque Physical draws on the bounded native Full1/Full4 orthographic direct-light profile. Each represented scalar in [0, 1] optionally multiplies the borrowed linear nearest level-zero red channel on an explicit primary or complementary chart with bounded transform and source wrap. G/B/A and source UV-view selection are ignored. At or below 1e-7 the selected diffuse lobe is Lambert; above it the private direct lobe uses EON directional/average compensation and the existing direct Fresnel/metallic share. Existing GGX roughness, unbound draws and ordinary/WASM material packing remain unchanged. Empty requests delegate; nonempty Tier1 or unsupported profiles are typed denials. Logical limits are 256 requests, 16 MiB unique source Arc RGBA8 bytes and 4,194,304 target pixels, not VRAM or a global cache cap. Scalar-only requests allocate no source texture. Errors detected before submission leave the caller target untouched; observed submission errors are not rollback. This is an explicit direct-light profile, not full Three.js BRDF/IBL parity or a physical GPU timing claim.
- **Native indirect IBL occlusion:** `render_with_ibl_occlusion` selects original static opaque Standard/Physical draws on the bounded Full1/Full4 orthographic authored HDR profile. It uses the existing authored linear nearest single-level AO texture red channel, strength, primary or complementary sampling chart, transform and wrap. Diffuse visibility uses a color-dependent multi-bounce factor; specular visibility additionally uses view-normal angle and existing GGX roughness before a separate multi-bounce factor with the original F0. SH/cubemap/BRDF sampling, direct light, emission, all unselected draws and ordinary rendering retain their routes. No duplicate AO texture or extra material binding is needed. Empty requests delegate; nonempty unsupported profiles/Tier1 return typed errors. All authored draws and AO sources are bounded before caller-target submission: 256 selected requests, 16 MiB unique decoded AO Arc logical RGBA8, 4,194,304 target pixels and 1,048,576 authored HDR pixels; existing strict HDR source/range checks also apply. Strict native completion observes backend errors; a submitted caller target is not rolled back. This opt-in indirect approximation is not full Three.js BRDF/PMREM, cross-device transfer, Web API, physical memory or speed parity.
- **Native fabric sheen maps:** `render_with_sheen_maps` explicitly selects original static opaque Standard/Physical draws on the bounded Full1/Full4 orthographic direct-light profile. Independent borrowed nearest level-zero maps multiply authored sheen roughness by linear alpha before the existing floor, and tint by decoded linear or sRGB RGB. Primary or complementary coordinates, transform and source wrap are explicit per slot; the source view UV metadata does not choose the chart. Other direct lobes, unbound draws and ordinary/WASM material packing stay on their previous routes. Empty requests delegate; nonempty Tier1, unsupported surfaces and profiles are typed denials. Limits are 256 requests, 16 MiB unique logical source Arc RGBA8 bytes across both slots (one shared Arc counted once), and 4,194,304 target pixels, not physical memory or aggregate cache limits. Portable denials precede caller-target submission; strict native completion reports observed backend errors without rollback of a submitted frame. This is mapped input to Tria's existing direct cloth approximation, not full Three.js Charlie/Neubelt or IBL parity.
- **Native display capture:** on the Full1 sRGBA8 profile, `capture_display` returns a private completed GPU color attachment. `render_with_display_maps` samples it on explicitly bound static unlit draws, without copying its image to the CPU. See [scope and denials](../../docs/GPU_DISPLAY_CAPTURE.md).
- `check_errors()` reports a lost device and errors that arrive later. On the web that can be a later call.

## Two tiers

`Renderer::tier()` tells which one runs. `Options::force_tier1` chooses the second one on any adapter.

| | `WebGpuFull` | `WebGl2Downlevel` |
|---|---|---|
| Adapters | Vulkan, Metal, DirectX 12, WebGPU | WebGL2, OpenGL ES, and others with fewer than four storage buffers |
| Data in shaders | storage buffers | textures |
| Samples per pixel | 1 or 4 | 1 |
| Temporal smoothing, screen-space reflections, volumetric fog | yes | no. Volumetric fog becomes exponential fog |
| Everything else in a frame | yes | yes. Bloom needs a 16-bit float target |

### Explicit native anisotropy maps

`Renderer::render_with_anisotropy_maps` accepts borrowed `GpuDrawAnisotropyMap` requests for original draw ordinals, separately from ordinary material rendering. A linear nearest single-level RGBA8 source uses the normalized signed RG8 direction, B times the authored anisotropy strength, and ignores A. An independent primary/complementary chart and bounded transform honor source wrapping; source view metadata is not used. The existing authored handed tangent frame, rotation and direct anisotropic BRDF are retained. Explicit zero or unexpectedly unusable represented basis uses the existing isotropic lobe on the selected fragment, never derivative axes. Empty requests delegate to ordinary rendering, including Tier1.

Nonempty requests require the native Full tier (1 or 4 samples), neutral conventional unjittered orthographic direct-light static opaque Standard/Physical surfaces, well-conditioned positive affine models and per-triangle authored normals/tangents with consistent hand. Unbound ordinary unlit occluders are allowed. No authored texture/normal map, competing lobe, environment, shadows, deformations or extra post effects in this profile. The single-layer single-mip sRGBA8 caller target, 256 requests, 16 MiB unique logical source Arc bytes and 4,194,304 target pixels are bounded. Typed portable denials precede submission; observed native backend completion errors do not promise rollback. This scope tests whole same-profile images on the software Vulkan CPU adapter, with direct scalar-baked reference and unchanged ordinary/retained controls, not physical throughput, VRAM, arbitrary-adapter or complete r188 BRDF parity. No portable material or Web API change.

### Explicit native view-depth fog

`Renderer::render_with_view_depth_fog` accepts `GpuDrawViewDepthFog` requests for original draw ordinals, independently from the ordinary frame fog. The selected bounded Smoothstep or Exp2 profile uses positive perspective-correct view depth; unbound draws retain their original radial fog or ordinary Unlit bypass. The selected RGB is mixed continuously in extended sRGB, without preclamping positive HDR, then decoded into the existing linear HDR intermediate. Alpha, depth, coverage, ordinary direct GGX and post-transfer remain unchanged. Both signed zero densities suppress the selected fog; empty requests delegate to ordinary rendering, including Tier1.

Nonempty requests require the native Full tier (1 or 4 samples), a conventional coherent unjittered orthographic or perspective camera, static single-sided opaque untextured Unlit/Standard triangle draws with positive well-conditioned models, bounded authored UVs and strictly positive interior represented clip depth at every original vertex. Linear unit exposure, no extra post effects, ambient/IBL, competing lobes, shadows, skinning or morphs; direct directional light is bounded per total RGB channel, and ordinary legacy fog must also be bounded. The caller target is single-layer, single-mip, single-sample renderable sRGBA8. Bounds are 256 requests, 1,048,576 original frame vertex occurrences, 3,145,728 index occurrences and 4,194,304 output pixels. The private scalar uniform is 32 logical bytes per distinct frame-local group, with no additional source texture. Typed portable denials precede caller-target submission; observed native backend completion errors do not promise rollback. This isolated default-sRGB/view-depth convention corresponds to the tested Three.js r188 fog equations, not arbitrary renderer parity or physical GPU performance. No portable material or Web API change.

### Explicit native indexed flat shading

`Renderer::render_with_flat_shading` accepts `GpuDrawFlatShading` requests for original draw ordinals independently of ordinary authored normals. Selected static Standard and Normal triangle draws use the existing geometric world-position fragment derivatives, with ordinary camera-facing orientation and cull/depth order. Unbound draws, original immutable indexed meshes, base texture/UV and vertex colors, ordinary GGX and output transfer remain unchanged. A contiguous selected span uses a private fragment pipeline with the exact ordinary binding layout; no duplicated geometry, new texture, new buffer binding, or public material flag. Empty requests delegate to ordinary rendering, including Tier1.

Nonempty requests require the native Full tier (1 or 4 samples), a coherent unjittered orthographic camera with positive bounded scales, Linear unit exposure and bounded direct directionals. The static opaque profile allows decoded nearest single-level opaque base maps and opaque vertex colors, bounded authored transforms and positive well-conditioned models. It rejects uncertain or edge-on triangles, clipped/unbounded original vertices (including unreferenced ones), normal maps, competing lobes, shadows, additional post effects, skinning, morphs, and non-triangles. All original draws, including hidden/unbound, are validated. The single-layer/mip/sample renderable sRGBA8 target has axes at most 2048; request limit 256, 1,048,576 original draws and vertex occurrences, 3,145,728 index occurrences, and 16 MiB unique logical decoded source bytes. These are admission bounds, not physical memory or performance measurements. Portable denials precede submission; observed backend errors after submission do not promise rollback. This corresponds to the tested geometric-flat material semantics of Three.js r188, not general renderer parity, and has no Web API change.

### Explicit native world-space section volumes

`Renderer::render_with_world_clip_volumes` accepts borrowed `GpuDrawClipVolume` bindings to original draw ordinals. Each selects one to six finite world planes with a bounded maximum absolute normal component in [1/256, 16] and constant magnitude at most 256. `GpuClipKeep::All` keeps the intersection and `GpuClipKeep::Any` the union of represented half-spaces `dot(normal, world_position) + constant >= 0`. The boundary, including either signed zero, is inside. A distinct private Full fragment shader discards excluded fragments after the ordinary implicit derivative operations and before color or depth writes. It uses the unchanged perspective-correct world-position interpolation at fragment center (including Full4); this does not claim per-sample clipping, clipped shadow maps, caps or arbitrary clipping parity. Unbound draws keep their existing pipelines, original indexed meshes, material, texture/UV and vertex colors, depth order and lighting. Empty requests delegate to ordinary rendering, including Tier1.

Nonempty requests require native Full1/Full4, a coherent conventional unjittered orthographic or perspective camera with bounded positive scales, Linear unit exposure, bounded directional light and static opaque Unlit/Standard triangles with well-conditioned positive affine models. Every original vertex, even unreferenced, must be strictly interior in the positive-W homogeneous frustum; projected triangle area must be nondegenerate and certified. Hidden/unbound original occurrences are validated too. The profile allows opaque nearest decoded single-level base maps and opaque vertex colors with bounded UVs but excludes normal maps, competing lobes, environment, shadows, fog, skinning, morphs, overlay and extra post effects. Single-sample, single-layer/mip, renderable sRGBA8 caller targets have axes at most 2048. Caps: 256 requests, 1,048,576 original draws and vertex occurrences, 3,145,728 index occurrences, and 16 MiB unique logical decoded source Arc bytes. The private 112-byte uniform is frame-local and deduplicated by exact coefficient bits and ordinary texture keys; it is not a physical VRAM estimate. Portable denials precede caller-target submission; observed backend failures after submission do not promise rollback. No portable material or Web API change and no physical performance claim.

### Explicit native vertex displacement maps

`Renderer::render_with_displacement_maps` takes `GpuDrawDisplacementMap` requests bound to original draw ordinals. Selected indexed vertices use independent nearest decoded Linear RGBA8 level-zero red, an explicit primary or retained complementary chart and bounded transform, signed scale and bias (each in [-1, 1]), and the normalized authored local normal. The private vertex entry changes only local position before the ordinary model/view/projection; existing shading and authored streams are retained, with no CPU per-vertex height sampling or displaced mesh copy. Unbound spans retain their ordinary pipelines. Empty requests delegate to ordinary rendering, including Tier1.

Nonempty requests require native Full1/Full4, a conventional coherent unjittered orthographic camera, Linear unit exposure and bounded directional light, static opaque indexed Unlit/Standard triangles with positive well-conditioned models, finite bounded authored charts/positions/normals and a conservative strict positive-W interior witness for every possible red value and every original vertex (including hidden, unbound and unreferenced vertices). The profile permits opaque nearest decoded single-level primary base maps and opaque vertex colors; it excludes normal maps, other competing lobes, shadows, ambient/IBL, local lights, fog, overlay, extra post effects, skinning and morphs. The single-layer/mip/sample renderable sRGBA8 target axes are at most 2048. Caps are 256 requests, 1,048,576 original draw/vertex occurrences, 3,145,728 index occurrences, 1,048,576 texels per source and 16 MiB unique logical decoded source Arc bytes (base and height combined). Original mesh/cache identity and frame-local private 32-byte binding keys are retained; logical entries and upload counts are not physical VRAM or latency measurements. Portable denials precede target submission; observed backend failures after submission do not promise rollback. This bounded local red/normal displacement equation corresponds to the tested scope of Three.js r188, not full renderer, tessellation, shadow, arbitrary texture/filter, physics, picking or Web parity.

## What it draws

- Matrices are column major, and clip depth goes from 0 to 1. Back faces are culled unless the material is `double_sided`.
- Materials have base color, normal, metallic-roughness, occlusion and emissive maps, each with its own transform. All models of `ShadingModel` work, also shader graphs, which only the GPU runs. Textures get mipmaps and are always filtered.
- The sun has up to four shadow cascades from `Stage::csm`, which the CPU renderer reads too. Up to 4 spot and 2 point lights cast shadows. `Options::shadow_size` adds one map over the whole scene for frames without `csm`. Only the GPU draws it, and it is 0 by default.
- Point and spot lights are sorted into clusters of the view if the camera has a perspective projection. Rectangular and extra directional lights reach every pixel.
- Skins and morph targets run in the vertex shader.
- Opaque and masked draws with the same mesh and textures are one instanced draw, even if their colors differ. Blended draws are sorted by the distance of their centers and drawn one by one, without writing depth or casting shadows, so surfaces that cross each other can show in the wrong order.
- Lighting is computed in linear color, samples are resolved before the image effects, and the last pass writes sRGB. `unlit` surfaces and the background are not tone mapped.
- `Renderer::plan()` lists the passes in the order in which they ran. Passes that do not overlap share textures.
- Meshes and texture views stay cached as long as their source `Arc` is live. `clear_cache()` drops them at once. Ordinary decoded nearest and explicit linear level-zero views with one stored mip may share one GPU storage allocation when they have the same live immutable RGBA backing, dimensions and color encoding. Distinct samplers, logical view identities, material bindings and draw batching remain independent. Separately allocated equal pixels, different encodings, compressed data, stored/generated mip chains and baked-first allocations retain their existing paths.
- `Stats` counts what a frame submitted. `resident_textures` counts logical cached views; `texture_uploads` counts actual uploads (zero for reuse of already resident shared storage). These are not measurements of physical VRAM or performance.

## Limits

- Sample counts are 1 and 4.
- Culling happens on the CPU. There are no indirect draws and no occlusion queries.
- Ordinary `transmission` lowers the alpha of a surface and adds light from the environment. It does not bend what is behind it. The explicit bounded screen-refraction routes above are separate.
- Metals, normals and shadows agree with the CPU renderer within the tolerances in `tests/`, not bit for bit.

## Verify

```sh
cargo fmt --check
cargo clippy --locked --all-targets --all-features -- -D warnings
cargo clippy --locked --target wasm32-unknown-unknown --features demo --lib -- -D warnings
cargo clippy --locked --target wasm32-unknown-unknown --features webgl --lib -- -D warnings
cargo test --locked --all-features
cargo test --locked --all-features -- --ignored --test-threads=1
```

The first test command needs no adapter. It checks the shaders with naga, also in their WebGL2 form, the layout of uniforms and the order of passes. The second one needs an adapter and compares pictures of the GPU with the CPU renderer. On a tier 1 adapter the tests of tier 0 say that they did not run. `node tests/browser.cjs` opens the demo above in Chromium with Playwright.
