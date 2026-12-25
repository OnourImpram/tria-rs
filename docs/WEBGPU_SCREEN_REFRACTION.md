# Opt-in native GPU screen-space smooth glass

The native Rust WebGPU renderer can explicitly use the same bounded smooth
dielectric profile as the [CPU reference](CPU_SCREEN_REFRACTION.md). This is a
single-layer screen-space approximation, not general physical volume tracing
or Three.js feature parity. Existing rendering calls keep their established
optical approximation and do not allocate scene snapshots.

```rust,ignore
use tria_render::ScreenRefractionSettings;
use tria_wgpu::{GpuError, GpuScreenRefractionStatus, RenderedImage, Renderer};

fn render_glass(
    renderer: &mut Renderer,
    frame: &tria_render::Frame,
    width: u32,
    height: u32,
) -> Result<(RenderedImage, GpuScreenRefractionStatus), GpuError> {
    renderer.render_to_rgba_with_screen_refraction(
        frame,
        width,
        height,
        ScreenRefractionSettings { ray_length: 0.35 },
    )
}
```

`Renderer::render_with_screen_refraction` similarly targets a caller-owned
compatible color texture and returns submission statistics with the status.
The native synchronous readback above waits for actual GPU completion.
`Applied` reports the selected and submitted route (or completed readback),
not a guarantee that every exit is visible or that any fragment bent. It
includes the logical additional snapshot bytes, not driver memory. Individual
unknown or foreground-obstructed exits use the guarded straight-through
opaque sample; an invalid surface or source can retain the prior optical
shading. `NoOpticalDraw` needs no snapshot. `LegacyFallback` explicitly reports
why the complete unchanged render path was used. Errors are not converted to
successful fallback or a hidden CPU/device switch.

## Supported initial profile

The same allocation-free admission as the CPU reference requires the sole
visible optical draw to be the last visible mesh, with no other transparent
draw or later overlay; it is a static, positively oriented front-sided
triangle mesh, Standard/Physical, transmission positive, alpha-opaque,
untextured nonmetallic sharp dielectric (roughness no greater than .045,
IOR at least one, no extra lobes, skin, or morph). Camera is separate
conventional rigid right-handed orthographic or symmetric perspective, without
jitter. Post is linear at exposure one, with no image effects, fog, outline
or transparent clear. See the CPU reference document for exact admission.

GPU adds full WebGPU tier, effective **1 sample**, actual RGBA16Float HDR
and Depth32Float, usable format copy/binding/render capabilities and sufficient
enabled binding limits. Full 4x MSAA, downlevel tier, HDR8 or insufficient
capabilities use explicitly reported legacy fallback; no sample downgrade.
No browser SDK option or browser refraction verification is introduced in this
native Rust slice. Existing CPU and JS rendering APIs remain unchanged.

## Resource and shading contract

After the existing opaque scene commands (and any authored shadow pass), copy
the whole HDR and depth images to two distinct immutable textures. The sole
glass pass loads the original HDR/depth attachments, retains the existing
strict Less depth test, cull and draw range, and does not write depth. Its
separate, lazy shader/pipeline reads only the copied opaque resources and does
not add bindings to the ordinary generic, static-unlit, or downlevel shaders.
The current pixel or projected exit uses the actual target dimensions and
opaque depth. Reflected direct/IBL radiance and emission remain; valid scene
transmission replaces the environment-through contribution and scales the
diffuse body by the nontransmitted share. The default graph, material ABI,
ordinary draw statistics and selection/caster paths are not changed.

The shared CPU profile's checked 64 MiB logical budget (20 bytes per pixel)
also gates the GPU opt-in. The actual GPU snapshots are 12 bytes per pixel
(8-byte HDR plus 4-byte depth), e.g. 24,883,200 logical bytes at 1920x1080.
The extra copies and glass pass are not an acceleration or FPS claim.
The exclusive R54 static opaque render bundle does not mix with active glass;
ordinary compatible frames can reuse bundles again after ordinary re-admission.
Snapshot bindings are frame-local, not retained in material groups or bundles.

No rough transmission filtering, authored volume thickness, dispersion,
multiple/re-entering glass layers, occlusion beyond available screen data,
arbitrary transforms/cameras, WebGL2 optical scene capture, physical-device
parity, or universal cross-renderer image equality is claimed.

## Actual native visual witnesses

The old-renderer test-only baseline used the existing real GPU renderer
(not a missing-API compile failure). The independent Snell geometry projects
the orthographic exit at pixel 49 rather than 64 and the perspective exit at
59 rather than 64 in the 129-pixel-wide fixture. Following source colors,
reversed tilt, swapped source colors, straight/IOR-one, blocked exit,
foreground and offscreen cases distinguish actual background sampling from
ordinary optical alpha. Positive direct and IBL reflection references and
independent same-GPU linear swatches cover partial tint, environment-through
replacement and normal-incidence Fresnel.

On software Vulkan llvmpipe, Mesa 25.0.7-2+deb13u1 / LLVM 19.1.7, the same-engine
test-first result was 16 of 17 targeted comparisons failing before the feature
and 17 of 17 passing after it. The old direct/IBL reflection reference images
differed at 5,229 pixels each; both corrected comparisons had zero differences
against their same-GPU opaque references. All 21 legacy fallback controls used
the same exact images on actual Full1, Full4 and downlevel1 software modes.
The same software Vulkan run also read back the complete stored product
depth: 122,880 bytes stayed identical, including 14,336 nonclear pixels,
despite 1,472 visible optical pixel changes. The actual exclusive opaque
bundle released and subsequently recorded a new generation, with exact
ordinary/repeated/resize/fault/clear image controls. Full4 and downlevel1
recorded zero snapshot copies, glass draws and snapshot resources. A genuine
shadow receiver changed from [58, 58, 58] unshadowed to [0, 0, 0] shadowed,
and the active-glass image exactly matched the corresponding same-GPU
opaque reference. The largest finite ray length retained the guarded
straight sample.

These measurements are not physical GPU evidence, GPU-vs-CPU bit parity,
browser support or a Three.js image/performance comparison.

Run the actual visual tests on a known software Vulkan adapter; no skipped test
or unsupported adapter counts as measured evidence:

```sh
WGPU_BACKEND=vulkan VK_ICD_FILENAMES=/path/to/lvp_icd.json \
  cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml \
  --test r55_screen_refraction_gpu -- --ignored --nocapture --test-threads=1
```
