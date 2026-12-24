# Post-processing bind groups have graph lifetime

The post-processing passes sample input views from the current render graph,
permanent fallback textures, and (for TAA) one of two persistent history textures.
Their layout, uniform buffer and sampler are stable. A render target (including
the browser swapchain) is an output and never participates in these cache keys.

`PostBindGroups` caches both the four-view post input descriptor and the SSAO
depth descriptor. The keys include the actual layout, buffer, sampler and ordered
view handles, as applicable. The post binding starts at zero and spans exactly
one `PostUniformV4`; **per-pass dynamic offsets remain dynamic**. SSAO's depth
binding index distinguishes single-sample from multisampled variants.

The cache cannot accumulate past frame-graph resources: it is cleared when the
transient pool is replaced, a new TAA history pair is allocated, or `clear_cache`
is called. Within a stable graph, the finite set of post input tuples is bounded
by the executed passes and at most two TAA history views. Old resource handles
do not extend the lifetime of a retired graph. `invalidate_temporal_history`
does not allocate different views and is not a resource invalidation.

This optimization deliberately leaves the advanced SSR/TAA resolve, velocity,
volumetric and lens/motion/outline effect descriptors unchanged.

## Verification

Native adapter-required regressions (full 1× and 4×, forced downlevel):

```sh
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --lib post_residency_tests -- --ignored
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --test red_r8_post_control -- --ignored
```

The first test checks actual group handle identities and bounded history
reuse, including explicit cache clear, graph transitions and resizing.
The second checks exact GPU readback pixels with the same lifecycle controls.
[Both optimized tests passed](evidence/native_post_groups_r8.json);
the second also passed on the pre-optimization renderer.

Repeatable Chromium WebGPU browser resource gate:

```sh
tsc -p packages/tria-web
node scripts/verify-webgpu-post-cache.cjs
# Same-profile exact full-image comparison to the checked-in baseline:
node scripts/verify-webgpu-post-cache.cjs --compare docs/evidence/webgpu_post_groups_baseline.json
# With the pre-fix built package served from an isolated checkout:
node scripts/verify-webgpu-post-cache.cjs --baseline
```

The [44-frame baseline](evidence/webgpu_post_groups_baseline.json) uses real
Chromium 156.0.8078.79 on the software Vulkan profile described in
[WebGPU lifecycle](WEBGPU_LIFECYCLE.md). It instruments actual WebGPU calls,
including resource identities and exact binding descriptors; waits for GPU
completion each frame; and stores the full screenshot RGBA SHA-256 for each
of seven phase endpoints.

| Phase | Baseline post + SSAO creations | Optimized gate expected |
| --- | ---: | ---: |
| Neutral (6 frames) | 6 | 1 |
| Cinematic (6 frames) | 72 | 9 |
| Moving object with same cinematic graph (6 frames) | 72 | 0 |
| Advanced effects, including TAA (8 frames) | 96 | 10 |
| Resize of advanced graph (6 frames) | 72 | 10 |
| Neutral again (6 frames) | 6 | 1 |
| TAA alone (6 frames) | 6 | 2 |
| Total | 330 | 33 |

The proposed reduction is 297 redundant group creations (90% in this workload).
The browser gate requires the expected optimized counts and checks that the
software-rendered canvas remains nonempty. With the comparison flag, every
phase's whole raw screenshot hash must match the same-profile baseline, not
just one sampled pixel. No general hardware FPS or cross-browser speedup is claimed.

## Integrated R8 actual browser result

The [44-frame integrated browser gate](evidence/webgpu_post_groups_r8.json)
passed on the regenerated R8 WebGPU WASM. Bind-group creation totals are exactly
those in the optimized column above, **330 to 33** (90% fewer).
Each of the pure TAA graph's first two frames creates one group for the
alternating history input, then none thereafter. The same cinematic graph
with object rotation creates zero post/SSAO groups, and the resized graph
creates its new fixed set once.

Every one of the seven full-screen raw RGBA SHA-256 phase hashes and every one
of the 44 draw/residency-stat samples matched the pre-fix baseline exactly.
We independently reran that baseline on rebuilt R7 before optimization; it
also produced 330 targeted allocations and identical image hashes. Exact
binary and verifier hashes are recorded with the results.
