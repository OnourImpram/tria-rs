# R40 hosted integrated fresh Web and release proof

The sole actual fresh producer was source `42b72ee86f9f196d18907980d4de66056026e03c`, tree `f959b0595333e811af9968dfc07052afda35e2da`, helper `aed21f77f92d67c2e9e47584dc682fc06a76712a`, tree `8c845df3790170a823d1227aebff2e7b050c8550`. Its temporary workflow `.github/workflows/r40-clippy-first-web.yml` had exact Git blob `1a6dba9b4479f5d8be7d85061ee1e2b009161b27`, SHA-256 `ae597f41d6d4ec07431385f6a8f59afe4832b194228281c63a067151610d1b4f`, 217,027 bytes. Actions run `51714735741`, job `159866950292`, completed success; all 22 configured steps passed, except the alternate failure-only upload was correctly skipped. No workflow, ref or publish operation is included in the promoted source.

## Actual producer artifacts

- Sole provider artifact `17820588441`: 5,001,634 bytes, SHA-256 `c94cb25ed6bee875bfe6ee76c4e839df98a48c1877785d8dedbe299be990097a`, 239 entries/238 complete raw checksum rows, manifest SHA-256 `07442de0e1337165e29080005368db4e3af42483f6b95fbb10af6fa5eebb43c6`. All member CRCs and hashes were independently verified.
- Genuine freshly compiled `@tria-rs/web@1.0.0` archive: 2,431,698 bytes, 65 exact regular members, 7,535,399 unpacked bytes, SHA-256 `e743e641a575b38215aba157d3c839aae2cd02f7ff0be4ac03a9d827f9bc7727`; complete package report SHA-256 `0cbbeba174c06bb76796952fa8bed9a0204e7ddd70d2b644ca0c3329e4c7b365`.
- Fresh actual Web 208 inputs/11 outputs, binding SHA-256 `a9dd24518d1feab25468dffc14f1019b7d805fb1a970456cdc9a7419aaac3977`, source/output stamp SHA-256 `59eb803f892b894056c0a86e300e0ab9bf324a2b1e6510afd3d56a46831dc390`. CPU WASM 1,543,461 bytes SHA-256 `72881aadce7522c65d67d54b7ba86c5a9be51a5bac2bf4c0863dabc721f251fe`; GPU WASM 4,704,001 bytes SHA-256 `d81de271f7b13b721a9d45915c7615b9b5951a823c2a78cefebc4fe80e7934a5`. Exactly seven generated paths change; six generated paths are verified unchanged and are not copied into the evidence directory. Genuine compiled SDK distribution changes exactly `dist/images.js`, `dist/images.js.map` and `dist/types.d.ts` against the previous package, with other emitted SDK members byte-exact.

## Actual gate scope

Workspace strict Clippy and all five formatter manifests passed before any fresh Web build. Native assets 103/97/112, minimal/default facade 230/239 in 37 harnesses each (one retained ignored per profile), 60 exact named cases in each including 14 original R40 dual-UV tests per profile, seven disabled-asset fixture boundaries, both exact native host raw selectors each one pass/69 filtered. The seven Python release suites passed 70 tests (24/22/9/6/4/1/4) including the genuine cold Cargo offline test and missing standalone vendor negative; actual stage preflight checked 19 package inventories, 30 local and 26 external occurrences, 13 canonical destinations, 14 rewritten consumer files, 386 ordinary/rewritten and 75 independently source-derived generated member expectations. The staged inventory is not a claim that final candidate's `.crate` archives have yet been built or verified.

Fresh SDK actual 354 tests and installed 88 tests passed, with all 65 installed member bytes unchanged after execution and six focused public declaration compiler cases (12 resolution rows), generic strict Bundler/NodeNext smoke, prior raw GLB/mesh extras/texture/control gates retained. The actual inherited stale Web binding rejection is retained separately (expected original RC1 before successful fresh rebuild). The VideoFrame TypeScript/source and new native WASM outputs are actual fresh bytes; genuine VideoFrame and temporal-owner browser results are independently gated on the final candidate, not claimed by these Node and native host tests.

## Lossless raw retention and replay

The original provider ZIP and nested npm tar are identified above and not duplicated in Git. Every other raw member is retained exactly or recoverable byte-for-byte using `raw-member-storage.json`. The original `SHA256SUMS` is preserved verbatim. Eleven text logs have one terminal LF removed solely for clean Git whitespace; appending the recorded single LF recovers the original exact hash and byte count. No other raw log bytes were changed. Package binding, stamps and generated outputs are stored only in their canonical package paths. The six unchanged generated members remain at their existing package paths. The original npm report is retained verbatim here.

Two independent actual archive audits passed (pure readback; no recompiled or rerun product tests). `independent-audit.py`, `independent-audit-config.json` and `independent-audit-actual.json` are the exact full root audit. `release-independent-audit.py` and its exact actual JSON additionally rederive the helper's 167 source pins and 199 post-run byte checks, the 75 expected generated rows directly from immutable manifests, and replay both R40 native guarded results from complete actual facade logs. Both verify the actual package members and the three emitted SDK deltas. Source and immutable helper objects can be retrieved by exact SHA for independent reproduction.

```sh
python3 -B independent-audit.py ORIGINAL.zip REPO independent-audit-config.json
git show aed21f77f92d67c2e9e47584dc682fc06a76712a:.github/workflows/r40-clippy-first-web.yml > /tmp/r40-helper.yml
python3 -B release-independent-audit.py REPO /tmp/r40-helper.yml ORIGINAL.zip
```

This directory is scoped to actual fresh producer evidence only. Native corrected originals, final browser/device replays, release distribution checks and any publication decision are separate.
