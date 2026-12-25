# R40 test-first: orthographic transparent draw-center ordering

**Test-only candidate: actual renderer runs and native compiles 0.**
This is a source-backed hypothesis with a deterministic oracle, not a verified
render defect or a change to the existing documented eye-distance heuristic.

Parent: `1f5a977e8ba2483683a30eb0477fcaf36140da16`, tree
`66008101d278b87d60c81bd4cd431864d75f2cb4`.

## Ordinary visible witness

Both native renderers currently sort transparent draw centers by Euclidean eye
distance: `tria-render/src/frame.rs` free `sort_key` line 1727 (squared distance),
`Frame::sort` line 2364 and the independent `Stage::collect` call line 3173;
`tria-wgpu/src/scene.rs` line 547 computes distance and line 722 sorts the
standard blended vector. This is an existing center-distance heuristic, not
an exact OIT contract. The proposed improvement, after valid actual red only,
is conventional separate orthographic parallel camera depth.

At 64×64, orthographic X/Y bounds ±4, near0/far4: far blue alpha.5 plane
width3 height2 centered at (0,0,-2.25); near red alpha.5 plane width2 height2
centered at (1.5,0,-2). Both ordinary unlit, no texture/optics, double-sided,
red-only or blue-only, opaque black clear, neutral post and Linear tone map.
Far covers [20,44)×[24,40), near [36,52)×[24,40). Nonintersecting parallel
planes overlap128 pixels, combined coverage512, blue-only256 and red-only128.
Camera eye0 distance² near6.25, far5.0625 gives old near-first order despite
ray-depth order far-first. Independent opaque reference consists of three
disjoint integer-edge panels: far-only blue .5, overlap red .5 blue .25,
near-only red .5. Exact legacy reference swaps overlap to red .25 blue .5.
Independent sRGB codes approximately 188 and 137 (one-code tolerance only for
analytic display reference; **actual same-backend image comparisons exact**).
Desired and legacy references must differ exactly128 pixels; all subject
exclusive and exterior pixels match desired. CPU transparent depth all1 and
worker request1/4 full color/depth equality.

Second eye at x2, view translation -2 and relative X bounds [-6,2] produces
the **exact same represented VP**, .25x + .5 - .5. Eye-distance keys change
(near4.25/far9.0625), so current predicted exact desired there. For each
camera pair the full image difference must equal the desired-reference
difference (128 predicted red or zero corrected) and depth unchanged. Each
pair also has exact rotated rigid orientation (camera right -Z, up +Y,
back +X), using explicit inverse matrices and exact camera-space geometry
rotation. The both-insertion-permutation witness has no ambiguous depth ties
or edge/MSAA mismatch. GPU receives genuinely UNSORTED draws; CPU explicitly
uses Frame::sort.

The separate CPU Stage sorter is also tested: real resource/node bindings,
`extract_with_camera` without any subsequent re-sort. Each unrotated
camera/permutation row performs three actual CPU extractions (cold, settled
and cull false/true), and full images, depth and node ordering must remain
exact across them. This covers the independent Stage free-sort key path.

## Positive controls and guarded inventory

Per direct renderer mode four base witnesses (two orientations × both
insertion orders); four compensated shifted positives; two combined-only
legacy, two nonrigid custom-view with exact same VP legacy, two ordinary
perspective legacy (deliberately keep existing documented metric), two
equal-both-metrics stable-order tie controls, and two opaque depth controls
= **four witnesses,14 positive controls**. CPU Stage adds two witnesses/two
controls, for **6/16** CPU total. Actual GPU three modes Full1×, Full4× MSAA,
Tier1/downlevel1× = **12/42**, three adapter markers. The custom camera
positive is not a custom-material shader test; separate custom drawer
interleaving, optical shading, arbitrary intersecting meshes or OIT are
not claimed or modified by this candidate.

Opaque controls independently require near red overlap and exact CPU
depth .5 near, .5625 far-only, 1 outside; native GPU occlusion image only,
no depth readback claim. Combined-only and nonrigid custom camera keep the
old eye-distance semantics; standard perspective deliberately stays old.
The nonrigid custom camera uses view scale2 X, projection x±8 giving same VP
but canonical parallel eligibility None. Equal-eye/depth tie uses two
coincident depth planes with symmetric centers ±.5; stable last input
defines overlap. True ray-depth ties with different old distances are not
silently labeled old positive. No custom material, interleaving, skin,
morph, shadow, clipping, fog, blend or post-process behavior claim.

Later product correction must update BOTH Frame and Stage CPU key paths
and GPU standard blended list, using one shared canonical eligibility and
signed stable view-depth key; preserve existing posed centers, opaque and
noncanonical/combined/perspective sort. This is a draw-center heuristic
only. Signed depth must not use the old nonnegative float-bit mask; avoid
mixing legacy distance and signed depth scalars in the same group. Actual
baseline before production, no broader claim.

## Exact native selectors

```sh
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --test r40_orthographic_transparency_order cpu_canonical_orthographic_transparency_is_view_depth_ordered -- --exact --nocapture --test-threads=1
TRIA_R40_REQUIRE_SOFTWARE_VULKAN=1 cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --test r40_orthographic_transparency_order gpu_canonical_orthographic_transparency_is_view_depth_ordered -- --ignored --exact --nocapture --test-threads=1
```

True software Vulkan run pins lavapipe ICD and all three actual adapters
(driver llvmpipe, device type CPU, backend Vulkan, HDR Rgba16Float). CPU
and GPU originals must independently retain stdout/stderr, exit, full
complete row inventory, exact reference separation, exact same-VP pair
diff, and intended named terminal. Expected guarded red RC101, CPU left6
and GPU left12/right0, or complete RC0 desired no-gap. Other panic,
adapter/compile failure or partial row inventory is inconclusive.

Strict stdlib guard `scripts/verify-r40-orthographic-transparency.py`
SHA-256 `bb8fa658675b318d6724e72a5f2e9a79d7666d67369ed8c416d706bc21247b1e`. Pure synthetic preflight four complete
red/green classifications and 18 rejected adversarial cases (no renderer
execution). Do not relax any actual guard afterward.
