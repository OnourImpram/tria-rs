# Explicit native CPU vertex displacement snapshots

`Frame::with_displacement_maps(&[CpuDrawDisplacementMap { ... }])` prepares an
owned retained frame from a validated frame. Bind each map by its original
`Frame::draws` ordinal, not by shared mesh or material identity. The source
texture is borrowed only during construction. The resulting immutable mesh
allocations belong to the returned frame.

## Geometry, not a fragment effect

At every original vertex, sample the red byte of the decoded linear RGBA8
texture via its existing level-zero nearest addressing. The explicit primary
or complementary chart and independent `TextureTransform` select the sample;
retained source UV0 wins over stored UV1 for the complementary chart. The
texture's implicit secondary-PBR view flag and green, blue and alpha values
are not used.

The local position becomes `p + normalize(n) * (red / 255 * scale + bias)`.
The sampled normalized byte, scale, bias, authored-normal length and local
arithmetic are widened and positions are narrowed to the renderer's f32
representation. Signed scale and bias in [-16, 16] are local units, **before**
the draw model transform. Zero distance preserves every original position bit,
including signed zero. An entirely neutral draw retains its original mesh Arc.

Moved draws receive rebuilt ordinary local bounds and actual retained vertex
positions; their index buffer, normals, tangents, primary and complementary UV
streams, retained source UV0, colors, material Arc, node, transform, layer,
ordering and all other draw metadata remain unchanged. Authored normals are
not recomputed from the new geometry. The returned frame uses ordinary native
CPU rasterization, depth, pixel and ray picks, and filtered triangle bounds.
Unrequested draws and the caller's frame and texture are not changed.

## Supported initial profile and limits

- Ordinary `Frame::validate` runs first. An empty request slice returns an
  unchanged clone, without the new profile restrictions.
- Selected original ordinals must refer to static opaque built-in Unlit,
  Standard or Physical triangle draws, positive well-defined affine models,
  no masks or alpha blending/transmission, opaque base texture/color alpha
  where present, and no selected skin/morph attributes. Authored normals must
  be nonzero and finite, and local position components within ±1,048,576 before
  and after displacement, with finite represented world and clip transforms.
- The nonempty profile uses an unjittered conventional camera, neutral Linear
  post-processing, and no active outlines, fog, temporal/image effects, shadow
  passes, separate shadow casters, precomputed caster bounds, custom shader
  storage or overlay/particle/splat batches. No active skin palette or
  morph-weight storage is admitted. The ordinary copied lighting rig is
  retained (up to 4,096 summed directional, point, spot and rect lights).
- Explicit sources must have decoded nonempty linear nearest single-level
  RGBA8 data, and no CPU mip policies or compressed formats. Existing finite
  arithmetic UV-transform bounds apply. No missing chart is synthesized.
- At most 256 unique map requests and 4,096 retained draws. Aggregate selected
  vertex/index occurrences are capped at 262,144 / 786,432. Source texels are
  capped at 1,048,576 per selected texture view and 4,194,304 total **occurrences**,
  counting a reused source per request. Hidden, unreferenced and zero-distance
  inputs are still validated, with no partial frame result on error. Working
  vector sizes are bounded and reservations are fallible.

This is an opt-in snapshot construction, not an automatic material map.
It cannot bring back draws already culled during stage extraction; extract
with culling disabled when those draws matter. It performs no tessellation,
skin/morph displacement, normal generation, temporal-history repair or
automatic shadow handling. No GPU/Web sidecar, persistent material field,
asset-import or shader-equivalence promise is made. The local vertex equation
is informed by the pinned Three.js r188 displacement vertex shader, while
Tria's returned CPU snapshot also exposes the retained displaced triangles to
its ordinary native geometry queries. This is not general Three.js parity.
