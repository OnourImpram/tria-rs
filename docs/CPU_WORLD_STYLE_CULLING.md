# World-style minimum-pixel footprint and Stage culling

The raster expansion of a styled point or line has a minimum one-pixel size
(even when its units are world units). Before R25, Stage world-style culling
used only the authored physical extent, so a floor-clamped sprite whose
center was just outside the camera could lose its visible pixels and
geometric picking before either renderer expanded it.

## Actual isolated baseline

The standalone CPU probe at integrated source `aaa061c` used the prior
compiled renderer after confirming byte-identical flat expansion, culling,
and Stage collection. With square 128×128 identity and perspective cameras,
a 0.001-world-unit sprite with anchor `[1,.5]` expanded to the quad
`[127.25,64]..[128.25,65]`: it covers the last-column pixel center
`[127.5,64.5]`, though its physical extent alone does not reach the view.
Both cameras' unculled frames contained the draw and one red pixel; both
culled frames omitted the draw and pixel. Depth and geometric picks
disagreed; prepared and one-off picks agreed within each snapshot, and warm
extraction reproduced the same loss. All ten controls (inside, pixel units,
far outside, genuinely larger world style and centered non-overlap, for both
cameras) had exact culled/unculled color/depth/pick agreement.
[Actual baseline](evidence/cpu_world_style_floor_r25_before.log).

## Correction

Stage has no viewport dimensions; a camera-matched viewport can have as few
as one row. The conservative bound computes the maximum positive homogeneous
clip W of the posed world box using wide arithmetic, and derives a minimum
world pixel size of `2*maxW/length(VP_y.xyz)`. That value is a bound on the
world size of one pixel for every positive matching viewport height.
The world style's width or each scaled sprite dimension is enlarged only for
this culling bound, including the existing miter and anchor reach. The
side-plane support uses the corresponding clip X/Y scales. Culling retains
the existing conservative expanded-depth behavior. The new test is
monotonic with respect to the previous physical test: every style previously
retained remains retained.

An independent numerical review also found that a naive f64 plane support
could wrongly reject a formerly retained sprite under a large camera
translation. For an orthographic half-width `10/3`, the represented f32
X row has scale `0.30000001192092896` and offset `-300000000` at camera
X `1e9`. The renderer's f32 transform of the sprite at that X rounds to
clip X zero, while the represented wide row gives `11.920928955078125`.
The f32 pre-formed right plane also loses its +1 offset. A second fixture
at X `1e6`, half-width `10/999`, has the same cancellation with wide
clip X `1.52587890625`. The actual old renderer was also checked before
rebuilding: both matching 127×127 cameras retained their draw with culling
on and off, with 1/1 pixels in the translated case and 49/49 in the zoomed
case (the zoomed authored size projects larger than one pixel); depth and
picks were exact. [Actual retained baseline](evidence/cpu_world_style_cancellation_r25_before.log).
These observations establish the old retained behavior; the repaired
results below confirm it is preserved.

To avoid the precision mismatch, the corrected support combines the
*original* clip rows in f64, and adds a conservative absolute-term
rounding allowance (64 f32 EPS times the sum of the row term magnitudes
and style reach, plus a normal-minimum underflow allowance). The same
allowance widens max W before computing the minimum footprint. Unknown
or potential overflow supports retain the draw. This allowance concerns
the represented clip-row operations and the existing posed box; it is not
a universal precision theorem for upstream extreme mesh/model/morph
bounding arithmetic. The old-retained guard independently prevents newly
rejecting draws retained by the previous implementation.

The normal physical
`Draw::spread` API, actual flat-triangle construction, pixel-style behavior,
shadow fits and ordinary triangle culling do not change.

The matching-viewport-aspect convention is already used by the rasterizer's
world-style projection. Stage cannot infer arbitrary output aspect ratios;
skew/asymmetric perspective camera rows or an unrepresentable conservative
bound fall back to retaining the style. No performance gain is claimed:
conservative floor-clamped style culling may retain more near-edge draws, but
well-separated styles can still be eliminated. Existing large/far controls
are retained; the correction is not a blanket no-cull policy for world styles.

Added tests compare full color and depth images and both one-off and prepared
viewport picks with culling enabled/disabled, including cold/warm extraction,
both cameras, rotated floor-clamped sprites, one-row viewports, a minimum-width
miter and genuinely distant styles. Private bounds controls check farthest
clip W, nonstandard projection, translated/zoomed camera cancellation, and
overflow fallback.

## Actual repaired regression

The corrected isolated source `ba33a0e` passed **115/115** release tests:
90 renderer library unit tests, 10 existing flat geometry tests, 10 existing
visibility tests, and 5 focused integration tests. Across 21 actual focused
cases the complete color and depth buffers, one-off/prepared pixel picks and
warm extraction agreed with the full scene. Both originally lost edge pixels
are now retained (1/1 color pixels rather than 1/0), both one-row and rotated
sprite controls show the expected pixel, and the newly retained line miter
shows exactly one pixel in each camera. Far world styles still cull with no
visual/pick difference; both large controls remain exact (625/625 and 9/9).
The old-retained translated and zoomed controls remain exact (1/1 and 49/49).
The private wide-support cancellation test also passed independently of the
Stage old-retained guard. Skew/overflow fixtures demonstrate the conservative
retain fallback. Full independent GPU/browser gates remain separate.

[Actual complete scoped release output](evidence/cpu_world_style_floor_r25_scoped.log).
[Strict all-target renderer Clippy](evidence/cpu_world_style_floor_r25_clippy.log)
passed, as did rustfmt and diff-check. No throughput or mismatched-aspect
claim is made.

```sh
cargo test --locked -p tria-render --test r25_world_style_floor -- --nocapture
cargo test --locked -p tria-render --lib world_style_tests
cargo test --locked -p tria-render --test flat --test visibility
```
