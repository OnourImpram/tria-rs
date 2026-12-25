# R24: detach node-following lights without depending on the last draw

Exact prior fixture source/binaries: `9fd8062ec14a09c53f46b895ca4724e0b73d0e77`.
Observed again on freshly rebuilt integrated R23 source/outputs:
`2fcedfbb0233eedee39671444d9e98e8c2eaaeaa`.
CPU SHA256 `5bbdc265eee93f5e27a6669635661c8d8411b739393400f9e5927793a03778fc`;
GPU-capable SHA256 `06ddd82c1cc3a9b9442a4d8bfc20c644837f710301f7b6199ac07a67123b52b4`.

Using actual emitted SDK modules and CPU readback in both, a point
light follows a lamp node at [0,0,3] and lights a white sphere.
After a draw, move the node to [10,0,3]. R23's current export
correctly reports [10,0,3], whether or not drawing occurs. Calling
`lights.updatePoint(light,{node:null})` then removing the node
leaves the detached light alive with the same ID but the wrong
pose if there was no intervening draw: [0,0,3] with center RGBA
[132,132,132,255]. The same operations with an intervening draw
leave it at [10,0,3], center [0,0,0,255]. Both actual modules
produce those exact values. The earlier integrated 9fd8062
modules produce the same stale-detach discrepancy.

Source correction: a nonmutating single-light native
`light_resolved_values(id)` exposes the same pose resolution
used by R23's render/export helper. Existing raw `light_values`
and `attach_light` retain stored-value semantics. The TS light
update obtains the resolved values as the omitted-field base
only for explicit detach (`node:null`) when a relevant world
pose field is omitted. Explicit pose fields override those
values. A completely supplied pose can detach even from an
invalid composed world transform. Stored values remain the
rollback source, and validation failure does not detach.
No existing public or raw signature changed; generated bindings
will add one method when rebuilt.

`red-portable.txt`: prior actual package, 12 test cases,
4 existing controls green and 8 red. The cases cover all four
regular light types, never-drawn/previous-drawn/current-drawn
poses, exact picture after moving/detaching, explicit and
partial-world overrides, failing detach rollback and shadow
state, invalid world rejection, and explicit recovery.
Two native source tests additionally check the nonmutating
single-light read, match against current draw, fallback for
collapsed basis, independence from invalid unrelated light,
same IDs and raw recovery.

Source and test syntax formatted before commit. Native
compilation, strict Clippy, generated WebAssembly, TypeScript
typecheck against regenerated bindings and green SDK tests
remain pending the integrated gate; no compile/browser
was run for R24 under the current freeze.

## Authorized native host verification (after initial source freeze)

The exact committed R24 source was restored and checked clean after
the transient comparison. The old R23 d21a641 native source used the
stored-value detachment call sequence; the temporary fixture failed
with actual [0,0,3] versus expected [10,0,3]. The identical fixture
with R24 source and the sole base-read change to
`light_resolved_values(id)` passed and verified full-frame equality
with and without the prior draw. As the additive method did not exist
on R23, this is a raw-call-sequence differential, not a claim that
the identical new raw API compiled on the old source. The exact
fixture is native-differential-fixture.rs.

The two committed native helper tests pass in both full runs:
60/60 asset-enabled tests and 45/45 CPU tests. Strict Clippy
`--all-targets -- -D warnings` passed for both, and cargo fmt --check
passed. The exact R24 commit is f22b7dd3fc0a4c895ac9797192ea21b730625cc0.
No WASM-target build was run. Typecheck and the actual public SDK
green gate still need freshly emitted bindings in root integration.
