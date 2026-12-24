# R32 raw BLEND depth and ordering contract witness (prepared only)

This is test-only source against exact final-bound R31 candidate
`48734171d9287bd3a319a27a0b11ced4e0eda9f5`, tree
`dd6c26a5e605e3906733bafdc46f22157b8743f3`. At proposal time it
has **not been compiled, formatted with rustfmt, or executed**. Actual
new runs = 0. No production edit, shader change, gate relaxation or
observed red/green claim. Execute only after parent authorizes the
guarded baseline following the final R31 mandatory gate.

The exact candidate renderer source retains these method/pipeline blobs:

- `tria-render/src/raster.rs` `7919d6f777b90b292153f925487c03641e825ee0`
- `tria-render/src/frame.rs` `7e1e7dc245af75bde5821825b199d6ceaf7d03cc`
- `tria-wgpu/src/pipeline.rs` `604b7230266b5ee01ede2f46ec0b373f709b18bd`
- `tria-wgpu/src/scene.rs` `589468416023eede928c3fa02d5226dadde05676`
- `tria-wgpu/src/gpu.rs` `742ecc485d8de39883ad7b17bf6bc0300851303f`
  (R31 addition confined to an existing native test module).
- `tria-wgpu/shaders/clustered_pbr_v5.wgsl`
  `eb1b0f0218603e0755b25ce76423860b5df15032`.

Current architecture documents transparent source-over depth testing
without writes. R26 explicitly excluded depth-write/sort parity for
translucent raw primitives. Source predicts CPU raw lines and points write
depth at alpha >=.999 even for explicit BLEND, while GPU standard raw
LineList/PointList pipeline writes depth for every fragment, including
zero-alpha BLEND (the shader outputs alpha, not a discard, except MASK).
GPU raw batches are also submitted before the existing sorted standard
triangle/flat blended list. These are source predictions; a test failure
at compile/fixture-control time is not behavior evidence.

## One native target, two tests

- Viewport 64x64, neutral Linear display and black opaque clear; no
  external fixture, shader, image, comparator, or include path.
- Raw line endpoints project to pixel centers 8.5 and 56.5, y=32.5, with
  an exact dyadic NDC construction and 48 integer-spaced DDA intervals;
  point projects to pixel center (32.5,32.5). This avoids the separate
  fractional-DDA duplicate-sample concern. It does not require CPU and
  native hardware line/point coverage to match each other.
- Strongest predicted red: fully invisible explicit raw BLEND alpha=0
  at z=.25. Zero color contribution alone is tested, then a later
  depth-tested green diagnostic line at z=.5 must equal the same image
  using Always overlay. With no underlying opaque geometry, dropping
  transparent depth writes is necessary; invisible raw cannot occlude
  debug. Actual positive common coverage is established using opaque
  raw and debug-only controls, not an assumed native sample location.
- Both line and point at alpha0/.5/.999/1: complete RGBA tested versus
  Always reference, raw/combined direct CPU depth all clear. Opaque raw
  must block later debug, MASK(0) accepted with authored alpha0 must
  equal opaque raw, rejected MASK must equal debug-only, a separate
  nearer opaque plane still blocks the raw BLEND. These controls remain
  strict and all run before final contract assertion.
- Order: proper perspective eye at z3 with exact unit focal length,
  raw/plane depths2/4, red near and blue far, both authored opacity .5,
  nonintersecting planes, far source precomposed over black. Compare
  complete image to same-backend reference using identical far geometry,
  opaque linear blue .5 (equivalent to isolated far blue BLEND(.5) over
  black), followed by unchanged near red BLEND. For both near raw vs far
  triangle and swapped far raw vs near triangle, check reversed input
  declaration order after Frame.sort, nonzero actual red/blue center
  overlap, direct CPU depth clear for original both-blended scene. The
  reference can write far depth; near red is strictly nearer, so color
  equality remains expected. GPU Full4x partial sample coverage is
  compared to the same hardware geometry reference, not an assumed
  CPU pixel mask or fixed sRGB byte tolerance.

## Later exact baseline commands (not run now)

```sh
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features \
  --test r32_raw_blend_depth_order cpu_raw_blend_depth_and_order \
  -- --exact --nocapture --test-threads=1

# Under an explicitly configured native software Vulkan ICD:
TRIA_R32_REQUIRE_SOFTWARE_VULKAN=1 WGPU_BACKEND=vulkan \
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features \
  --test r32_raw_blend_depth_order gpu_raw_blend_depth_and_order \
  -- --exact --ignored --nocapture --test-threads=1
```

For a hosted explicitly software-Vulkan lane, set VK_DRIVER_FILES and
VK_ICD_FILENAMES to the one actual lavapipe ICD and record actual adapter
name, driver, backend, device type, HDR target, tier, sample count, toolchain
and exact checkout/tree. The optional env assertion checks Vulkan and
actual CPU adapter type; do not assume fallback from requested flags.
Record all stdout/exit statuses. Strict format/Clippy from the actual
available Rust toolchain before corrected final source gate; no local
formatter/toolchain provision in this prepared object.

Expected baseline signature to establish, not yet observed:

- CPU: 2 positive CONTROL rows; all 8 DEPTH rows (line/point × four alpha
  bit patterns), 4 ORDER rows (line/point × near/far raw). Source predicts
  alpha0/.5 depth good, explicit alpha1 and possibly .999 wrongly write
  CPU depth; the contract requires zero writes for every BLEND case.
- GPU: 3 actual ADAPTER rows (Full1x, Full4x, Tier1-1x), 6 CONTROL rows,
  24 DEPTH rows, 12 ORDER rows. Invisible alpha0 must contribute zero
  color, yet source predicts nonzero debug_diff from erroneous depth
  write in each actual common coverage line/point case. Fractional,
  .999 and alpha1 also predicted wrong depth. Near raw vs far plane
  predicted wrong compositing; merely disabling depth writes would still
  blend in reverse order. Swapped case is an order positive control.
- Baseline success is collecting all these unique row sets with positive
  controls, then named Rust test failure at final
  R32_RAW_BLEND_CONTRACT_RED assertion, not a compile error, missing
  output, assertion on invalid fixtures, or unrelated failure. Do not
  require an invented per-pixel count or exact hardware-dependent
  discrepancy magnitude; retain observed values. CPU/GPU tests complete
  cases before their final contract assertion. GPU depth is na (not read),
  not a skipped adapter test.
- Future corrected acceptance: actual all named tests succeed, all DEPTH
  debug_diff=0, direct CPU raw/tested/always depth writes0, all ORDER diff
  and reversed_diff=0 and direct original CPU depth writes0; all original
  Opaque/MASK/near blocker/debug/positive overlap/depth controls still
  exact, actual modes and zero asynchronous errors. Preserve existing
  R26/R27/R29/R31 exact controls; no new broad parity/ordering claim.

Possible narrow correction afterward only if actual behavior witnesses
confirm: distinguish raw Opaque/MASK strict-Less/write from raw
alpha_blended strict-Less/no-write on CPU. Add standard raw transparent
pipeline variants sharing the existing fragment shader and indexed/morph
paths, merge only raw alpha_blended draws into existing stable sorted
standard blended list using existing BatchKey.topology; select transparent
pipeline by topology, preserving opaque/MASK order/alternate buffers,
posed-center approximation, depth tie semantics and existing material
alpha rules. Raw optical-transmission-only is not alpha_blended. Do not
expand scope to custom shaders, splat transparency ordering, DDA coverage
or new OIT. Depth-only fix is insufficient if order witness still fails.
