# R103 — continuous torus-knot frames

Torus knots that cross the global-up chart threshold now use one conditioned
radial reference frame for the entire knot, anchored to the original first-ring
phase. The unaffected no-switch path retains its original floating-point
operations. Invalid inputs, geometry budgets, connectivity and UV conventions
remain unchanged. The existing primitive API is unchanged.

## Permanent native regression

`crates/tria-geometry/tests/r103_torus_knot_frame.rs` is an automatically
discovered Cargo integration test. The existing ordinary core checks in
`scripts/check.py --group core` run the full workspace integration tests in debug
and release on Linux, macOS and Windows, including all six knot tests. No extra
native test execution or separate CI job is needed. The test independently
checks five complete meshes for finite unit normals, tangency, tube radius,
radial position, winding, seams, UV and index order, plus seven typed invalid
input controls. The two ordinary knot cases check every vertex word against the
literal previous operation order.

The frozen `scripts/verify-r103-torus-knot.py` verifier and
`scripts/r103-torus-knot-reference.mjs` reference collector remain available for
explicit raw evidence investigation; the latter is not an ordinary CI dependency.
The isolated original fixture and its exact source bytes are preserved in the
proof artifacts. Integrated Rust formatting is a separate source-only change;
ordinary tests are rerun by the existing integrated core gate, not represented
as the isolated proof.

## Isolated evidence

The [OLD proof](https://github.com/OnourImpram/tria-rs/actions/runs/52951459175)
observed 136, 204 and 272 negative adjacent-frame dot products in the three
specified target meshes. The [NEW proof](https://github.com/OnourImpram/tria-rs/actions/runs/52954278326)
observed zero in each; the minimum adjacent-frame dot products improved from
-0.973754, -0.973367 and -0.988463 to 0.924472, 0.905344 and 0.926462 respectively.
Both NEW native profiles passed six tests each. Across each profile's five
meshes (62,825 vertices; 354,048 indices), all original UV and index words and
the two healthy cases' whole vertex rows were independently verified unchanged.

The original official Three.js r188 reference was evaluated on those same five
parameter sets during OLD proof. Its retained reference stdout (1,807,157 bytes,
SHA-256 `f6e15e433342fdfbfa43c967e25a04c702e39a9174df101dc28f5fcdd1b2c04b`)
was independently re-used to join NEW raw evidence, rather than fetching or
rerunning the reference. The reference minimum adjacent-frame dots for the three
targets were 0.874562, 0.839150 and 0.871721. This is a scoped geometric continuity
comparison, not a rendering speed, physical GPU or universal superiority claim.

These observations are from isolated tests. Integrated release status depends on
the ordinary source, native, package and deployment gates for the actual final
candidate.
