# R25: position synchronization under a nonsingular sheared ancestor

Source base: integrated R24 source `53e237825b3317b0c63a14d8c4742542ad39bd30`.
Existing pinned R21–23 emitted modules at that source:
CPU SHA256 `5bbdc265eee93f5e27a6669635661c8d8411b739393400f9e5927793a03778fc`;
GPU-capable SHA256 `06ddd82c1cc3a9b9442a4d8bfc20c644837f710301f7b6199ac07a67123b52b4`.

The public SDK allows finite local TRS and bodies bound to scene
nodes. A scale [2,1,1] followed by a child Z rotation pi/4 is an
ordinary hierarchy; the composed parent world matrix has XY
column dot approximately -1.5 and determinant about 2, hence real
shear but an invertible affine matrix. A visible sphere mesh's
initial world center is [-2.8284273148,1.4142134190,0].
After adding a radius 0.1, mass 1 sphere collider and stepping
0.1 seconds, the visible center remains frozen. The vertical
physics ray through the center still returns the same body ID,
but its surface hit falls from y=1.514213443 to y=1.416309595
(delta -0.097903848), indicating center y=1.316309595.
This reproduces on both actual emitted CPU and GPU-capable
modules (Node CPU-only world/ray query, not GPU rendering).

Positive control: uniform parent scale [2,2,2] with the same
rotation has column dot zero and determinant about 8. The
node center falls by -0.097903967 and ray surface falls by
-0.097903728. The documented ordinary position sync works there.

Cause: step_physics required both the inverse point transform
and Transform::from_matrix(parent) to succeed before writing
either position or rotation. Transform::from_matrix correctly
rejects affine shear, but an inverse point transform remains
valid. The scoped fix keeps that inverse mapping, synchronizes
translation whenever available, and preserves existing local
rotation only when a parent TRS decomposition is unavailable.
Pure-TRS quaternion synchronization, ordering, collider
simulation and singular-parent handling are unchanged. This
does not assert exact rigid rotation in a sheared hierarchy.

Actual previous-binary SDK tests (red-portable.txt):
6 total, 2 existing positive/singular controls green, 4 exact
position synchronization failures (initially sheared and live
body reparented into shear, both modules). The native source
regression also checks current center versus live body position
and ray, local rotation/scale preservation, resuming normal
quaternion sync after reparenting to uniform TRS, and singular
parent keeping the previous local pose. Source/JS syntax and
formatting checks passed. Native compilation/Clippy and actual
fixed emitted-module green are pending the authorized
integrated verification; no build or browser was run for this
source-only tranche. No generated WASM or raw ABI changes.

## Authorized native host verification

After the source-only review, the same committed native regression
was executed first with the exact pre-R25 `physics.rs` from
53e2378 (failure at visible center vs collider assertion), then
restored to the corrected cd1e49f file (1/1 green). In both cases
the same regression source was used; only the bridge implementation
differed. The native green case includes initially parented and
runtime reparented bodies, live physics ray and body position,
retaining local rotation and scale under shear, resuming
decomposable TRS quaternion synchronization, and leaving singular
local transforms unchanged.

The exact source commit `cd1e49fec2ef4d6e6dcd79c2c91e2ca3816bd0eb`
was restored and confirmed clean. All local tria crates compiled
from the isolated checkout. Full host assets 62/62 and host CPU
47/47 passed, strict Clippy both and cargo fmt --check passed.
See native-red.txt, native-green.txt, native-assets.txt,
native-cpu.txt, clippy-assets.txt and clippy-cpu.txt.
The target loan was released; no WASM-target or browser activity.
Four actual previous-module SDK reds still require the root's
integrated fresh emitted binaries, and the positive controls
are already green.
