# R38 exact shared relocation validator correction

Original evidence is in [the guarded baseline](../r38-shared-relocation-baseline/README.md). Exact source correction `472f9619dd57fb631e40f056000fa2580e0cc039` / tree `307afde26770cfbdfe84b4340221e30578f96f30` changes only `scripts/package.py` and its existing synthetic regression suite. The validator derives the expected occurrence multiset from tracked Rust literal include/module references, limits each crate archive to its exact required canonical shared destinations, compares shared copy bytes with the tracked canonical source, and rejects a missing, duplicate, fabricated or malformed receipt row. Existing build binding and gate requirements are retained. Legitimate repeated references require repeated receipt rows, but only one canonical archive member.

## Causal replay on the accepted original artifact

The exact earlier diagnostic ran again against the same immutable R37 source-distribution ZIP, with candidate `package.py` code loaded in memory only. Original extracted `package.py` bytes, report, source, bindings, actual crate and Studio bytes, and original ZIP all remained unchanged. The generated original and mutant report bytes match the baseline byte-for-byte and are not duplicated. Original 22-artifact gate and all 26/13/14 occurrence/canonical-copy/rewritten-consumer controls passed. Removing the same one occurrence now produced the precise missing atlas relocation error; the exact original was accepted. Exit 0, `no_gap_observed`. This is a causal validator result, not a rebuilt package, authenticity assertion, or release claim. A fresh integrated build and distribution verification are still required.

The exact replay driver expects the accepted hosted artifact at `tria-evidence/r37-distribution-independent-audit/original.zip`, the exact test-only script saved as `tria-evidence/r38-shared-relocation-test-only-original.py`, the candidate `package.py` saved under `tria-evidence/r38-release-correction-preflight/`, and baseline reports/receipt saved under `tria-evidence/r38-shared-relocation-baseline/`. It uses only the prior exact original report mutation and independent guard.

## Local preflight

- Package inventory suite: 14 passed, including missing and duplicate receipt occurrence, wrong crate/destination, missing canonical copy, unrelated globally allowlisted copy and wrong bytes with rebound synthetic outputs.
- Web binding tests: 9 passed; dependency inventory: 6 passed; native readback attestation controls: 4 passed.
- Initial release-quality test on an extracted copy failed at the source manifest check after replacing tracked scripts (23 of 24 ran successfully). A disposable Git-index copy retained all 2,511 exact tracked names and the same suite passed all 24. Both original logs are preserved.
- Local offline Cargo fixture could not run because the computer did not have `cargo`; the original failure is retained as an environment blocker, not evidence of a product defect or an offline gate pass. Hosted mandatory offline control remains required.

No original archive or generated report is duplicated here.

## Exact local evidence hashes

- `corrected-receipt.json`, 7389 bytes, SHA-256 `fd9d49f44b7381f4440b2a6eb69c9791dbc88298f966dbd29a9183a8fd142a57`.
- `overlay-replay-receipt.json`, 888 bytes, SHA-256 `7a90c7d9c1e7cecfd6849da89276289f5776a29761a8da1b8fca5412d1ffc515`.
- `overlay-driver.py`, 3995 bytes, SHA-256 `09799d5bf134ae2d34855852ec57aa75912d62a4d55db2c93e06136f4dc9ea38`.
- `overlay-stdout.log`, 8277 bytes, SHA-256 `c9d9864d22d2e28ea4deb07f14bc32ef9aee37f50fdb17abc9de504c866a8059`.
- `overlay-exit.txt`, 2 bytes, SHA-256 `9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa`.
- `local-preflight-receipt.json`, 1581 bytes, SHA-256 `e6197558f5b2297b3721024e9e5f33dfaea4867d884c3fee863416fd4d16ccff`.
- `index-copy-receipt.json`, 310 bytes, SHA-256 `a48b7bddf6ee3c4dcb235fa81460999e0a730daaa65457733c96d1acf37f3af2`.
- `test_package_inventory.py.log`, 113 bytes, SHA-256 `8ecbc66ea308152018da96106229fd6db4f2aba1024237634ded536fdf7e484d`.
- `test_release_quality.py.log`, 1122 bytes, SHA-256 `0d8cdda7b145a16dd751a1227f470b4fe37883b75ff85132b56b743d3bbbe9d5`.
- `test_release_quality-index-copy.log`, 123 bytes, SHA-256 `8cd0f4913b8c0c72fa3f32aa224c1378baba44359a8e0b176c1a37e3fe723f0b`.
- `test_web_sources.py.log`, 107 bytes, SHA-256 `21f5e27fcdb7bd06707c22928f63bf0b8409a08921373613cda49d8df658b7bf`.
- `test_dependency_inventory.py.log`, 104 bytes, SHA-256 `d8788fb668ab485288228ba408880db88f6bc1e91fecb5466716ec0bebc051a5`.
- `test_native_readback_evidence.py.log`, 102 bytes, SHA-256 `feabb4add9e2ca3374e538560634d1ec97dc4f4ce89aab12f3d726e36ea9b2f6`.
- `test_offline_gate.py.log`, 1384 bytes, SHA-256 `6fa0828ae2f631d67d86acfb86c9e3c43629736dac5625bc1c6cdb3467aeafc7`.
