# Built-in GPU authored tangent orientation on ordinary rear faces

For an eligible ordinary double-sided, opaque Standard or Normal-view surface, the
rear face uses the outward-authored tangent-space normal map convention already
implemented for the bounded CPU path. The existing fragment normal reversal also
reverses the bitangent computed by its cross product with the original tangent.
The normal-map branch now reverses that authored tangent as well. Both the
ordinary authored world axis and the existing static contracted-axis recovery
branch use this convention. The derivative tangent frame and anisotropy call
retain their existing arithmetic.

The built-in opaque color preparation sets a private bit in the existing material
record only after these facts are established:

- The camera is separately represented, rigid, right-handed, unjittered and
  coherent, with positive XY scales and the recognized standard orthographic or
  symmetric perspective projection.
- The indexed triangle mesh is static, with no skin or morph stream/pose. Every
  triangle has consistently signed authored tangent handedness (+1 or -1) and
  outward authored corner normals. Degenerate or numerically uncertain winding
  is not admitted. The finite affine model has a positively proved determinant
  and its stored normal transform equals the inverse transpose.
- The material is non-MASK, nontransmitting, nonanisotropic, with a positive
  normal-map scale and a decoded linear normal texture; the draw is double-sided,
  unselected, unoutlined and not a shadow caster. The frame has no active
  cascaded/local/legacy directional shadow, no active optical draw and no baked
  lightmap preparation.
- The fragment is an actual rear face and the pre-existing normal-facing test
  reverses the normal. It must retain a finite authored normal, signed hand and
  usable authored tangent axis. A fallback/uncertain axis is not promoted.

Otherwise the prior normal-map convention remains. In particular, reflection,
single-sided culling, selected/outline, shadow, custom materials, posed meshes,
blended/optical, derivative-only and zero-scale paths are not expanded. There is
no vertex or material buffer layout, bind-group or public interface expansion.
The private proof uses the exact packed material interner rather than the old
material-identity memo, so eligible and ineligible draws cannot alias a row.

The geometry proof is cached once per unique live mesh in the prepared frame,
not repeated for its instances. It checks the relevant indexed triangles and
can add CPU preparation work for eligible normal-mapped meshes and material
interning. It is not a speed optimization, physical GPU measurement or a general
pixel-equivalence claim. The bounded native test uses complete same-backend
RGBA images, independently authored no-map normal references and explicit
geometry coverage, including both tangent hands, contraction, perspective,
front/derivative/reflected/single-sided/selected controls and Standard lighting.

Related: [CPU authored tangent orientation](CPU_AUTHORED_TANGENT_BACKFACE.md).
