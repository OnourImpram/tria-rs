# R28 archive path correction and renewed Web binding

Original candidate `5e01be96b5c7a49c05aea1c602e875cd2b170c17`,
[run 51594653398](https://github.com/OnourImpram/tria-rs/actions/runs/51594653398),
Linux job 159468237559 failed before builds with:

```text
2026-12-24T13:27:40.6255999Z ##[group]Run python3 scripts/crate_bundle.py --preflight
2026-12-24T13:27:43.5043467Z Shared include preflight failed:
2026-12-24T13:27:43.5044537Z crates/tria-wgpu/tests/r28_point_shadow_seam_gpu.rs: unsupported external #[path] crates/tria-render/tests/support/r28_point_shadow_seam.rs
2026-12-24T13:27:43.5131573Z ##[error]Process completed with exit code 1.
```

This is a real archive-integration error, not a GPU test result. The correction
is explicit, single-source module mapping and archive-local path validation,
with negative controls and a new extracted-crate compilation gate. Corrected
source `249ad264d8368138f5a47b3aaa7417c2599c607e` (tree
`d450d26c820a7f9b572ced2aa3dc895841cc9bcb`) changes only five packaging,
inventory, test and documentation files. Common binding inputs changed, so
the previous generated binding was deliberately not reused.

Actual fresh rebuild [run 51597264280](https://github.com/OnourImpram/tria-rs/actions/runs/51597264280),
job 159476977489, helper-only commit `2e21823830a4a0a53d5670a12d83e1795a1ca9d1`, succeeded.
Artifact 17772834077, 4,644,717 bytes, independently verified SHA-256
`3d4b54a6a421e6878b3c5c3a19c473dd0526baf150c9748308bed8dc346e7483`.
All 32 manifest entries were independently checked. Raw/stored log receipts
record any trailing whitespace normalization. The temporary helper workflow
is not included in the candidate.

- Actual preflight: 29 local and 24 external literal references, 372 source
  files and 12 mapped destinations. All 19 staged crate inventories pass;
  the exact canonical Rust module bytes match and checkout remains unchanged.
- All five formatting checks, seven Python suites (58 tests), dependency
  notices (78), fresh Web binding (207 inputs and 11 outputs), TypeScript
  and 242 Node SDK/gate tests pass, zero failed or skipped in Node.
- Actual npm package 61 members, 2,372,709 compressed and 7,366,939 unpacked bytes;
  SHA-256 `4d1f17453d81272dc5a5838f2aa0d691e8028ee8c36f81ef010ab063635be438`.
  Independent member hashes match; installed strict declarations, fixture-free
  CPU quickstart and three ribbon poses passed. The newly generated GPU module
  bytes differ from the previous helper; this is not evidence of a semantic
  rendering change.

The complete corrected candidate still requires full release validation,
including the new extracted GPU crate compile and existing actual graphics
gates. No main merge, npm publication, physical GPU or universal parity claim.
