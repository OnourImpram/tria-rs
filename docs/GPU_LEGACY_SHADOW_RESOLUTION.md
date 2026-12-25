# Legacy GPU shadow resolution: one effective texel size

The legacy GPU-only `Options.shadow_size` / SDK `shadowMapSize` option is fixed
when the renderer is created. It is distinct from the scene's explicit
`CsmSettings` (`enableCsm()` in the SDK). A request of zero disables the legacy
sun shadow. **Positive requests below 16 use 16 texels per side**, matching the
physical minimum of the existing render graph. The renderer normalizes the
option once at actual adapter construction, so the device checks, default and
active graph allocation, legacy caster-fit matrices, reciprocal texel step,
world-space texel size and shared local shadow views all use the same effective
resolution. Device restoration consumes the same option path. The explicit
CSM setting is unchanged; it already validates a minimum resolution of 16 and
owns its own texel math. A zero legacy option still leaves separately enabled
local-only shadows at their existing default resolution.

## Evidence before normalization

The [actual browser baseline](evidence/webgpu_legacy_shadow_resolution_baseline.json)
uses the exact generated R12–18 artifact `45e6385`, Chromium 156.0.8078.79 and
software Vulkan WebGPU. It instruments native `GPUDevice.createTexture` for
physical depth-array dimensions and `GPUQueue.writeBuffer` for the 1,600-byte
`Tria CsmUniformV5` payload (reciprocal-resolution field at byte 280). It then
fences the native submitted work and records the complete visible 160×160 RGBA
screenshot, plus three analytic receiver sample positions. Both the caster
and receiver remain visible when casting is switched off, making that image a
strict cast-off control, not a different geometry scene.

| Requested legacy size | Actual physical side | Packed reciprocal resolution | World texel size | Shadow / clear / outside receiver red sample |
| ---: | ---: | ---: | ---: | --- |
| 0 | No shadow array | 0 | 0 | 203 / 203 / 203 |
| 8 | 16 | **0.125** | 0.06250823 | 67 / **195** / 203 |
| 16 | 16 | 0.0625 | 0.03125412 | 67 / 203 / 203 |
| 32 | 32 | 0.03125 | 0.01562706 | 67 / 203 / 203 |

All eight actual fenced cast/bare frames were nonblank and had the same two
visible instances. With casting off, all four complete image hashes match size
zero exactly. Sizes 16 and 32 produce real visible shadows and different full
image hashes. The 8 and 16 maps were physically identical, but the old 8
uniform step was twice the physical texel step; the two complete images differed
and the nominally clear receiver sample darkened from 203 to 195. This is a
measured rendering discrepancy under a real native browser graphics API, not
an estimate of shadow quality or hardware speed.

## Verification

```sh
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --lib legacy_shadow_size_uses_physical_minimum_for_prepared_texel_math
# Regenerate Web GPU WASM and build the TypeScript SDK first; use the same
# Chromium software Vulkan profile as docs/WEBGPU_LIFECYCLE.md.
node scripts/verify-webgpu-legacy-shadow-resolution.cjs --compare docs/evidence/webgpu_legacy_shadow_resolution_baseline.json
# Replay the old behavior using an isolated built pre-normalization package:
TRIA_PACKAGE_DIR=/path/to/pre-r20/packages/tria-web node scripts/verify-webgpu-legacy-shadow-resolution.cjs --baseline
```

The source regression checks zero, the boundary and sub-minimum requests, valid
larger input, exact packed equality for 8 and 16, separate explicit CSM
settings, and the shared local light shadow resolution with zero legacy size.
The actual browser gate requires 8 and 16 to allocate the same physical map
**and** produce identical packed uniforms, draw statistics and full RGBA
images; zero, 16, 32 and cast-off images must match the baseline exactly. The [regenerated integrated browser evidence](evidence/webgpu_legacy_shadow_resolution_integrated_r18_21.json)
passes all eight fenced cast/bare frames. Request 8 now has physical side 16,
reciprocal 0.0625 and world texel size exactly equal to request 16. All
allocation/uniform/draw/image values for 8 match the previous valid 16 case;
the clear receiver sample returns to 203. Zero, 16, 32 and all cast-off
images are exact baseline controls. The native unit regression also passes.
