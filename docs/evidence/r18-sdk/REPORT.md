# R18 transactional orbit replacement and NaN distance bound

Exact integrated source base 1cb0a469a925cb322cafd56683b17b210d194f80 (R16 admission and all previous SDK patches). Committed R11 emitted CPU b1156605e30f038e44082f3be64ca7e2fb76b6721dd7c9fd4b1818a3a4b283ed and GPU cd712c3b712ec820780ab486d1f1b9ec6993d320956dbb90df9ab70e31b2bbd0 used only as real baseline. No root target edits beyond authorized native compile/lint; no generated WASM committed.

## Exact failure

Both actual modules: first orbit configured on A, drag moves camera. A second camera.orbit(B,{minDistance:5,maxDistance:1}) throws the expected native validation error, but old A's touchAction changes from none to pan-y, listeners are removed, wheel is no longer prevented, subsequent drag/update returns false and camera no longer moves. Invalid JS option detection has the same premature teardown. The user attempted invalid reconfiguration, not to stop their valid ongoing controls. Direct OrbitControls constructors on one raw engine leave two DOM owners and stale disposal can stop the new native controller.

Raw native control validation is already atomic: on both R11 modules, start orbit, queue rotate, then invalid distance limits -> error, camera_controls_active still true, update true changes camera eye [0,0,4] to [-0.4010983,0.1004646,3.978571]. This proves no native sequencing redesign necessary.

NaN maximum distance accidentally becomes f32::MAX because f32::min returns the non-NaN operand. Both old modules accept maxDistance:NaN. Positive infinity is the intentional unbounded default.

## Narrow fix

Use a module-private WeakMap keyed by the raw engine to preserve one DOM owner of its existing singleton native orbit controller. Camera.orbit no longer stops previous controls before constructing a replacement. Parse/validate settings and prepare the next listener/style state, rolling back just those new listeners and the shown style if installation or atomic raw start fails. Native start is called once. After success detach the previous DOM listeners/pointer state without native stop, inherit the old pre-orbit touchAction for the same element (do not restore prematurely), and install the new owner. Dispose stops raw controls only for the current owner. Stale wrappers are idempotent. No public constructor signature or raw ABI change, no broader numeric validation. Reject only NaN maximum distance natively before min; keep Infinity behavior.

## Verification

- Exact 1cb0a46 package with old R11 binaries: tsc green, 144 total SDK cases, 142 pass and two expected R16 native-admission reds.
- Expanded eight-case R18 fixture: old R11 modules 2 successful-valid-transfer passes, 6 reds (two each rejected pending interaction, NaN bound, direct raw constructor ownership). With new R18 TypeScript wrapper and old binaries: 6 green, 2 precisely native NaN reds. Tests check restoration after partial listener installation exception, pending native rotation, continuing existing drag without new pointerdown after zero-smoothing queue drains, same/different element listener/style ownership, two independent raw engines, direct constructor ownership, stale dispose and active engine disposal. Full R11 suite with R18 wrapper: 152 tests, 148 green, four expected native-pending reds (R16 x2 and R18 NaN x2).
- Fresh actual root 45e6385 generated binaries in disposable archive: CPU a363b666c597e53c264f21ac7cc8dd2df1e31c664931b63afa1df0348ca8da13, GPU 47d30356e7dfa407b14003e3b116e1d7a22966001b5750656d246134a023ecf5. Same root package source, only R18 wrapper/new tests overlaid. All six R16 admissions now GREEN with real native-backed code. Full SDK 152 total, 150 pass; exactly two pending R18-native NaN guards red. tsc passes. Root must regenerate after R18 native check for full 152/152.
- Exact local R18 Rust source: 56/56 asset-enabled, 41/41 CPU-only, strict assets/all-targets Clippy, crate fmt all pass. New direct native test rejects NaN maximum without replacing queued native rotation and admits +Infinity. Logs compile local tria-r18-sdk paths for relevant tria-wasm/camera/physics/geometry/scene/render/assets/math crates, no stale cross-checkout test binary. Root loaned tria-target-wasmint released after tests, no WASM generation in isolated checkout.
