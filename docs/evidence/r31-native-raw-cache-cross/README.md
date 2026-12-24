# R31 named native raw MASK lifecycle and projected PLY/EWA composition evidence

This is an evidence-only record of the first real test-only R31 native run, **overall red solely on formatting**. It preserves the original ZIP without rewriting or duplicating it. This is not a release candidate or a new run.

- Exact tested source `d32ba0c1cda866748aa91b6331d1e2d2d936a708`, tree `f6e1411d516c0c94847a1ceed8775ba482b4468d`, detached and tracked clean, on final R30 `8a15dc8e8f639b41ebd7b7a6259104af2d0b24c9`.
- Workflow-only helper `1df00ad4908b5339dfacfbb0091da9bcec0c9266`, [run 51617900634](https://github.com/OnourImpram/tria-rs/actions/runs/51617900634), [job 159546142498](https://github.com/OnourImpram/tria-rs/actions/runs/51617900634/job/159546142498).
- Original artifact 17780847256, `17780847256.zip`, 10,776 bytes, 11 members, SHA-256 `20a074908d75ff1c77296003b9d196f5bd5e44ce95762f9684413698075c337d`. Independent re-download verified SHA, archive CRCs and unique portable member paths.
- Rust/Cargo 1.101.0, llvmpipe LLVM 20.1.2, Mesa 25.2.8-0ubuntu0.24.04.5, native CPU Vulkan; separate actual Full1x, Full4x MSAA, forced Tier1-1x. Tier1 is a Vulkan capability profile in this run.

## Actual named scope

All four one-test commands exited zero, individual test results passed with zero failed/ignored and no NOT RUN marker. Strict all-target/all-features Clippy exited zero. Formatting exited one; the mandatory final guard correctly returned failure. The named-runtime markers were emitted before the independent formatting guard:

```text
R31_NAMED_CROSS_EXACT cpu=2 gpu=6
R31_NAMED_RAW_CACHE_EXACT churn=36 bytes=3 limits=3
AssertionError: {'cross-cpu': 0, 'cross-gpu': 0, 'churn-gpu': 0, 'bytes-gpu': 0, 'clippy': 0, 'fmt': 1}
```

- Strict PLY-derived projected EWA plus varying raw MASK: both CPU angles and six GPU tier/sample/angle cases passed exact complete same-backend RGBA, CPU direct-depth equality, bright-lobe and actual near-versus-far controls; bare line coverage equal and GPU cache lazy/repeat/retirement counts as asserted.
- 36 churn cases (12 cycles across each of three modes) passed exact independent color/coverage witnesses, old Frame ownership, logical cache entry retention and retirement, alternate bytes 192, one lazy upload and zero repeat. Explicit source/image uniqueness across prior cycles and cache clear controls remain in the Rust tests.
- Three 32,768-index-occurrence cases passed exact 3,145,728-byte alternate, ordinary reference RGBA, upload count two, repeat zero, and retirement zero entries.
- Three actual constrained device cases passed 131,072-byte maximum; 1,364 occurrences/130,944 bytes fit, 1,366/131,136 rejected with the typed guard before alternate allocation, same-source ordinary recovery zero uploads and exact reference RGBA, then exact-fit/repeat/retirement controls.
- An independent parser read the archived raw logs, checked all 50 complete runtime marker rows and 12 actual adapter rows with unique modes/cycles/angles and every expected field/byte value. Mode/angle/cycle arrays matched the original generated receipt exactly. The original tests compared complete RGBA and CPU depth in process; this archive contains logs and receipts, not raw RGBA or PNG files.

## Exact formatter-only correction

Source-only child `7112603ba95f43121b0a78c0c62fbebd44d140e4`, tree `00dd18489bc0ca4ecaea7b3ec5ac558ff3bdb560`, parent exact tested source above. Applied all ten hunks verbatim from original `fmt.log`, matching original line positions and every context line. `gpu.rs` changed only whitespace/line wrapping in the new test-only block (3/11 added/removed); cross fixture changed line wrapping, added a trailing import-list comma and removed one redundant expression closure block (21/11). No existing renderer behavior, assertions, thresholds, paths, or test registrations changed. Re-fetched both exact resulting Git blobs. The formatter-only child itself has **zero execution**; strict fmt/Clippy and full integrated gate remain pending. Do not claim the previous overall run passed, or infer an executed formatter pass from reconstructed text.

Verify the preserved original artifact without a renderer build:

```sh
sha256sum 17780847256.zip
unzip -t 17780847256.zip
unzip -p 17780847256.zip source.txt
unzip -p 17780847256.zip rc.txt
unzip -p 17780847256.zip guard.log
```

The manifest records original 11 member hashes, exact source and formatter lineage, receipt/row checks and adapter details. No physical GPU, driver RSS/VRAM or physical reclamation claim follows from logical Buffer.size(); no browser/WASM run, broad performance/parity claim or KHR Gaussian glTF conformance is implied.
