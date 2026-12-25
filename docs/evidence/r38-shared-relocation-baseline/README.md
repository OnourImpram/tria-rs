# R38 shared relocation receipt coverage baseline

This local diagnostic uses the independently accepted **R37** final source distribution, produced by hosted run 51686061046, Linux graphics job 159772800943, artifact 17810426012. The exact final source is `ad9391c249681ae1e474d73f525ccce0743fa429` (tree `4f368c6d51dc3984a185db03366bf5dfb9e7c2e6`). Original outer ZIP: 21,318,961 bytes, SHA-256 `349ae989e9ef17b92e887f73a5310846f54416807c023d0f62e1564517799da7`. Original inner ZIP: 21,776,238 bytes, SHA-256 `bea5b96d2c4b2737369f6d3ab079f6503180cdf7c03f29ff6ad6285b2c449c5a`; 2,523 entries, 2,522 exact manifest rows, SHA-256 `7d2c01b8b0c730ea5aae60b45fa83efa7fb51fdfc00ba16ecf76117bcaae5579`. The independent prior extracted repack was byte-identical. The accepted original archive was not changed.

The exact test-only script `scripts/verify-r38-shared-relocation-receipt.py` (blob `6d8d96b6a5030435a1b86868d6467e762daa2856`, SHA-256 `52c6884120305140086f84991dc09ca00f8faf69e989ea11c25da0a948a98402`) runs without a compiler, package manager, or network. It independently derives the complete multiset of 26 literal shared include occurrences; checks 13 canonical per-crate copies and all 19 exact crate member inventories; checks 14 rewritten consumer Rust files; and exhausts all 22 product artifact yields on the untouched extracted source. A temporary disposable copy then has exactly one generated report row removed: `tria / examples/atlas.rs / crates/tria-assets/fixtures/gallery.glb / fixtures/gallery.glb`. All other source, nested archive, binding and gate fields remain identical. The old product validation still accepted the mutant, while independent occurrence checking found exactly the missing row. Original receipt records `confirmed_report_coverage_gap` and exit 0. This is a specific metadata coverage defect, not an authenticity claim or an assertion that the accepted R37 artifact itself is corrupt.

The original and mutant generated report bytes, original stdout, exact original exit and structured receipt are retained here. Receipt JSON and stdout differ only in object key ordering because the diagnostic writes the receipt with sorted keys but prints in insertion order. Original distribution bytes remain in the producing hosted artifact and are intentionally not duplicated.

## Evidence checksums

- `receipt.json`, 7218 bytes, SHA-256 `89389cbc9eae6f6c770b394b37b061cf46062b15cf3b03deb52be2f802c48e10`.
- `original-crate-check.json`, 57539 bytes, SHA-256 `7b8e12225b83efdd13bb3afae9f9db2986a70070e21cc738396959fca2e69975`.
- `mutant-crate-check.json`, 57384 bytes, SHA-256 `3a7c4d83b08c1f83d52a3b1f6e573514523b22ea028fc4a5fafa4dd9c8218d21`.
- `original-stdout.log`, 7218 bytes, SHA-256 `227760065b0cd0ef2541d203c749e3dbde026e9885eb0e816f7738f164a2594f`.
- `original-exit.txt`, 2 bytes, SHA-256 `9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa`.
