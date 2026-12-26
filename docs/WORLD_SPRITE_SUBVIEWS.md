# World-sized sprites and lines in perspective camera subviews

World-sized styled points (`Material::point` with `SizeUnit::World`) and
world-width styled lines (`Material::line` with `SizeUnit::World`) expand
into camera-facing triangles before rasterization. With a conventional
perspective projection, shifting the view center changes screen position,
not the local world-to-pixel magnification of the picture or stroke. This matters
for perspective tiled stills and native off-axis camera snapshots.

The existing combined world-to-clip Y row contains both the vertical focal
scale and perspective shift. Its spatial norm overestimates the magnification
after a vertical view offset. In the bounded profile below, the shared flat
triangle expansion instead uses the separately represented vertical
projection coefficient `p[5]` times half the viewport height, then the
existing division by the homogeneous clip W of the point or stroke sample.
This matches the view-plane offset-before-projection convention in the
official [Three.js r188 sprite vertex shader](https://github.com/mrdoob/three.js/blob/r188/src/renderers/shaders/ShaderLib/sprite.glsl.js)
and the world-unit branch of the
[Three.js r188 LineMaterial addon](https://github.com/mrdoob/three.js/blob/r188/examples/jsm/lines/LineMaterial.js).
The native CPU tests compare independent authored geometry, not pixels from
a Three.js CPU renderer.

The profile requires a finite, coherent, separately represented ordinary
unjittered right-handed perspective camera passing the existing rigid-pose
check; nonzero represented vertical shift, positive focal coefficients in
`[1/1024,1024]`, normal nonzero shift coefficients with each
shift/focal magnitude at most 1024, and matching effective horizontal and
vertical pixel scales (within eight f32 epsilon units relative to the larger
scale). The supplied view-projection must be exactly the frame's coherent
matrix and the viewport nonempty. The existing isotropic-pixel expansion is
not generalized to stretched or arbitrary projective viewports.

Combined-only cameras, unsupported or jittered cameras, symmetric perspective
and horizontal-shift-only views, orthographic views, pixel-sized points
and lines, and ordinary raw points and lines retain the prior calculation.
Point centers, model scale, picture anchor/rotation, line endpoints, width
floor, world dash/gap lengths and phase, joins, UVs, color, order, depth,
and clipping/raster rules are unchanged. The same flat geometry is used by
the CPU viewport picker (direct and prepared). There is no change to Stage
culling bounds, shadow geometry, scene format or Web camera API. The native
GPU renderer also consumes the shared expansion; this is not a separate GPU
image/device or browser parity claim.

The native integration fixture `r72_world_sprite_subview` uses a 64x64
virtual viewport, exact quarter crops, one camera-facing point with an
asymmetric nearest texture, independent authored world triangles, complete
RGBA and depth masks, and full prepared geometric viewport picking with
direct probe agreement. The old quarter extent produces 324 covered pixels
instead of the 256-pixel independent crop (68 excess color and depth pixels
per quarter). Full, centered, horizontal, orthographic, pixel-sized,
combined-only and raw point controls distinguish the bounded correction from
other size conventions. It checks both one/four worker images and complete
reference crops. No universal cross-tile/postprocessing or performance claim.

The native integration fixture `r73_world_line_subview` uses the same
64x64 virtual viewport with independently authored full/cropped solid
horizontal and vertical world-width strokes and a world-dashed horizontal
stroke. Old quarter views produce 288 covered pixels instead of 256 per
solid quarter, and 144 instead of 128 per dashed quarter. Exact complete
RGBA and depth masks, flat extent, full prepared geometric viewport picks
and direct probe agreement distinguish the width correction from an image
filter or picker-only change. A constant dyadic clip depth isolates the
width oracle from unrelated clipped-triangle interpolation rounding.
Full, centered, horizontal-shift-only, orthographic, pixel-sized,
combined-only and raw line controls retain their established behavior;
the corrected R72 sprite is also retained. The fixture checks exact
one/four-worker images and debug/release runs. It does not claim arbitrary
line orientations, postprocessing, clipping-depth precision, GPU/Web
image parity or performance.
