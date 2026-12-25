# Plain-linear final GPU composite

An effect-free final composite need not read auxiliary post-processing
textures, evaluate multiple shifted samples, or branch among tone maps.
The portable shader adds two small fragment entry points while keeping the
original HDR intermediate, graph, sample count, attachment formats, source
sampler, uniform ring, binding layout, and generic composite.

The host selects the specialization only for a final-target pass whose actual
packed tone mode is linear (3), exposure is exactly one, chromatic aberration,
vignette and grain are zero, and flags exactly match the target's sRGB transfer.
All authored post effects must be off, including unsupported Tier 1 requested
advanced effects; the actual render graph also must have no shadow, bloom,
SSAO, FXAA, temporal/SSR/froxel or lens/motion/outline pass. Default neutral
Reinhard can qualify because lit surfaces already perform the original inline
Reinhard transform and the packed final mode is linear. Every uncertain case
retains the unchanged generic fragment. Explicit exposure one ULP above one
does not qualify. No API, material or geometry layout changes.

The sRGB target entry samples the same HDR view once and clamps RGB. The
plain-unorm target entry also applies the original `linear_to_srgb` helper.
Both preserve sampled alpha without clamping or recomputing it. The original
generic/FXAA and output format choices remain unchanged.

## Actual test-first proof (reconstructed after workspace loss)

This source was reconstructed on exact R44 PR #7 commit
`4c5f6f0bab50547fada38fb4cb25a0ab9bf7e799` (tree
`3bead7eb36b97967c0676df468a9dc19aac11283`) after a cloud reset. The
earlier local R45 patch and its files did not survive; the earlier verified
receipts are historical, not claims that this reconstructed source has
the same commit or byte hashes.

The new test-only local baseline
`3ddc96ed4eb8a10a66b288c656274417f79412bc` first completed 105 native
comparisons on actual Mesa llvmpipe Vulkan (Mesa 25.0.7-2+deb13u1, LLVM
19.1.7), then failed only for the absent 48 specialized target selections.
All 57 generic fallback rows and all actual image/graph/stat/alias controls
passed before the terminal missing-specialization assertion. The shader
baseline likewise completed four expected missing-entry rows (two entries
on two tiers), with six active generic globals and reachable derivative,
sample and load expression counts `[0,5,1]`, then failed only its exact
terminal missing-specialization assertion.

The corrected native proof uses Full 1x, Full 4x MSAA and forced Tier1 1x
across RGBA/BGRA sRGB and plain-unorm output formats, actual HDR
Rgba16Float. All 105 same-device resolved RGBA, full submission statistics,
compiled graph and transient aliasing comparisons are exact. Independent
pixel oracles cover nonopaque clear, clamped HDR, neutral inline Reinhard
and alpha blending (48 selections). The 57 generic fallbacks cover exact
and next-up exposure, chromatic aberration, vignette, grain, ACES, AgX,
Cineon, Neutral, bloom, SSAO, FXAA, TAA, SSR, volumetric fog, DOF, motion,
outlines and shadows, including requested but unsupported advanced Tier1
effects. The native gate checks actual adapter and graph passes, clears
temporal validity before each compare, and does not replace the renderer
with a mock. R44 retained all 57 exact original image/stat controls.

Actual Naga validation of both entries on both tiers reduces six active
fragment globals to exactly `t_color` and `s_linear`, and expression
counts from `[0,5,1]` to `[0,1,0]` in the selected entry's reachable
call graph. The full shader suite includes 22 composed ES 3.00 entry
lowerings; this is shader validation, not a physical WebGL device claim.
The reconstructed source also passed 47 regular renderer unit tests (19
ignored), the four existing native post and 12 existing readback tests,
strict all-target/all-feature Clippy and rustfmt. The existing manifest
warning for optional unused `winit` was reported by Cargo; Clippy exited zero.

```sh
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test wave0_webgl2_spike -- --nocapture --test-threads=1
# Configure a real software Vulkan ICD and WGPU_BACKEND=vulkan.
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --lib \
  gpu::r45_post_tests::r45_plain_linear_post_specialization_preserves_exact_images_graph_and_stats \
  -- --exact --ignored --nocapture --test-threads=1
```

Static reduced operations and native exact output are not a browser
performance result. A same-source, same-scene, quality-equivalent paired
browser comparison must separately record actual submitted entry points,
full output bytes, warmed queue completion and submit timing. Queue-fence
completion is not GPU execution time. No hardware or cross-engine speed
ranking follows from the native checks.
