# Round 28 proposed dormant dynamic contact wake closure recovery

This is a recovered, UNVERIFIED proposed implementation after the second
executor wipe. Apply only to a pinned recovered R27 tree, format, run red
baseline and all debug/release gates before integration. The original R27
fixed-only restoration and stack sleep thresholds remain unchanged.

Actual prior native measurements linked read-only to integrated R27 debug
physics artifact SHA256 734c4efa46611ce0ad054808c4de941fe27f94b4870663abe8630f3d9f3a40b5
at physics Git blob 65d85554f5357f5d23e57ff57523a8a4b04261eb with R27 fixed
wall precheck (two contacts, load vx .01171875). Unit mass radius .2 spheres,
zero gravity/damping/friction/restitution; .395 spacing, natural sleep,
projectile starts .5 units behind and moves at 12 X for 1/60 s. Both insertion
orders and chain lengths 2, 3, 4: actual one contact, vx (6,6,0,...), momentum
12 while downstream sleepers stay dormant. Explicitly wake-all creates
2/3/4 contacts and preserves momentum 12 exactly, with iterative order
effects (length2 vx 4.0000076,4.0000076,3.9999847; length3 forward
3.0058594,3.0058594,2.9941406,2.9941406 / reverse
3.0058594,3.0058594,3,2.9882813; length4 forward
2.469246,2.469246,2.3735504,2.343979,2.343979 / reverse
2.469246,2.469246,2.4326935,2.3595886,2.269226). Wake-front-only makes two
contacts but loses momentum to the dormant fixed peer (p=.0234375).
Far sleeper, geometrically missing corner with overlapping AABBs, and
moving-sensor-only or energetic geometric-miss controls remained dormant.
No raw logs are claimed to have survived the executor wipe.

Proposed bounded BFS: energetic dynamic wake targets and dynamic joint peers
only; one formerly dormant bounded-dynamic BVH conditional on seeds and
relevant entries. Exact end-pose narrowphase and held exclusions, each
undirected pair at most once by processed flags, stable candidate ID order.
Joint members indexed once for actual closure, not every candidate; fixed
anchors remain independent. All real dormant-contact component peers wake
before solver, no AABB-only/sensor wake, pure kinematic-only wake path
unchanged. Stable finite pair merge reuses R27 ordering and fixed support
restoration afterwards. Only actual dynamic wake sources whose target
component had restored dormant contacts restart the rest timer, in addition
to R27's existing narrow fixed-support rule. No reintegration, no trigger
regeneration, no solver/CCD expansion. Per visited-body query plus actual
candidate overlaps; worst dense contact component can still be quadratic.
No-impact, candidate oracle, 300/1200 stack and original regression suite
required. No new timing/stability or cross-order replay claims.

Suggested verification after restoring pinned R27 and toolchain:
cargo fmt --all -- --check
cargo test --release -p tria-physics --locked --offline --test r28_dormant_contact_wake -- --nocapture
cargo test --release -p tria-physics --locked --offline --lib dormant_contact_closure
cargo test --release -p tria-physics -p tria-geometry -p tria-scene --locked --offline -- --test-threads=2
cargo clippy -p tria-physics -p tria-geometry -p tria-scene --locked --offline --all-targets -- -D warnings
Also native debug, original stack and R27 long/no-op gates. If old acceptance
regresses, retain red evidence and stop instead of relaxing thresholds.

## Hosted expected-red and selective timer gate

The exact R27 test-only candidate b85382d8 was actually run on hosted native
debug and release (run 51589836149, job 159452212452; artifact 17768473698).
The expected-red gate passed: the first two-sleeper case reported one actual
contact versus two manual-woken contacts, velocities [6, 6, 0] versus
[4.0000076, 4.0000076, 3.9999847], conserved momentum 12, then failed the
exact contact-count assertion. This is a red baseline, not a successful
corrected implementation test.

The approved selective rest-timer control adds two naturally resting light
impact sources with independent dormant targets. Only the source whose
target reaches an actual restored dormant contact component may reset its
timer; the unrelated source must retain its accumulated time plus dt. This
control runs both ID orders, verifies velocity and momentum bounds, and is
still unexecuted on the proposal.

Corrected candidate gates (run each in both native debug and release):
- `cargo test --locked -p tria-physics --test r28_dormant_contact_wake -- --nocapture --test-threads=1`
- `cargo test --locked -p tria-physics --lib dormant_contact_closure_matches_exhaustive_contact_component`
- `cargo test --locked -p tria-physics --lib box_stack_rests_and_sleeps`
- `cargo test --locked -p tria-physics --test r27_woken_static_contacts`
- `cargo test --locked -p tria-physics -p tria-geometry -p tria-scene`

Keep the original 300-step stack test and 1,200-step no-cycle acceptance
unchanged, including no-support source timer and sensor controls. Use two
build jobs and the locked toolchain, strict scoped Clippy, and workspace
rustfmt check. No universal performance or large-scale CCD claim. Existing
exact narrowphase pairs are unique; dense returned candidates and legitimate
contact manifolds can be quadratic, with per-body candidate sorting adding
logarithmic cost. No corrected test or compiler success is claimed yet.
