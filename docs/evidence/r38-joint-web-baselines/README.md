# Round 38: original joint Web diagnostics (partial overall)

This is the single canonical copy of the original hosted joint diagnostic ZIP. It is **not a passing joint job or release certificate**. The original workflow run [51689154057](https://github.com/OnourImpram/tria-rs/actions/runs/51689154057), job 159783046540, completed with a failing classification step because its independent browser lane was incomplete. Both installed Node lanes completed before that failure and were independently audited.

## Exact provenance

- Test-only source: `58eaa7fb9463174b0f5016a80c0ca83383078588`, tree `53d497e44c8118fd09dfbd5014df9d9d7f082819`, direct child of bound R37 `ad9391c249681ae1e474d73f525ccce0743fa429`, tree `4f368c6d51dc3984a185db03366bf5dfb9e7c2e6`.
- Temporary workflow head: `e5ee9e3d38a7b7359feb46d0dfe262b6eab6fefe`, tree `1a8a033f70a2bc79ac18af7a025ad04400ac7fc8`.
- Original provider artifact 17809318397: 80,841 bytes, SHA-256 `d48150c4b20994ee725b2dc4f2acd0d1769d85a5746bba637fb8cbae40e200fe`; 71 unique ZIP files, all 70 manifest rows exact. `original.zip` and the extracted `hosted-SHA256SUMS` are unchanged bytes.
- Prior actual R37 fresh Web artifact 17809170179 (run 51684138710, job 159766459222), 4,916,364 bytes, SHA-256 `61b700f92a1ae23603ed693e09e5bcc7349f36059adbf0b010e187eea5f266a5`; 178/177 archive members/manifest rows.
- Original installed npm tar SHA-256 `f9d87a9b4f9ad3603427730bc4a7f260a1a1690e01fb970a8ac0363fd67dceae`, 2,424,756 bytes; all 65 files verified before and after. Existing source binding 208 input files / 11 output files unchanged. Node v24.24.0, no Tria build or npm repack in this run.
- Browser: Chrome for Testing 151.0.7922.34, Mesa 25.2.8 software Vulkan, headed Xvfb. No physical GPU, platform-wide, performance or broad parity claim.

## Independent outcomes

| Lane | Actual outcome | Qualification |
| --- | --- | --- |
| Legacy texture owner | **Confirmed guarded red**, original exit 1, guard exit 0; 2 healthy positives and 6 intended red targets | Both actual CPU-capable WASM module entries, deterministic in-memory fetch/bitmap stand-ins. All six attempted the blocked raw upload after disposal; the spy never forwarded to native glue (nativeForwarded = 0). An independent healthy engine retained its full pixels, scene, pick and frame progression; actual healthy native upload/removal passed. This is an owner-boundary bug witness, not a stale native execution, crash, leak, real image decode or prompt cancellation measurement. |
| Implicit glTF material | **Observed no gap**, original exit 0, guard exit 0; all 4 tests pass | Installed raw CPU-capable entries; JSON and GLB omitted material match explicit empty material at metallic/roughness [1,1]. Base entry has no asset API. Geometry/pick and nondefault controls passed. No browser GPU claim, and no product correction inferred from this lane. |
| Reentrant WebGPU loss/resize | **Inconclusive**, original exit 2, browser guard exit 1 | Actual native device destroy/replacement and four complete headed frames were observed. The independent native reference was genuinely 81×49, but an unintended flex container cross-axis stretch produced an 81×65 screenshot; the strict extent guard stopped before complete case inventory. Partial nested inner/outer sizes are retained, but neither a complete red nor a green is claimed. A separate targeted diagnostic must establish the corrected fixture outcome. |

The joint wrapper did not classify all three lanes, and no joint success receipt exists. The post-installed-byte and source-binding checks still passed. The unmodified original raw log and all incomplete browser evidence are in `original.zip`.

## Reproducible archive-only audits

The extracted receipts are byte-identical copies of their named entries in the original ZIP. The owner audit source and JSON are independent read-only replays of original logs/guards; no new product runtime was executed. The asset owner also records its native and Web no-gap scope separately in [the material evidence](../r38-implicit-gltf-material-no-gap/).

From the repository root, supply the exact prior fresh Web ZIP as `R37_FRESH_WEB`:

```sh
E=docs/evidence/r38-joint-web-baselines
python3 -B "$E/sdk-independent-audit.py" "$E/original.zip" "$R37_FRESH_WEB" < scripts/verify-r38-legacy-texture-owner.py
python3 -B "$E/webgpu-independent-partial-audit.py" "$E/original.zip" "$R37_FRESH_WEB" scripts/verify-webgpu-reentrant-loss-resize.cjs scripts/verify-webgpu-reentrant-loss-resize-receipt.py
```

The second audit requires Pillow to decode the captured images. It deliberately preserves the inconclusive classification. The exact embedded asset classifier is `asset-material-guard.py` and its hosted result is `hosted-default-material-receipt.json`. Do not rerun a stale pointer; the original safe spy intentionally intercepts the raw method before glue.

`FILES.sha256` covers this evidence directory's original ZIP, extracted receipts, documentation and independent audit source/results, excluding itself.
