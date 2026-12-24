# R30 integrated current-stable fresh Web receipt

The first joined source-only commit `0195a58ea5b47a526384407c1f755f81fc3e50da`
(tree `00b480b9dd02fd01ad93c5df1ddc876ef7781723`) had inherited R29
generated outputs as stale placeholders. Its exact temporary
[hosted helper 51611060301](https://github.com/OnourImpram/tria-rs/actions/runs/51611060301),
job 159523140994, passed full workspace current-stable strict Clippy,
then failed the first formatter on a single projected-conic array line
wrap. Remaining stages did not run. Original failure artifact 17776829668,
4,450 bytes, SHA-256
`a9f4f908b6fadfa3ba6e176d55a3558f9c59a7a9bdc775c7a40aac8bf3416186`;
the eight actual failure files and raw/stored receipt are retained in
`first-format-failure/`.

The corrected source commit `12480113842e2fc53a88d96aa76bfde30dd6ecb4`
(tree `47a10384598e4c01de6fca2734c42448703db6f1`) changes only that
exact reported formatting, not the conic mathematics. Temporary
helper `60ddb7a24486cd562842476163e4e5892b640f51` detached to that source.
Its [actual v2 run 51611617510](https://github.com/OnourImpram/tria-rs/actions/runs/51611617510),
job 159525035444, passed all steps. Temporary workflow changes are not
included in this bound source.

Artifact 17777869713, 4,697,071 bytes, SHA-256
`efe9f523321a638ed23455b4bc4e77ca1236c0ca9b635ed960332eee1e8260bf`.
All 55 ZIP members and 54 manifest digests independently verified,
including actual exact source/helper ancestry and all 61 installed tar
members. Text log raw/stored digests and lengths are recorded individually;
only terminal blank lines in the Rustup and TypeScript logs are removed
from the stored copies; the original artifacts retain the exact bytes.

- Actual Rust 1.101.0 (LLVM 23.1.8) full workspace all-feature/all-target
  strict Clippy, five manifests, seven Python suites (60 tests), 19 staged
  crate inventories, 13 canonical shared relocation destinations and exact
  stale-input rejection passed **before** fresh dual WASM emission.
- Fresh Web binding: 208 inputs/11 outputs; stamp 219 rows, source digest
  `1b17f0ed6db8f717a5c82ec480d7b05dd6a6eef1175dbebe61adc01f081449a3`.
  Binding SHA-256 `d34913982868b974fb051589db9eeb5f2cc074b82e7dbac1494c02b1c5fe36e0`.
  Both output modules and all notices/declarations match the installed tar.
- 6 focused PLY source tests, 253 overall SDK tests and 15 pure lifecycle
  tests passed, with zero failed or skipped entries; 78 dependency
  notices and TypeScript verified. Both module variants executed the CPU
  renderer in the PLY source tests. Center red controls: degree 0 178/178,
  degree 1 152/200, degree 2 193/158/193, degree 3 137/210; full actual
  degree 0/1/3 RGBA hashes match across the two CPU variants.
- Installed package 61 members, 2,386,667 archive bytes, 7,386,896
  unpacked bytes, SHA-256
  `2e32296bc792fcb596745695353a5c5053920a909a2fcf22c54ddfffa44674a1`.
  Both packed public and raw PLY declarations are present. Strict
  installed Bundler/NodeNext type checks, existing CPU quickstart and
  ribbon witness passed; they do not themselves run the new PLY method.

The Web binding is verified again on the exact integrated source. This
receipt is **not** the full release: actual cross-platform native,
graphics/Studio, the six extracted crate compile/test gates, final
distribution and separate strict forced WebGPU/WebGL2 PLY witnesses
remain required. No physical GPU, model producer fidelity, Three.js API
or performance parity, main merge, or npm publication claim.
