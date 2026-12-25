# R40 corrected-v2 native transparency and dual-UV evidence

All three actual strict hosted wrappers passed on formatting-normalized source `42b72ee86f9f196d18907980d4de66056026e03c`, tree `f959b0595333e811af9968dfc07052afda35e2da`, direct parent `a9084e2a67371c96db82b94ed9f1f677ff85f446`. The exact temporary helper was `b99a58a61ed480d16ed3ede34c529710cc3cd140`, tree `2a55a2c6b9821088d92bd0ca94ae822322b9b186`, workflow `.github/workflows/r40-corrected-native-v2.yml`, blob `7801c78b7796dcca1ff1e9fefdfed906ef267318`, SHA-256 `8cf30aae6ea7b60aa73b63a04bc0b8dd5a64ea0c280e98c614d86c3ad6f91766`, Actions run `51714472164`.

| Scope | Actual job | Artifact | Bytes | SHA-256 |
| --- | --- | --- | --- | --- |
| CPU renderer | 159866082057 | 17820402182 | 25,306 | `f192f0ab8882617c5925fd03e7dc0467e22b8ec6ab3655c8aef71c1df039e52d` |
| Software Vulkan GPU | 159866082046 | 17820677845 | 31,927 | `932b2c930397eb8b24ada64866a212f0ef7cba04de48e0a5826fc174c9906cca` |
| Native assets | 159866082051 | 17819434890 | 27,919 | `4684958e50e69fa365e28ffa90d1dcf308a7283bc08baf5ab237328af2e1db3a` |

CPU: six exact desired transparency witnesses, 16 retained controls, zero differing, native library 99/99 and retained R32 test; GPU: twelve exact desired witnesses, 42 retained controls, three adapters, zero differing, native library 46 passed/16 ignored, actual temporal-owner rejection/retry, dual-UV 18 constant + six clipped comparisons across three software Vulkan modes, retained R32 and shader tests (seven tests, six WGSL, 19 ES300 entries, nine private locations/25 components). Strict Clippy and fmt both exited 0 in each renderer lane, formatter logs empty. The exact original strict primary and full renderer regression classifier receipts replay byte-identically. Independent cross-version replay also matched all 201 R40/R32/shader/temporal runtime markers and all 175 named test rows from corrected V1; all 58 original baseline controls and three adapter records remained exact. This is actual software Vulkan, not physical-device or universal parity evidence.

Native assets: 14/14 exact unchanged semantic fixture, six retained glTF tests, zero no-assets tests, 70/70 full native WASM host (three new exact names). Independent asset guard reported `observed_no_gap` and reproduced the original receipt and named rows exactly, matching V1 semantics; four raw logs have run/timing differences. No new Web ABI or actual browser claim. V1 renderer formatter failures are retained separately, not silently relabeled.

All three ZIPs were independently checked for exact provider outer SHA/bytes, 20/19, 31/30, and 19/18 entries/manifest hashes, CRCs and all 167 immutable source path/mode/blob/length/SHA pins. No binary archive duplicate is stored. `member-storage.json` identifies every exact original member; six shared metadata files are stored once, and byte-identical original asset guard/self-test are referenced at the existing baseline path rather than copied. Logs with trailing whitespace or blank lines are reversibly encoded as JSON text, not normalized. The two independent owner source/result pairs and the exact combined original and split diagnostics are retained. Lossless split replay matches the original semantic audit; only its intentionally false outer-container/CRC flag differs. No Cargo, compiler, formatter, renderer or browser is rerun by these audits.

To reproduce the pure original or lossless split verification:

```sh
git show b99a58a61ed480d16ed3ede34c529710cc3cd140:.github/workflows/r40-corrected-native-v2.yml > /tmp/r40-v2.yml
python3 -B audit.py REPO /tmp/r40-v2.yml original CPU.zip GPU.zip ASSETS.zip
python3 -B audit.py REPO /tmp/r40-v2.yml split THIS_EVIDENCE_DIRECTORY
```

The exact owner scripts with trailing blank lines are kept as lossless JSON text; decode their `text` value if the file has the `.raw.json` suffix. No physics or browser/SDK raw archives, source corrections, workflow or ref changes are included here.
