# R29 co-retired model resource ownership: hosted differential

Two imported Gallery models own distinct textures. Their materials are edited to reference each other's texture. Removing both roots through one subtree must retire both model-owned resources; an unrelated surviving material must still protect its texture, and separate removals retain the documented explicit shared-resource cleanup.

## Exact tested source

* R28 candidate `5e01be96b5c7a49c05aea1c602e875cd2b170c17`, tree `5becf834d0d3841ab23ffa601f90c1a549d47108`.
* Test-only expected-red `504d28c01c1d0427b6c14fb58d38708de515f8bf`, tree `53d24b712b58f3deb43aec51582a59c319194526`.
* Corrected source `81634ddcc693f4c3f550902b75228fddd6b01243`, tree `503e165001c3dcffd03cf6f0ccd52836d0baf083`.
* The observed rustfmt-only test closure correction is `0200b31d45f98c12c632248ac6251eb7bef5d16e`, tree `bc5924bea8840e05f9475862f14324a14aea4639`. It changes the test's formatting only. The built module binding applies to the unformatted corrected test-source commit, not this later source inventory.

[Hosted run](https://github.com/OnourImpram/tria-rs/actions/runs/51595431711), job 159470848014; Ubuntu 24.04, rustc/cargo 1.100.1, Node 24.22.3, wasm-bindgen 0.2.105. A temporary single-job helper checks out the exact test-only and corrected commits sequentially, avoiding duplicate broad builds. The run **failed only the deferred rustfmt gate**. Its expected-red and corrected behavioral gates succeeded. The precise format diff is retained in `fmt.log`; no claim of a successful overall workflow is made.

## Real outcomes

* Baseline native: 0/1, exit 101, exact assertion `e.texture_size(at).is_err()` failed. JS on the actual tracked R28 asset-enabled module: 3/5. Sibling and nested subtree cases both failed with "co-retired texture 0 stayed live"; three unshared/external/separate-removal controls passed.
* Corrected native focused 1/1; all asset-enabled native tests 65/65; strict Clippy succeeded. Standard `scripts/web_sources.py --build` freshly rebuilt both modules, strict binding verification succeeded, TypeScript build succeeded. Actual corrected JS 5/5 targeted, 247/247 complete SDK and diagnostic suite, no skips. The CPU-only module remained byte-identical; the corrected asset-enabled module was 4,691,340 bytes, SHA256 `b77650eca47c4773719e1791e10db60d344061d0fe4a4cc5a7fe3d62be49b6b8`.
* The actual [artifact](https://github.com/OnourImpram/tria-rs/actions/runs/51595431711/artifacts/17772572727) was downloaded and independently verified: 2,243,263 bytes, SHA256 `4d1ee251a8d422add6a6ac2ef342644d54c4b9a6c6ed14086e25cf81bbda4152`, 28 unique CRC-valid regular entries. All 207 bound input hashes equal the exact corrected source tree; all 11 output hashes verified against the artifact bytes and the three unchanged tracked legal files. The source stamp is the exact union of those hashes; all 10 WASM directory manifest members reverified.
* Independently replayed the five public SDK tests using exact R28 archived sources and first its actual R28 module, then the downloaded fresh corrected module, with local Node 24.24.0: 3 pass/2 fail → 5/5, the same two assertions and three preserved controls. The full 247-case hosted log was independently inspected, not separately rerun locally.

`receipt.json` includes actual raw ZIP-member hashes and the portable log hashes. The log copies replace only hosted/local workspace prefixes. The original complete ZIP retains unmodified logs, generated binding, source stamp, and modules. This is scoped resource-lifecycle evidence, not proof of browser presentation, physical GPU operation, npm publication, or final integrated release readiness.
