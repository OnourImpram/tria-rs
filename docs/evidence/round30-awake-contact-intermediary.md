# Round 30: exact existing contact graph wake bridges

## Actual red

This scoped evidence starts from the clean R29 physics source object
`1e4ed4e0b2c533436fa7df20f6dabcfd66e57c6f`,
tree `481ec5b13db6e5f37e1262890009dbb478bf2c7c`, not a fresh
integrated R29 release claim. Test-only commit
`2136aad8455ea58dfdb0902819364cbbb4919e5f`, tree
`78cd945f3d4aba7e69c1f93c7aa1eee3bdb2e97a`.
[Hosted red run 51600018812](https://github.com/OnourImpram/tria-rs/actions/runs/51600018812),
job 159486206484. Both actual debug and release compile and execute:
one named failing test, all eight physical mismatch variants, every
quiet/disconnected/moving-sensor/AABB-miss fixture control passed.
The workflow succeeds only as a deliberately classified red baseline.

Natural dormant unit-mass spheres radius .2 separated at even positions,
then spawn the awake intermediaries at .395 spacing, with gravity,
friction, restitution and damping zero. The dynamic/kine driver travels
from x=-.5 to -.3 in 1/60 s. All true neighboring manifolds were already
generated (4/4 or 6/6 including a separate far contact). Nevertheless
the ordinary awake middle body blocked dormant wake propagation and
the rear acted like a fixed wall.

Actual dynamic-driver momentum across both lengths (3/5) and both
ID orders was **0.90101624 versus 12** for the same-order explicit
awake oracle: approximately 92.5% spurious momentum loss. Kinematic
drivers likewise left rear sleepers immobile (prescribed driver + load
sum vx 24 vs awake 46.197968 or 53.575012; not a kinematic momentum
conservation claim). Disconnected awake/dormant pair, near geometric
miss and moving sensor remained unchanged in the appropriate controls.

[Red artifact 17774650435](https://github.com/OnourImpram/tria-rs/actions/runs/51600018812/artifacts/17774650435):
3,483 B, SHA256
`634d8a0b6209b1f3f58bad92528ee4b591c727bce533d3baa06b227064abe10c`.

## Actual corrected native runtime and selective timer control

Corrected scoped commit `4eeeb2489015237534468e466069e94f93657ac0`,
tree `ca87c0a51b9776ad4714cb0b431fd5509e72752e`.
[Hosted corrected runtime run 51601323875](https://github.com/OnourImpram/tria-rs/actions/runs/51601323875),
job 159490538808. Both actual debug and release R30 public tests (2/2)
pass, including all original eight cases. Same-order exact physical
state and contact/trigger manifolds match independent awake control,
momentum **12/12** for all dynamic cases, exact externally driven
kinematic sum vx. Quiet controls continue to pass.

A second public fixture tests that a light source whose real reached
contact component restores rear fixed support resets its naturally
accrued rest timer, without resetting an unrelated simultaneous source.
The active intermediary's one gravity increment is canceled exactly,
so it is not an independent energetic wake source. Both ID orders and
both profiles give causal timer 0.016666668 after .2 previously accrued,
unrelated timer 0.21666667, exact five contacts, and all loads slow/awake.

The old R29 private oracle explicitly restricted ordinary awake
intermediary expansion. R30's new actual red supersedes that restriction:
the replacement oracle confirms exact existing edges may traverse a
real awake intermediary, one omitted dormant edge is restored once,
held and disconnected sleepers remain untouched, no existing duplicate
manifolds. Prior R29 public 4/4, R28 public 3/3 + exhaustive oracle,
R27 fixed support 8/8, original 300-step stack and 1,200-step no-cycle
plus no-support timer controls pass. Full unique native scoped suites
each profile pass **295, 5 pre-existing opt-in ignored, zero failed**
(physics199 incl doc tests, geometry80, scene16). Focused repetitions
not double counted.

[Corrected actual runtime artifact 17774234654](https://github.com/OnourImpram/tria-rs/actions/runs/51601323875/artifacts/17774234654):
30,712 B, SHA256
`bd35b6f383cd71c1e56f827d79299dca7b3d78594065b02e5e5765451110b27b`.
Upload logs and artifact metadata agree; upload reports 18 files
(source.txt, eight logs per profile, Clippy log). Archive member bytes
were not independently extracted. Overall job failed after the runtime
tests on pre-existing redundant closure borrow lint in unchanged mesh.rs
with the newly hosted stable Rust 1.101.0; formatting was skipped.

Separate one-line Rust 1.101 mesh closure compatibility adjustment
[documented separately](rust-1.101-clippy-compatibility.md). The
[actual current stable scope-only Clippy/format run 51602075441](https://github.com/OnourImpram/tria-rs/actions/runs/51602075441),
job 159493040110, commit `59e666b9a5c9938c70e0ab452aa20342d86eee2f`,
verified exact R30 source/test and compatibility hashes on Rust
1.101.0/Clippy 0.1.101. Strict scoped all-targets Clippy passed; only four
test formatting hunks failed, no production lib or mesh diffs. The
exact test formatting hunks are included here (whitespace and one
optional array trailing comma). No duplicate runtime tests were run
for this follow-up.

[Current stable artifact 17774307293](https://github.com/OnourImpram/tria-rs/actions/runs/51602075441/artifacts/17774307293):
1,820 B, SHA256
`04d2337d2e8ca3b98f2c0a92c861a027a1a05e54b815584328b5622384c88e98`,
three-file upload source/clippy/format. Exact clean behavior source
SHA256 `2491f3db7f4406c4f74deea527d726bb2fb936ff4db1c229ce949c30351e1bb0`;
formatted R30 test SHA256
`8e0490ca5f4c3bd0416cd178de107bd2bbfc827375a34d30faa74668ba16ff9d`.
Test-only format patch SHA256
`7159241dd4764e4ee3b8ae6fc658b8731690b79237071af6dbc83c039cc75359`.
Fresh integrated runtime and formatter validation remain required.

## Scope

Only actual R29 energetic wake/drive seeds may initiate wake traversal.
Reuse a sorted dynamic-solid adjacency index from already generated true
end-pose contacts, crossing ordinary awake intermediaries to reachable
dormant loads; static bodies, sensors, kinematics and held-contact pairs
cannot act as spatial bridges. Original restricted dormant/actual-driven
BVH candidate pass still performs exact narrowphase for truly omitted
pairs, not ordinary active spatial queries. Old manifolds retained,
new ones appended in deterministic canonical order, no re-integration
or trigger regeneration. Selective timer support attribution uses actual
restored fixed support in the same reached component; unrelated causes
and no-restored-support cases remain unchanged. No persistent indirect
drive no-sleep policy, broad CCD, or universal throughput claim. Exact
existing graph indexing/traversal additional work is proportional to
existing contact graph storage, with sorting cost, and legitimately
dense dormant overlap output can still be quadratic.
