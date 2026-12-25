# R35 test-first CPU textured billboard coverage

Source-only candidate. Parent R34 exact bound source `ec776386c8eb1feddf6d395c3bf2e114313c3489`, tree `727e875c65cb1c00dbc0c08e90f29199ea2930cf`. Actual Rust/native runtime = **0** at fixture creation; exact source and analytic bounds checked, no compiler/formatter installed or executed, no branch or workflow launched. This is a proposed regression, not an already observed native result.

## Source-backed candidate

`tria-render/src/raster.rs` blob `25a596f41b1cf7c4646d71bbf205a3dbd43bd95a`, `Band::draw_particles`, uses floor/ceil candidate rectangle bounds and clamps UV to [0,1] without testing a pixel center against the projected quad. A nonblack opaque texture can therefore shade outside the quad. The documented optional texture is sampled across the billboard quad (`frame.rs`, blob `ae7310f93c1af9901ff64b2f899534c02c4a667a`). GPU `particles_v4.wgsl` blob `977bbf8d4980a5eabaa87e2acf47591b4e4adb1d` projects actual corners in [-1,1] (cache.rs unit quad); no GPU change, test, or equality claim here.

## Exact independent native CPU fixture

`crates/tria-render/tests/r35_particle_pixel_center_coverage.rs` uses 64×64, neutral Linear tone mapping, opaque black clear, solid white 1×1 sprite and a red particle in both additive and source-over modes. Independent explicit whole-image RGBA8 and depth oracle, plus actual same-backend ordinary unlit transparent triangle quads with independently authored world position/size and color. The oracle lists integer pixel ranges; it does not sample the particle code or derive colors from its output. Top/left inclusive and right/bottom exclusive, matching triangle edge convention. The nonblack quadrant colors [255,0,0], [0,255,0], [0,0,255], [255,255,0] are explicit independent nearest 2×2 texel values and four separate solid-color triangle quads, not a second billboard or a texture readback. The actual whole image must preserve every covered interior pixel, every depth value and requested one/four-worker result. Effective worker count is not asserted.

| Geometry | Expected covered pixels | Analytic old candidate pixels | Exterior excess |
|---|---:|---:|---:|
| Identity integer center (32,32), radius 2 |16|16|0|
| Identity quarter (32.25,32.25), radius 2 |16|25|9|
| Identity opposite quarter (32.75,32.75), radius 2 |16|25|9|
| Identity half edge (32.5,32.5), radius 2 |16|25|9|
| Left viewport clipped (.25,32.25), radius 2 |8|15|7|
| Right viewport clipped (63.75,32.75), radius 2 |8|15|7|
| Larger quarter, radius 8 |256|289|33|
| Conventional perspective integer (W=2, exact m00/m11=1) |16|16|0|
| Conventional perspective quarter (W=2) |16|25|9|
| Conventional orthographic quarter (separate identity view/standard projection) |16|25|9|

All cases have explicit expected/old ranges cross-checked against the analytic geometric center formula separately (pure arithmetic, not native image execution). 20 solid geometry rows (each of ten cases twice, Alpha and Additive), 16 predicted red/exterior witnesses and 4 integer positives, total predicted exterior differences 184. Four nearest quadrant rows (ClampToEdge/Repeat, each blend) predicted 4 red ×9 =36. Eight alpha-.5 rows (integer/quarter, one/two authored particles, each blend), 4 predicted red ×9=36 and 4 positives. The independently fixed sRGB red code 188 for one .5 particle, two source-over .5 contributions code225, two additive .5 contributions code255 guard actual color. Two alpha-zero rows positive. Six depth rows (front .25, equal .5, behind .75 opaque blue plane, each blend), 4 front/equal exact blocker positives and 2 predicted behind witnesses ×9=18 (red source-over or magenta additive). All blocker depths must remain exactly unchanged. Two procedural positive guards independently check the complete 3×3 radial footprint red values255/198/137 with no exterior, and two zero-size positive guards check blank image/depth. No changes proposed to procedural alpha cutoff, particle sorting, additive destination-alpha semantics, texture sampling/mips, camera projection, depth tests or current CPU >=1px half-width floor.

Totals: forty textured rows, **26 exact predicted exterior witnesses, 14 positive textured controls**, plus two procedural and two zero-size positives. Sum of all predicted exterior pixel differences across the 26 rows =274. Desired corrected result 26 witnesses exact zero difference, all 18 positives unchanged. Any altered interior, unrelated exterior, unexpected depth, missing row, alternate rectangle, false reference agreement or compilation error is NOT guarded red. Baseline actual output is unknown until run.

## Sole exact guarded baseline command (root launches after R34 final)

```sh
CARGO_TERM_COLOR=never cargo test --locked -p tria-render --all-features --test r35_particle_pixel_center_coverage cpu_textured_billboards_cover_only_pixel_centers_inside_their_quad -- --exact --nocapture --test-threads=1
```

Preserve raw stdout/stderr, toolchain/source/tree, exact source file hashes and exit code. Named test executes every guard before terminal intended assertion. Archive even when red. No actual adapter is required; this is a CPU software raster geometry test. No production source writes before actual guard-valid baseline.

One `R35_PARTICLE_WITNESS` or `R35_PARTICLE_CONTROL` row per unique (case, blend, sprite, alpha_bits, copies, blocker), followed by complete four extra guard rows (one `R35_PARTICLE_PROCEDURAL` and `R35_PARTICLE_ZERO_SIZE` per blend). Exact marker schema:
```
R35_PARTICLE_{WITNESS|CONTROL} case=<case> blend=<Alpha|Additive> sprite=<Solid|Quadrants(ClampToEdge)|Quadrants(Repeat)> alpha_bits=<3f800000|3f000000|00000000> copies=<1|2> blocker=<None|Front|Equal|Behind> expected_coverage=<n> actual_coverage=<n> pixel_diff=<n> old_extra=<n> depth_diff=0 reference_exact=true inside_exact=true worker_exact=true
R35_PARTICLE_PROCEDURAL blend=<Alpha|Additive> coverage=9 pixel_diff=0 depth_diff=0 worker_exact=true
R35_PARTICLE_ZERO_SIZE blend=<Alpha|Additive> coverage=0 pixel_diff=0 depth_diff=0 worker_exact=true
```

Baseline intentionally has a single terminal candidate assert on `failures == 0`. Expected-red classification only if:
- exact one named test executed, Rust exit101, terminal message `R35 textured particle quad has exterior pixels outside pixel-center geometry` and exact `left: 26`, `right: 0`; summary 0 passed / 1 failed / 0 ignored.
- all 40 exact unique textured keys from stated matrix, complete numerical inventory above; every witness actual_coverage = expected_coverage + old_extra, pixel_diff = old_extra, all guards true; 14 textured controls exact desired with old_extra=0; all four extra guards exact.
- one terminal marker `R35_PARTICLE_GUARDS_OK witnesses=26 controls=14 procedural=2 zero_size=2 failures=26 exterior_pixel_diff_sum=274`.
A no-gap classification instead requires RC0/1 pass and exact same inventory, desired actual coverage, zero differences, and terminal failures=0/exterior_pixel_diff_sum=0. Everything else inconclusive, including missing/duplicated proof rows, unrelated panic or partially changed coverage. No threshold/tolerance is relaxed by classifier.

If verified, consider only bounded center-in-rectangle coverage in CPU draw_particles, preserving authorized finite geometry, same retained UV/color operations, blending, depth and existing minimum radius. Use left/top-inclusive/right/bottom-exclusive center tests or mathematically identical integer ranges; keep clipped viewport and old procedural/size-zero behavior. GPU hardware already covers geometry; not a general parity or performance claim. Additional GPU independent same-backend coverage test should be separate if requested; no GPU execution or change required to establish this CPU defect.
