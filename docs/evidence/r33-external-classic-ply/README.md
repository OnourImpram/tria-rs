# Independent Classic 3DGS PLY writer → Tria CPU

**Observed scope:** Actual independent shared Classic PLY serializer backend, then actual installed R32 Tria CPU render via the asset-enabled WASM module. One deliberately authored synthetic degree-3 Gaussian at the origin, three fixed perspective cameras. This was **not** an editor UI export, PlayCanvas or Tria GPU rendering, hardware measurement, model-generated data, performance benchmark, or general rendering parity test. No Apple assets, code, weights or external sample geometry.

## Provenance and replay

- Frozen Tria R32 source [`192e8e3`](https://github.com/OnourImpram/tria-rs/commit/192e8e306df2a4d963b7bf609ad126c648b54b9c), tree `16434b943721271697573126157a31fe11f302b4`.
- Separate immutable test helper [`a3b4769`](https://github.com/OnourImpram/tria-rs/commit/a3b4769bb54010baf22de12a2c2b5639c4d6e5c8), tree `e3a6e81a0aa6959236bd9a4ef68e7df1af9a3a38`, actual [Actions run 51644553178](https://github.com/OnourImpram/tria-rs/actions/runs/51644553178), job 159635177461, artifact 17790614146. The workflow and its two scripts are at that helper commit, not added to release CI.
- [SuperSplat v3.10.2](https://github.com/playcanvas/supersplat/tree/ad944eb8aca6eb0eff8c8e9f0e1848b269761b13) (MIT) pins [`@playcanvas/splat-transform` v3.13.1](https://github.com/playcanvas/splat-transform/tree/6a750f9a468ec3560a86a37d137d4132f6167938) (MIT). The editor's Classic export option sets `plyInriaLayout` and dispatches through its serialization wrapper to the shared `writeSource` backend. This test invoked that official backend directly with independently authored `DataTable(Transform.PLY)` / `ChunkSource` input and `writeSource({ outputFormat: "ply", options: { plyInriaLayout: true } })`; no Tria writer participated. Eight locked dependency archives were SHA-512 integrity checked, npm installation was offline after those explicit downloads (`--ignore-scripts`), Node native addons disabled and runtime Fetch blocked. Official lock blob `a5afe4de9290355e9d89655ecd74d10908bcd6bd`; total external archive downloads were 76,310,475 bytes, not a minimal-dependency-size claim. See original dependency and serializer receipts.
- The actual preverified R32 npm tarball was taken from original artifact 17789087431 (not repacked), 65 exact members, 2,405,144 bytes, SHA-256 `263a7b9fa7c055e5d81afb852fb499c2eb1d15d4bdd9f4f9e08e5e63fd196759`. Installed asset-enabled module SHA-256 `7a371e7c370357aa0b42b904812e70d86c232e68f04c288f098636283966dcaa`; source binding SHA-256 `676dace3db593929f51a324fe3cdf7e5b735f0f6e311f279670624cb3dbf0355`.
- `original-run.zip` is the exact 21,374-byte Actions artifact, SHA-256 `6a6713a8d09bf1fe9f459a5457c57089115967591c1da787ede5de34b1718424`. It contains the actual output PLY, 3 PNGs and exact RGBA buffers, both package and source receipts, unfiltered logs and internal SHA256SUMS. Independent verification checked ZIP CRC, 22 unique file entries, all 21 listed member hashes, exact PNG-decoded RGBA and recomputed moments. `receipt.json` captures these observations, package receipts and hashes; the binary archive is retained once.

## Observations

The actual emitted file is 1,774 bytes, SHA-256 `4b09c439070339a711329d307ec15d2130389ad576e0121def67b1962de35972`: binary little-endian, 62 ordered scalar properties, one 248-byte vertex body. It retains DC plus all 45 channel-major higher-order SH fields. Nonzero coefficients are red `f_rest_1 = 0.3`, `f_rest_11 = 0.1` and green `f_rest_17 = 0.12`; activated opacity ≈0.9, scales ≈(0.45, 0.055, 0.08), normalized WXYZ orientation ≈(0.9238795, 0, 0, 0.3826834), covariance xy ≈+0.0997375.

Each actual installed CPU render explicitly projected the loaded cloud with the same 65×65 viewport and fixed perspective camera targeting the origin, linear tone mapping over black. Degree 3 and one projected splat were observed each time.

| Eye | Center RGBA | Changed pixels | Blue-weighted xy correlation | Vertical variance ratio |
| --- | --- | ---: | ---: | ---: |
| (0, 0, +3) | 137,179,179,255 | 369 | -0.963171 | 1.000 |
| (0, 0, -3) | 211,179,179,255 | 369 | +0.963171 | 1.000 |
| (+3, 0, 0) | 179,188,179,255 | 363 | 0.000000 | 14.320786 |

This establishes directional red and green SH witnesses and the expected reflected rotated ellipse axes for the identical external file in this scoped Tria CPU test. RGBA alpha 255 is the composited opaque-black frame alpha, not the source splat opacity. It does not establish a comparison with another actual renderer, KHR_gaussian_splatting, SPZ, complex/multisplat scenes or arbitrary producer conventions. PLY does not carry standardized scene color metadata; the fixture's author selected the numeric convention.

The original archive is intentionally the only binary evidence copy. To inspect it locally: `unzip -l original-run.zip`; verify outer SHA-256 before extraction, then `sha256sum -c SHA256SUMS` in the extracted directory. Replay should use the pinned input and scripts above, not a floating dependency or regenerated package.
