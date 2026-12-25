# R30 final-bound named native evidence

The general mandatory R30 graphics run captures successful native stdout internally. A separate, narrowly scoped named-evidence helper was executed once and detaches to the **exact final candidate**, rather than testing its own workflow-only HEAD. This archive preserves its actual named receipts and independently checked raw bytes. It is evidence only; it changes no renderer source, tests, gates, or release candidate.

- Final candidate: `8a15dc8e8f639b41ebd7b7a6259104af2d0b24c9`, tree `c7677939335651373fbabb54dfa66cfa505ea697`, tracked clean.
- Helper: `88f56210ebe569b7b5f41ca1f2eb4b86fb48653a`, [GitHub run 51616010310](https://github.com/OnourImpram/tria-rs/actions/runs/51616010310), [job 159539771741](https://github.com/OnourImpram/tria-rs/actions/runs/51616010310/job/159539771741), success.
- Original artifact 17781215208, `17781215208.zip`, 18,306 bytes, 19 members, SHA-256 `9f41e28116c3e0aa0858d6b6c418672f04bb44b8ca18ea567f6e90a3a4499c7e`. The ZIP is preserved unchanged and only once.
- Rust/Cargo 1.101.0, native software CPU Vulkan, llvmpipe (LLVM 20.1.2), Mesa 25.2.8-0ubuntu0.24.04.5. Raw-mask Full1x/Full4x/Tier1-1x; EWA Full/Tier1. Tier1 is a Vulkan capability profile, not browser execution.

All five named test commands exited zero: raw-cpu (2 Rust tests), raw-gpu (1), segments-gpu (2), ewa-cpu (1), ewa-gpu (1).

```text
R30_NAMED_RAW_EXACT cpu=28 gpu=84 gradients=9 max=12 min=6 singleton=9 pose_cache_modes=3
R30_NAMED_EWA_NATIVE_ASSERTIONS_GREEN cpu=3 gpu_full=3 gpu_tier1=3
R30_NAMED_EWA_EXACT cpu=3 gpu_full=3 gpu_tier1=3 scoped_whole_image_matches=9
```

## Independent audit

The original ZIP SHA-256 matched the artifact metadata. The extracted receipt matched the detached source and exact tree, and each command exit code was zero. The final complete row arrays (28 CPU, 84 GPU, 9 gradients, 12 maxima, 6 minima, 9 point singletons, 3 pose-cache modes) matched the independently replayed actual scoped raw-mask arrays exactly, sorted by complete row; no row was dropped or rounded. Scoped raw-mask artifact 17775677174, run 51603336745/job 159497280521, SHA-256 `c77bc12a1cdf8621dbc7a75e568aab14fd71eb0fc77c648fa8df29f9bf9db4b5`.

Each of the nine extracted actual 65 × 65 RGBA EWA buffers (16,900 bytes each) was compared directly with the corresponding native buffer from corrected scoped artifact 17774873562, run 51602119019/job 159493182712, SHA-256 `ee9bc254f19a1a19d61414cfbeffbcb5810043b14c07bb3c1311f6241e5927a2`. All nine full buffers were byte-identical. Actual red-channel center/positive/negative witnesses: CPU ISO 243/150/150, GPU Full and Tier1 ISO 243/149/149; +45° 243/212/0 and −45° 243/0/212 on all three backends.

The independent manifest lists every original archive member digest, exact row-array hashes, each RGBA digest, matching scoped artifact ID, and adapter metadata. Row hashes use Python `json.dumps(sorted(rows), ensure_ascii=True, separators=(',', ':'), sort_keys=True)` encoded as UTF-8. The direct byte comparisons were performed before deriving image hashes.

To verify the preserved receipt locally without a renderer build:

```sh
sha256sum 17781215208.zip
unzip -t 17781215208.zip
unzip -p 17781215208.zip source.txt
unzip -p 17781215208.zip rc.txt
unzip -p 17781215208.zip guard.log
```

The preserved ZIP contains actual raw RGBA, not PNG. This named native receipt complements the mandatory final R30 run 51613390369; it is not its replacement. Exact observed buffer equality is for the recorded software Vulkan driver and deterministic fixtures, not a universal physical-GPU, browser/WASM, rendering-performance, Three.js parity, or KHR Gaussian glTF conformance claim. Prior scoped red tests, parser-negative tests, and this final named real execution are distinct evidence.
