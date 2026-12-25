# R41 exact bound distribution and independent byte-identical repack

The exact bound candidate is `af0a66214dbf975bb8ef6104b16689741ac92ee1`, tree `d5354284229f1abd31f354b1ce154867319aee81`, parent `a05b431d3ae4bc9a5c58ea3c72a5acd7dc24bb2b`. Its fresh producer source is `695afb75262afed5602b714bb01743a6a91108cf`, tree `5ba9ce3fabbf25716f429e272d101bc98dfa3422`. All 4170 checked-out source files (excluding the two root metadata files) match the immutable final Git bytes and the checkout's 4171 digests.

The exact standard workflow [51730023082](https://github.com/OnourImpram/tria-rs/actions/runs/51730023082), Linux graphics job 159916633220, completed successfully, including the actual Studio, Web runtime, local crate packaging, source distribution and archive verifier steps. This is the original successful Linux distribution producer, not a replacement run or an assertion about the other six mandatory jobs.

The sole original provider artifact 17826829033 was downloaded once:
- Outer ZIP: 29,781,444 bytes; SHA-256 `f903414ce37ae7c681d3e230beb2feb4d89740096c281605c57e4b4ddfc57630`.
- Inner original `tria-rs-source.zip`: 30,556,084 bytes; SHA-256 `aec60f11eb1b70358554466309d6166f2e2e89ba24d517d36ed08d427bac8bcb`.
- 4194 unique entries, CRC checks passed, 4193 manifest hashes; manifest SHA-256 `5fc658b612d988c073a5ac5b02561130db21f343bd0d9c48c8b3fc4ba2856050`.
- All 4170 tracked source files exactly match the final Git manifest; independent sorted source digest `7100fd4a24298eba7aafe18957379273515d21d27b6475139ec6630bc78d9c47`.

The independent audit checked all 22 generated artifacts and six required archive gates, 19 local crate identities, all 481 source-derived nested member byte rows (379 ordinary, 14 sanctioned rewritten, 13 canonical relocations, 38 licenses, 18 generated READMEs, 19 staged Cargo.toml.orig). The 19 staged manifests contain exactly 66 sanctioned dependency pin insertions. The separately pre-derived expected-only row digest `dbf30743d0fbf184897481145f9d32d87f14fe9d7abd54cd2bb79981aaf4ca39` matches the actual rows; the actual complete independent comparison receipt digest is `4ec749a35b7c3a48dc864c94fcfb0db629fcbed87038313e05634571fdbf9c60`. All 75 generated canonical rows and all 26 shared occurrence receipts match. The actual source bindings cover Web 209 inputs/11 outputs, Studio 189/1 and crates 426/19. The generated binding and stamp match the exact fresh producer and final source.

From the clean extracted provider inner archive, the actual product verifier passed all 4193 digests both as archive and extracted tree, the actual fresh Web binding was current, and `scripts/package.py` repacked without a build, producing **byte-identical** 30,556,084-byte inner output. A separate byte comparison confirmed equality; the audit also checked every extracted file remained unchanged. The distribution counters are 4192 project files, 70,509,395 project bytes, 371 Rust files, 155,823 Rust lines, 5,770,251 Rust bytes and no vendored sources. This does not claim any fresh build, runtime or vendored-offline result from the local repack.

The original large provider ZIP and the identical inner/repack copies are intentionally not duplicated into the source repository. The exact provider identification, audit source, configuration and actual full stdout receipt are retained here once. To replay against the exact original artifact and a checkout that contains all pinned Git objects:

```sh
python3 -B docs/evidence/r41-final-distribution-repack/audit.py \
  /path/to/exact-provider-outer.zip /new/isolated/output . \
  docs/evidence/r41-final-distribution-repack/config.json
```

Do not substitute a rebuilt artifact or an archive from a different commit. The destination must not exist before the audit. The audit validates the pinned provider archive, exact source and staged members, and performs no compiler or runtime work.
