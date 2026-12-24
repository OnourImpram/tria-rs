# Round 29: discrete moving-kinematic contact eligibility

## Actual red baseline

Exact R28 parent `5e01be96b5c7a49c05aea1c602e875cd2b170c17`, tree
`5becf834d0d3841ab23ffa601f90c1a549d47108`. Test-only commit
`e514a8b1ed6056a30ead2ddb140dcda8b5c107b5`, tree
`f5c5a93cd24fbc8843c767d8aec1ed38f75847ad`. [Hosted native baseline
run 51595418348](https://github.com/OnourImpram/tria-rs/actions/runs/51595418348),
job 159470806765, actual debug and release each report **1 passed, 3
failed** with exact named mismatch assertions (cargo exit 101). The
positive stationary-solid, moving-sensor and AABB-only miss controls
passed. The workflow succeeds only as a deliberately classified red
baseline, not as corrected physics.

[Original red artifact 17772670169](https://github.com/OnourImpram/tria-rs/actions/runs/51595418348/artifacts/17772670169):
3,695 B, SHA256
`d5ca2562a47c3ffde49c8bd31d5acd3b118bacff49a9a27cc2fcc3d54acad005`.

## Actual corrected runtime

Scoped corrected commit `58e5cf55f9885c5b0b424f248a9960f8102c6894`,
tree `547532e07c0367529eae0b5994b9c6d95191917f`.
[Hosted run 51596894627](https://github.com/OnourImpram/tria-rs/actions/runs/51596894627),
job 159475739479. Exact original red test and corrected source hashes
verified by the job. The actual debug and release runtime/Clippy step
succeeded. The separate formatting step failed; its exact reported
format-only edits are included in the clean source. Full fresh integrated
format and runtime validation remain separate.

| Discrete fixture | R28 baseline | R29 corrected, exact same-order awake oracle |
| --- | --- | --- |
| Newly arriving kinematic, two sleepers | 1/2 contacts, vx [12, 0], rear asleep | 2/2, vx [12, 11.9765625] / [11.988281, 11.988281] depending ID order, both awake |
| Newly arriving kinematic, three sleepers | 1/3, downstream asleep | 3/3, vx [12, 11.098984, 11.098984] / [11.549492, 11.549492, 11.098984], all awake |
| Old-pose already-contacting driver at .06 m/s | 2/2, rear fixed/asleep: vx [.060000002, 0] / [0, 0] | 2/2, vx [.06, .059882812] / [.059941407, .059941404], both awake |
| Mixed dynamic/kinematic, kinematic contact sorted first | 2/3, vx [6, 0, 6], rear asleep | 3/3, vx [4.0000076, 3.9999847, 4.0000076], all awake |

The mixed dynamic-first cases already matched their awake oracle and
remain exact. Both load orders and both driver orders are tested.
All four public R29 tests pass in each corrected profile, including quiet,
sensor/miss and unrelated dormant controls. Independent private oracle
confirms a present exact contact can wake a dormant peer without duplicate
manifold, an omitted neighbor is restored, and an ordinary active body
does not expand the spatial wake graph. R28 public 3/3 and candidate
oracle 1/1, original 300-step stack 1/1, R27 fixed-support suite 8/8
including 1,200-step no-cycle and no-support timer all pass in both
profiles. The full unique scoped suites pass **293, 5 pre-existing
opt-in ignored, zero failed** each in debug and release: physics 197
(including docs), geometry 80, scene 16. Strict scoped all-targets Clippy
with `-D warnings` passes. Focused reruns are not counted again.

[Corrected artifact 17771763258](https://github.com/OnourImpram/tria-rs/actions/runs/51596894627/artifacts/17771763258):
29,569 B, SHA256
`25277c7c6f7b8e22a78a96edbdc1f8f3e406a5431394e9f2c78e3080948343a1`,
confirmed independently by hosted upload log and GitHub artifact metadata.
Upload log records 17 files; workflow writes source.txt, seven logs per
profile (r29, r29-oracle, r28, r28-oracle, stack, r27, full), clippy.log and
format.log. Archive member bytes were not independently extracted in the
unavailable local executor.

## Scope and preserved invariants

The former contact pass mutated sleeping flags before recording every
actual direct wake cause. This made simultaneous dynamic/kinematic
eligibility depend on which contact sorted first. Snapshot direct causes
before committing wake requests. Reuse the scoped dormant contact tree
for actual moving kinematic contact seeds, including an already-awake
old-pose supported primary at the current end pose. An already-present
exact contact can wake the eligible dormant neighbor without duplication;
an omitted contact still requires exact narrowphase. No ordinary
active-active spatial traversal, broad requery, second integration,
sensor wake, or arbitrary swept collision support. Departed old-pose
supports retain R25 behavior. Existing direct and joint-driven timer
handling and selective R27/R28 source synchronization remain; indirect
persistent no-sleep policy and exact long-duration drive trajectories are
not claimed. Dense actual overlap graphs can remain quadratic; this is
not a throughput improvement claim.

Formatted source SHA256
`6b0c0ec8f347b14ab4442a435d3dad7689f49d8fdbdc15675219d932ee02087f`,
formatted test SHA256
`df86fe12a092b2948d21449cc4b5b1219a6de457143f212ea4b533efceee5d76`.
Formatting-only patch SHA256
`a4d496612c7ae891b29848fa25e184d38911feef808007d0b2f4feb2f2f21d8a`;
exact logged differences are whitespace, equivalent single-expression
closure braces, and an optional array trailing comma. No runtime claims
for the formatted integration beyond that source equivalence until
fresh integrated verification.
