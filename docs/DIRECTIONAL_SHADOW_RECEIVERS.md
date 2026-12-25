# Directional caster-fit shadow receivers

A directional light's occlusion continues downstream of its caster;
the finite depth of a *caster-fit* shadow map does not bound the shadow.
When a receiver is projected into the map's XY but beyond its far plane,
the receiver is behind every stored caster depth. The fallback map now
compares at depth 1, with LessEqual semantics so untouched/clear depth 1
is lit and real stored depths occlude. Receivers before the near plane or
outside XY remain lit. True perspective camera cascades remain strictly
bounded; their projection, far splits, and sampling arithmetic are
unchanged.

This avoids expanding the shadow map to cover every receiver-only surface.
Expansion could lower depth precision and, if the XY fit also expanded,
blur shadows from a small caster onto a large receiver. It could also
make depth precision depend on which receiving surfaces were camera-culled.
The repair preserves the existing caster-fit light projection matrix,
filter size, texture dimensions, and caster selection.

The CPU stores an explicit caster-fit mode. On GPU, a single map with a
negative first split is the explicit marker for no camera split, used
only by the combined/orthographic CSM fallback and legacy directional
map. Positive perspective split depths, even for a single cascade, do
not use this rule. The uniform layout is unchanged.

## R11 deterministic evidence

The 160×160 fixture uses a 0.34-unit caster plane at z=0.1 and a normalized
sun direction (0.4, 0, -1). The shadow center on a receiver at z=0.85 is
x=-0.3. The caster-fit radius is approximately 0.25; its far plane is
approximately 0.50 downstream of the caster center. The receiver's
downstream separation is approximately 0.81, so the old depth check
discards it. A nearer z=0.35 receiver is within the original depth range.

| Camera / receiver | Bare red | Baseline receive-only red | Repaired receive-only red | Cast+receive control red |
| --- | ---: | ---: | ---: | ---: |
| Combined-only, near | 205 | 67 | 67 | 67 |
| Combined-only, distant | 205 | 205 | 67 | 67 |
| Orthographic, near | 205 | 67 | 67 | 67 |
| Orthographic, distant | 205 | 205 | 67 | 67 |
| Perspective CSM, near | 205 | 67 | 67 | 67 |
| Perspective CSM, distant | 205 | 67 | 67 | 67 |

The exact CPU pixel hashes for the near combined and orthographic
controls and both perspective CSM images remain unchanged:
`3b10331a4fbb5d0d`, `46a6aa446d553915`,
`149cdd3774513285`, and `42bb4728caa4a6dd`.
Out-of-XY samples, an empty in-fit texel, whole-image upstream receiver,
and a fully alpha-masked caster remain lit. A synthetic unit test
separates true camera-bound far rejection from caster-bound depth
comparison, including a clear map.

A GPU uniform regression confirms that the fallback marker leaves
the projection matrix byte-for-byte unchanged and that even a one-cascade
perspective camera retains a positive split. The actual-adapter test
covers both full and forced Tier 1, combined, orthographic, perspective CSM
and legacy single-map shadow paths, with the same analytic positions and
lit/clear/upstream controls. CPU proof is not a substitute for its execution.

Tests: `tria-render/tests/r11_shadow_receivers.rs`, CPU unit
`only_caster_fit_shadow_maps_test_receivers_beyond_far_plane`, GPU
unit `caster_fit_shadow_marker_preserves_the_map_and_not_camera_splits`,
GPU ignored `caster_fit_directional_shadows_reach_far_receive_only_surfaces`.
