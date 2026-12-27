# Sampled tube frame transport

`tria_geometry::tube_along_curve` sweeps indexed circular rings along a
`SampleCurve3`. Its radius, grid budget, tangent normalization/fallback policy,
initial normal seed, vertex and index order, UV seam and ordinary acute frame
calculation are unchanged.

An admitted normal must stay perpendicular to the next represented tangent.
Projection alone can become zero at a right-angle sample turn, can leave a
longitudinal residual after rounding, or can reverse the radial phase across an
obtuse turn. The R80 correction preserves the existing f32 projection when its
normalized represented residual is at most eight f32 epsilons and the turn is
acute (or there is no represented cross axis). Otherwise it recovers the frame
using the previous sampled tangent and normal in f64, the promoted cross axis
and the represented sine/cosine, then reprojects and normalizes before narrowing.
The cross axis remains meaningful near an opposite tangent even when the
normalized dot rounds to -1; no `acos` or division by `1 + dot` is necessary.
An exactly parallel or antiparallel sample pair has no unique cross-axis
rotation; its valid prior projected phase is retained. If a finite perpendicular
normal cannot be recovered, the function uses its existing typed invalid
primitive error rather than emit a longitudinal ring.

This is a bounded sampled-frame correction, not a general exact parallel
transport rewrite of ordinary acute spatial curves, a closed-curve seam twist
solver, a guarantee against tube self-intersection, or a way to reconstruct
unsampled turns or cusp orientation. The regression independently checks geometry and the existing admission
controls.

The frozen R80 regression uses complete represented ring positions, normals,
UVs, indices and bounds for coarse planar circle and reflected-circle samples,
near-right-angle and near-antiparallel turns, ordinary fine/spatial/straight
controls and exact antipodal compatibility; it additionally retains the typed
invalid-input and earlier primitive tests. Its independent circle oracle and
official Three.js r188 reference compare perpendicularity, radial geometry and
phase only after accounting for different initial-frame conventions, not raw
vertex ordering or renderer performance.
