# GPU pass-private uniform upload admission

The native renderer always updates global, CSM and IBL uniforms. Five other
per-frame uniforms are private to optional consumers. They only need current
bytes on frames that actually draw those consumers:

| Upload | Bytes | Effective consumer |
|---|---:|---|
| Custom frame | 112 | Prepared custom opaque or transparent draw, or debug lines |
| Splat viewport | 16 | Nonempty prepared projected splat stream |
| Plain particle camera | 96 | Prepared particle batch without a texture |
| Textured particle camera | 96 | Prepared particle batch with a texture |
| SSAO | 160 | Validated SSAO setting, the same flag used by the render graph |

All active consumers still receive current per-frame data. Mixed particle
batches update both buffers. Empty or culled streams do not cause an upload.
No cross-frame equality cache, public API, shader ABI, allocation or render
graph topology change is used.

## Native witness

The ignored test `gpu::r48_uniform_tests::r48_optional_uniform_uploads_follow_actual_active_passes`
uses genuine software Vulkan submission and synchronous RGBA readback, with
Full 1x, Full 4x, and forced downlevel 1x on the same software adapter family.
Run against an explicitly selected software Vulkan ICD:

```sh
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --lib \
  gpu::r48_uniform_tests::r48_optional_uniform_uploads_follow_actual_active_passes \
  -- --ignored --exact --nocapture
```

Ten fixture states at two sizes and two camera/time settings in three modes
give 60 rows, each preceded by an actual inactive frame. Every ordinary result
must match the same-device forced-all-upload reference's complete RGBA,
draw statistics and compiled graph. Positive visible custom, particle, splat,
debug-line and SSAO controls prevent inactive images from passing vacuously.
Every observed required payload is checked against the current frame and its
packed fields; toggling active consumers must refresh the changed bytes.

On Mesa llvmpipe 25.0.7 (Vulkan CPU adapter), the pre-correction fixture
executed 600 optional ordinary writes / 57,600 bytes. The corrected run
executed exactly 54 required writes / 5,376 bytes, with no spare writes and all
54 retained payloads matching the original actual bytes. These totals cover
only the 120 ordinary inactive/control and target submissions in this authored
matrix (not the additional always-upload reference or SSAO-off draws). The
corrected fixture's image comparison is against its same-device force-all
reference, not a separate cross-run stored screenshot comparison.

The reduction is in actual queue API call count and payload bytes for this
particular native fixture. It is not a latency, throughput, physical GPU,
cross-backend image-parity, or browser performance claim. On browser WebGPU,
wgpu's upload implementation also copies data to a JS buffer before the native
queue call. A separate native browser observer, exact bound artifacts and
paired timings are required before claiming an observed browser improvement.
