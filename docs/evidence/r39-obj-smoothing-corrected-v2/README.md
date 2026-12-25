# R39 OBJ smoothing/material seam: corrected native v2

This is the successful corrected **native** gate, not a new feature-wide or browser release claim. R39 is a documented compatibility enhancement: for generated normals, an OBJ material change now preserves the same source-position/smoothing-group accumulated area normal across batches within the same existing mesh boundary. Existing off/group/object separation, authored normals, source color/UV, material assignment and limits remain covered. No OBJ Web SDK API is added.

## Exact provenance

- Original guarded baseline: [run 51700361048](https://github.com/OnourImpram/tria-rs/actions/runs/51700361048), native 5 positive controls / 5 specific desired failures, Cargo exit 101. See `../r39-obj-smoothing-baseline/` for its one original raw archive and actual audited receipt.
- Initial corrected v1: [run 51701734646](https://github.com/OnourImpram/tria-rs/actions/runs/51701734646), original 10/10, supplemental 1/1, prior OBJ 9/9, GLB 9/9 and strict Clippy passed; wrapper failed only its separate fmt check (four emitted fixture-only hunks). Its original is preserved separately in the no-ref evidence object `d5efa238c0d60e115687706e94bf08254978285a`. The raw formatter proof normalized exactly those two test files; no importer semantics changed between v1 and v2.
- Corrected v2 source: `6da82cb4b7cbe37b0f95c8675deaa59a9547136a`, tree `6b65afd1acd86bbd6754f8f2c233e10686e96edd`.
- Workflow-only helper: `0ce05d08ad512f787b5fac94df902501d4f68327`, tree `b7c7d4974dfff02f3be763b29268fd5e0b3d1099`, exact workflow SHA-256 `28fc8f9d7478a16c08878d5c5078752e6469d19947823ddce9b7e6460a1fbd9c`.
- Actual [run 51702579837 / job 159827281800](https://github.com/OnourImpram/tria-rs/actions/runs/51702579837/job/159827281800), wrapper success. Provider artifact 17815429231, original 19,124-byte ZIP SHA-256 `450928bcb20764cb5b471c40346423896c07f997e971815f8cc17cf93fdd7906` preserved once as `original.zip`.

## Actual result

| Independent command | Actual outcome |
| --- | --- |
| `cargo test --locked -p tria --test r39_obj_smoothing_material_seam -- --test-threads=1 --color never` | 10/10; exact original guard returned `observed_no_gap`, exit 0 |
| `cargo test --locked -p tria --test r39_obj_smoothing_unequal_area -- --test-threads=1 --color never` | 1/1; unequal-area nonadjacent smoothing-group control |
| `cargo test --locked -p tria --test r37_obj_vertex_color_fidelity -- --test-threads=1` | 9/9 |
| `cargo test --locked -p tria --test glb_round_trip -- --test-threads=1` | 9/9 |
| `cargo clippy --locked -p tria-assets --all-features --all-targets -- -D warnings` | exit 0, finished actual dev profile |
| `cargo fmt -p tria -p tria-assets -- --check` | exit 0, empty log |

The native commands ran in Linux CI on Rust/Cargo 1.101.0. The Cargo workspace manifest emitted the pre-existing unused authors-field warning; no lint failure. The original test names and fixture data remained unchanged by the authorized formatting normalization.

## Independent audit

`independent-audit.py` is the exact executed offline replay, `independent-audit-actual.json` its actual stdout. It verified the outer byte length/hash, ZIP CRC and 19/19 member hashes (20 unique members including the manifest), all 98 source mode/blob/SHA-256/byte rows against the immutable Git source and its complete diff from R38, exact normalized fixture bytes, exact original guard embedded in the helper and 12 pure classifier self-controls. Replaying the native log produced the byte-identical hosted receipt SHA-256 `68ff1da05b2efe1cffee90dc506be9677a166ac2a9cce7bdfd231f35ef4e65fc`. The supplemental and both prior harnesses each contain only their expected named passes and exact zero-failure summaries. This replay does not execute native tests again.

To reproduce the archive audit with the exact source history and workflow available locally:

```sh
git show 0ce05d08ad512f787b5fac94df902501d4f68327:.github/workflows/r39-corrected-native-v2.yml > /tmp/r39-corrected-native-v2.yml
python3 -B docs/evidence/r39-obj-smoothing-corrected-v2/independent-audit.py \
  docs/evidence/r39-obj-smoothing-corrected-v2/original.zip . /tmp/r39-corrected-native-v2.yml
```

The full integrated feature variants, package and cross-platform mandatory gates are separate checks.
