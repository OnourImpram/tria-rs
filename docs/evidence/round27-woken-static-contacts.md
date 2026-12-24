# Round 27 reconstructed recovery record: fixed support contacts after wake

**Recovery status:** The cloud executor was wiped after the original R27 isolated
physics commit `abc486caa1293ce668f3baa443afc6f347c3e4e4` had passed scoped gates
but before R27 was published. The original commit and local raw logs are not
asserted to exist. This source/test patch was reconstructed from retained tool
calls and execution results; it must be re-formatted, reverified on the restored
pinned R26 source, and assigned a new commit SHA. R26 remote `05def4d` was
reported safe; the original isolated R26 physics source was
`d9291597a1e94e868bc7b700fd2fdf80a599be0a`.

## Actual historical measurements before the wipe

R26 first-solve wake fixed response timing but static contacts omitted while
asleep remained missing from the end-pose manifold list. Zero-gravity radius
.2 unit-mass sphere at x=2, wall x=2.195, actual initial overlap .005000114;
awake striker +12 X from .5 left, step 1/60, zero damping/friction/restitution.
Both insertion orders, native existing R26 debug library; a linked R26
external wake precheck reproduced both velocities .5.

| Configuration | R26 actual: wall contact missing, total contacts 1 | Explicitly awakened R26 control / corrected R27: wall present, contacts 2 |
|---|---|---|
| Single sleeper against fixed box | vx=(6,6) | (.01171875,.01171875) |
| Single sleeper against fixed plane | vx=(6,6) | (0,.01171875) |
| Sleeping distance-linked pair, fixed box | (3.9999962,3.9999962,4.0000076) | (.22525406,.22525406,.45050812) |
| Sleeping distance-linked pair, fixed plane | same | same |

Far sleeper remained identical and its sensor overlap was present in all
eight cases. Fixed mesh reproduction matched box. The exact R26 native Cargo
baseline of six public tests returned two passing controls (stationary
kinematic support already eligible, directly joined pair excluded) and four
red regressions, including initially separated moving kinematic striker.
Final corrected tests compared actual full body/contact/trigger snapshots
against manually woken controls (both ID orders, box/plane/mesh, direct/island
wake, stationary kinematic, moving kinematic); no immovable conflicting drive
stability guarantee.

## Scope

Collect only post-narrowphase actual sleep-to-awake IDs, role-specific BVH
query with fixed non-sensor/non-kinematic zero-inverse-mass bodies over existing
end-pose bounds, plus fixed planes. Sort/deduplicate awakened IDs and bounded
pairs, respect directly joined and existing canonical pairs. Existing
narrowphase for newly eligible fixed contacts; merge into finite canonical
pair order and then plane/body order, preserving all previous contact order,
including swept contacts. No second integration or trigger pass, no dormant
dynamic partner requery, no wake-chain/solver/CCD expansion.

## First failed restoration / causal correction

The first implementation restored supports and passed six focused tests and
candidate oracle, but failed the original, unchanged 300-step
`box_stack_rests_and_sleeps` gate (28/29 physics library tests). Lower box
asleep timer .500, upper awake timer .400, y≈.4909/1.4791, upper velocity
(.00015801612,.00024279195,.012399852), angular velocity
(.009817587,.000023005196,-.0004301675), contacts 8.

Actual standalone timeline of prior R25 same no-joint path (R26 only changed
joint wake) versus first R27 implementation: both lower sleep at step30,
timer .5/.4. Prior missed floor contact at step31 led to velocities .081619
and .082330, both timers accidentally reset; both asleep step61 through1200.
First R27 restored floor at step31, speeds .000903/.007142, timers .017/.417;
top asleep step36 then awake37, repeating each 30 steps through1200, **never
both asleep**. Not a mere test threshold issue.

Approved actual repair: record energetic dynamic wake source→target relation;
if fixed contact was genuinely restored for target or its joint island and
sleep enabled, reset only that source's rest timer. No velocities, threshold,
solver order or unrelated source changes. No actual restored support means
unchanged source timer. The unchanged original 300-step test then passed;
new separate stack test verified no cycling and unchanged sleeping bodies
through1200 steps. Additional no-support test verified naturally accrued
source timer still increments exactly after a low-speed aftermath wake.

Original final historical scoped gate: **8/8 public R27, original 300-step
stack, and one candidate oracle** (120 bodies across 3 deterministic layouts,
400 coincident fixed-cross candidates, other active/dormant/kine/sensor
excluded). Full shared-cache release output was 280 passed, 5 intentional
opt-in ignored, zero failed (physics188/5, geometry76, scene16); strict Clippy,
fmt and diff passed. Shared cache reused one newer integrated geometry test
`mesh::tests::revalidation_checks_skinning_weight_domain`, so this was an
actual mixed-cache run, **not a clean fully pinned isolated-dependency
claim**. No further builds or remote push happened from the physics agent.
Fresh integrated dependency/source verification is required after recovery.

Recommended verification commands (not executed by the recovery script):

```sh
cargo fmt --all -- --check
cargo test --release -p tria-physics --locked --offline --test r27_woken_static_contacts -- --nocapture --test-threads=1
cargo test --release -p tria-physics --locked --offline --lib box_stack_rests_and_sleeps
cargo test --release -p tria-physics --locked --offline --lib woken_static_candidates
cargo test --release -p tria-physics -p tria-geometry -p tria-scene --locked --offline -- --test-threads=2
cargo clippy -p tria-physics -p tria-geometry -p tria-scene --locked --offline --all-targets -- -D warnings
git diff --check
```
