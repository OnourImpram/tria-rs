# CPU authored tangent orientation on double-sided rear faces

The native software renderer corrects the tangent-space normal-map orientation
for a bounded ordinary static rear-face profile. This is the same authored
basis convention used by the Three.js r188 WebGL double-sided shader: the
geometric face sign reverses the authored tangent, bitangent and normal together.
Tria's existing camera-facing normal and signed bitangent already reverse on the
rear face; the normal-map path now also reverses the authored tangent X axis.
The derivative tangent frame is not the same convention and is unchanged.

The admitted surface is an ordinary indexed, nonselected, opaque non-MASK
Standard or Normal material with active decoded linear normal texture, positive
normal scale, no anisotropy or optical transmission, and explicit static tangent
stream. It requires a finite nonsingular affine model with proven positive
orientation, coherent separately represented conventional right-handed unjittered
perspective or orthographic camera without a reflected projection, and no active
shadow maps or per-draw baked-lightmap, opacity-mask, world-cutaway or screen-
refraction binding. The original clipped/snapped raster winding must identify a
rear face; its corner normals must agree with the original geometric winding and
authored handedness is consistently +1 or -1. Interpolated normal and view must
also retain the existing unambiguous facing flip. Otherwise the legacy path
remains. Both ordinary authored tangent branches (including static contracted-
axis recovery) apply the same rule.

There is no API or material-field change, no new culling policy, no change to
pixel/pick depth or shadow map generation, and no change to the normal-map-
absent, zero-scale, front-face, derivative, reflected, skinned, morphed, selected,
custom, partial-alpha or other excluded material paths. No GPU, WebGPU, browser,
GLB, arbitrary camera or general Three.js pixel-parity claim.

The native integration fixture `r71_authored_tangent_backface` compares both
handedness signs, contracted authored tangent, standard perspective and a lit
Standard material with independently authored no-map normal references, complete
RGBA and depth images, and one/four worker equality. It separately checks front,
derivative, mirrored, single-sided, no-map and scale-zero controls. This is a
small exact software image contract, not a performance benchmark.
