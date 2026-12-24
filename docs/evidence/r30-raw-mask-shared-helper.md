# R30 raw MASK shared test-module archive mapping

The R30 raw MASK source-only renderer commit
`c2727543c41d491e1f0b928a6f367469eb2d1f78` has the same tree
`b5338ec91490e076951c25dfb5e2fa30fab4c963` as the runtime-tested raw
renderer source `6af1c24c4b9db0ec494cdd193ef18a7157385981`.
Its native CPU test imports the local
`crates/tria-render/tests/support/r29_raw_mask.rs`. The actual GPU
test `r29_raw_mask_gpu.rs` imports that same canonical module through
a cross-crate literal Rust path; `r29_raw_mask_segments_gpu.rs` is
independent. Exact source anchor for this separate packaging delta:
R29 `505f0c74520c44e9fd0a460dda41e828eb5524c7`.

Declare only this exact canonical module in the existing explicit
shared-include allowlist, mapping to `tests/support/r29_raw_mask.rs`
in the consuming extracted crate. Do not duplicate the helper in the
live source tree, allow unrelated paths, or alter existing preflight
and destination-conflict rules. Add an extracted-crate offline
`cargo test --no-run --test r29_raw_mask_gpu --test r29_raw_mask_segments_gpu`
gate and bind that gate in the crate-artifact validation contract.

## Actual small-scoped fixture evidence

Python 3.12.16. Used a temporary isolated directory containing exact
source scripts with this patch and exact renderer fixture source from
the source-only runtime tree. No checkout edit, Cargo invocation,
archive compilation, or source distribution build.

Four actual synthetic `CrateIncludeTests` passed:
- `test_explicit_shared_path_module_is_copied_only_into_archive` (existing seam)
- `test_external_path_modules_reject_unmapped_conflict_and_missing` (existing seam)
- `test_raw_mask_shared_module_is_relocated_only_in_gpu_archive` (new)
- `test_raw_mask_shared_module_rejects_untracked_unknown_and_conflicting_paths` (new)

The new positive test proves source-only canonical bytes preserved,
local CPU include unchanged, only the GPU consumer relocated in
staging, independent segment test unchanged, and missing staged copy
rejected. The negative test rejects an existing untracked canonical
source, an unrelated tracked Rust module and an independently conflicting
destination; no files rewritten by rejected preflight.

An additional actual existing synthetic package inventory
`DistributionInventoryTests.test_only_declared_shared_includes_are_accepted`
passed with the new allowlist and continued to reject an unapproved
crate member.

Read-only preflight/staging over the four exact actual raw MASK fixture
sources confirmed local literal includes 1, external literal includes 1,
sole destination mapping:

```
crates/tria-wgpu/tests/support/r29_raw_mask.rs
    <- crates/tria-render/tests/support/r29_raw_mask.rs
```

Staged canonical helper SHA256
`6df2317549fd7b4aebc2f558d39dcf78b9cca71c870ec116daee0e98bf27216c`.
All four original source bytes unchanged, no live-tree staged copy.
The staged GPU include inventory verified. The newly added extracted
Cargo compile gate is **pending actual integrated crate packaging**;
synthetic/preflight success is not an actual crate compilation claim.
These common package/input-contract scripts require fresh R30
artifact bindings; no modification or reuse of R29 bound output.
