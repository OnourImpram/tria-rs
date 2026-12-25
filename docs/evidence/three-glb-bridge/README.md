# Actual Three.js r188 → Tria CPU GLB bridge witness

**PASS**: [hosted run 51595287225](https://github.com/OnourImpram/tria-rs/actions/runs/51595287225),
job 159470359270. Actual official Three.js r188 binary export in desktop
Chromium 158.0.8127.88, then actual installed fresh R28 Tria npm tarball
CPU import, render and geometric picking. No Three.js or Tria GPU renderer
was created. No renderer/API parity or performance claim follows.

![Actually rendered imported blue triangle](bridge.png)

The [original exported GLB](bridge.glb) is the exact 1,228-byte output of
the official Three.js exporter, not synthesized by Tria or reconstructed.
The [report](report.json), [source export receipt](three-export-receipt.json)
and [CPU witness](witness.json) are the actual machine-readable results.

## Exact package and source provenance

- Temporary helper branch `hezarfen/r28-three-glb-bridge-validation`, commit
  `cac299bca3ba654a9426f3fa3a2352431bf43693`, tree
  `f7c10559b6614e2da966df2a16c74024b94970d0`, parent exact integrated R28
  candidate `5e01be96b5c7a49c05aea1c602e875cd2b170c17`. Temporary hosted
  workflow is not part of the release. The original harness source and
  every script hash in the report were independently checked.
- Original R28 fresh artifact [run 51592941171](https://github.com/OnourImpram/tria-rs/actions/runs/51592941171),
  artifact 17771795520, source `8ff5410584bee5e3744b3e92cc50237eb04b5ab3`.
  All original artifact SHA256SUMS and actual fresh Web binding 207 source
  files / 11 outputs were verified. Original locally installed Tria
  `@tria-rs/web@1.0.0` tarball SHA-256
  `2950555ef6682a9ebadad66a989d1bdef9b51ff7d2ddb7ab242161c1bc444e26`,
  2,372,692 bytes. GPU-capable WASM SHA-256
  `5fcb16ba858aee53a4573e3060cd2b128e18fd086e20ab0862e85fd1ee66c253`,
  used only for CPU rendering and model import.
- Actual official npm Three.js 0.188.0 tarball 4,490,394 bytes, SHA-256
  `6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9`.
  Its official npm SRI and SHA-1 matched the exact pin; installed Three.js
  revision 188, exporter Git blob `0e39f51964593a4cc9e7a708b52c4a44cc02fc54`
  (93,934 bytes) matched the pinned official source. Temporary consumer
  package installation was offline and ignored lifecycle scripts.
- Node source-only negative pin controls passed 2/2. Host actual bridge
  command ran inside a new OS network namespace with only the loopback
  interface and no routes; browser made five local requests, zero
  external attempts, and no renderer. The browser reported Chrome
  158.0.8127.88. No public npm availability or publication claim.

## Actual measured acceptance

| Observable | Actual measured result |
|---|---|
| GLB format/generator | glTF 2.0 / THREE.GLTFExporter r188 |
| GLB byte count | 1,228 |
| GLB SHA-256 | `61fe03bc0e2e1c2eb8ffba19ca88da71079175c234980015c7c779d80c0f1579` |
| POSITION | (-1,-.75,0), (1,-.75,0), (0,.75,0) |
| NORMAL | Three (0,0,1) |
| Indices | 0,1,2 |
| Named parent/child | BridgeGroup → BridgeTriangle |
| Parent/local child translation | [.25,.25,0] / [.25,-.25,0] |
| Tria child world position | [.5,0,0] |
| Tria world bounds min/max | [-.5,-.75,0] / [1.5,.75,0], size [2,1.5,0] |
| Material | BridgeBlue, KHR_materials_unlit, baseColor [0,0,1,1] |
| Import warnings / clips | none / none |
| CPU image size | 192×144 |
| Changed pixels versus black | 2,090 |
| Geometric hit at (96,72) | BridgeTriangle, triangle 0 |
| Picked framebuffer RGBA | [0,0,255,255] |
| Raw RGBA SHA-256 | `90807d7963f52a85abf010353ce287fefafce721da851f965789f63b8c50e635` |
| PNG byte count / SHA-256 | 1,805 / `c9604144b79816ef2bdf77730d5807778955325689254c7d8f6137426514d913` |

The downloaded hosted artifact [17772366552](https://github.com/OnourImpram/tria-rs/actions/runs/51595287225/artifacts/17772366552)
was 9,480 bytes, 15 unique files and SHA-256
`dd12f3ceac69b63e3b6f1135fed6e77806da510cadd300202f19b4ff030a2a16`.
Independent verification checked its CRC, exact source commit/tree/parent,
actual runner source hashes, official package identity, original Tria tarball
identity, parsed GLB JSON/BIN including actual raw geometry arrays and
named transforms, decoded PNG raw RGBA bytes, changed-pixel count and actual
picked framebuffer color. All agree exactly with report and actual hosted log.
The local files here are the exact captured procedural outputs and receipts
from that verified artifact, not local reconstructions. This demonstrates a
small reproducible interchange path through ordinary glTF 2.0, not live
Three.js scene API compatibility, arbitrary shaders, general feature coverage
or any performance comparison.
