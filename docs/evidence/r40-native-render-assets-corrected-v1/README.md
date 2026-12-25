# R40 corrected-v1 native transparency and dual-UV evidence

The actual hosted source was `3e4497620c6d8baa21d9a3b6942c5156c993fb45`, tree `eaac6c88f90c4159f94ac5be26b8586b26fe5dde`, direct parent `5060469085c23c2f6dc7837f748bd9cce11c2cad`. The isolated temporary workflow `.github/workflows/r40-corrected-native.yml` was run from helper `165f32de07ae485e5b6243abe89110f9707e742a`, tree `3faf51231c67e48aa1cb07dd7e3409fe89170d3e`, workflow Git blob `8a83fa98c7f1a79148f4d65a5555f66b663b4d9c`, SHA-256 `6f90bf1dfa0bd219bad4c9bf59b6a9b569e6568a4c109101f92719eaa9a1a5a6`, Actions run `51713616505`. The helper changed only two workflow paths and is not promoted.

| Lane | Hosted wrapper | Job | Provider artifact | Bytes | SHA-256 |
| --- | --- | --- | --- | --- | --- |
| CPU renderer | Failure (formatter only) | 159863334246 | 17819578622 | 24,863 | `8d24d1df0e243aee380ec0052781fd6a9026603e636593b7a259394edd28cda5` |
| Software Vulkan renderer | Failure (formatter only) | 159863334497 | 17819804661 | 40,251 | `eadc59609e7f04f0e78faa23d03400c1a8f6121c6476bb53f8358e669f3de50c` |
| Native glTF dual-UV/assets | Success | 159863334210 | 17820342779 | 26,340 | `5c1c6e9c186acdb427975c4c3a1da0157b67bcf35194716acd47607b5acfa593` |

## Actual results and limits

- CPU transparency: all six intended view-depth witnesses had exact desired image and insertion-order pair equality, all 16 original controls retained, zero differing witnesses, strict independent classifier `confirmed_no_gap`. Actual CPU library 99/99 and retained R32 CPU raw-blend test passed. Strict Clippy exited 0; rustfmt exited 1 (eight emitted hunks). The hosted wrapper therefore failed, not a full strict pass.
- Actual llvmpipe software Vulkan transparency: all twelve intended witnesses had exact desired image and insertion-order pair equality, all 42 controls and three required adapter rows retained, zero differing witnesses, strict `confirmed_no_gap`. Actual GPU library 46 passed/16 ignored; retained R32 raw blend/cache tests, native temporal rejection/retry test, dual-UV full1/full4/downlevel1 (18 constant and six clipped exact comparisons with separation), and seven shader tests (six WGSL and 19 ES300 entries, nine private locations/25 components) passed. Strict Clippy exited 0; rustfmt exited 1. This is evidence from software Vulkan, not physical GPU or universal cross-renderer parity.
- Native assets: all 14 original guarded dual-UV tests passed, classifier `observed_no_gap`; six retained glTF tests passed, no-assets fixture had zero enabled tests, complete native WASM host library passed 70/70 including the secondary-view and two temporal-owner private tests. These are actual native host results; no browser or new Web ABI claim.
- The independent renderer owner's offline replay recovered the exact full regression parser output from real test logs after the hosted strict formatter stopped that later parser. The recovered parser receipts are explicitly offline, not additional hosted step successes. All 58 baseline controls and three adapters, and all 65 retained R32 rows, were exact. The original renderer formatter failures remain preserved; final formatted source and later strict native evidence are separate.

## Lossless text-only retention and replay

The three original provider ZIPs were each read once and independently validated: 19/18, 30/29 and 19/18 ZIP entries/manifest hashes respectively, including CRCs, full SHA-256 manifests and all 147 immutable source mode/blob/byte/hash pins. No binary ZIP is duplicated here. Each original manifest is preserved. The six identical source/launch/toolchain metadata files are kept once in `shared/`. The exact already-tracked asset guard and synthetic guard receipt are referenced in `docs/evidence/r40-native-render-assets-baselines/assets/`, not copied a second time. The original renderer guard is already tracked at `scripts/verify-r40-orthographic-transparency.py`. All other original raw members are retained via `member-storage.json`; ordinary clean UTF-8 is stored verbatim, while raw logs containing trailing whitespace or terminal blank lines are losslessly stored as JSON text (not normalized). The audited original byte length, SHA-256 and Git blob for every raw member are recorded in the storage map. The original formatter hunks including whitespace can be reconstructed exactly.

The exact renderer/asset classifiers replayed all three original receipts byte for byte. `audit-actual.json` captures the original archive-only audit; `split-replay-actual.json` captures the separate lossless stored-member replay. These match semantically except the intentional archive CRC/outer-container verification flag, which is false for split replay. Neither reruns Cargo, Clippy, rustfmt or a renderer. Owner independent receipts and their exact executed audit sources are included. The renderer owner audit script is encoded as JSON text only to preserve its terminal blank line; decode its `text` value losslessly to recover the exact source (SHA-256 `beffa1fd2eb81b0deb8659b7b505fffca268b3f4b4cfe8812b262a5d42ae3500`).

Run the independent combined audit against the exact helper and original ZIPs, if available:

```sh
git show 165f32de07ae485e5b6243abe89110f9707e742a:.github/workflows/r40-corrected-native.yml > /tmp/r40-native.yml
python3 -B audit.py REPO /tmp/r40-native.yml original CPU.zip GPU.zip ASSETS.zip
python3 -B audit.py REPO /tmp/r40-native.yml split THIS_EVIDENCE_DIRECTORY
```

The exact owner-specific audit sources also use the actual corresponding original and baseline files and the immutable Git source. This directory does not include any physics or browser/SDK originals. No new source product change, workflow, ref, or runtime is contained in this evidence object.
