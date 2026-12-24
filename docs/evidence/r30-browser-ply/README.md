# R30: actual browser PLY witness

**Passed:** exact bound candidate `8a15dc8e8f639b41ebd7b7a6259104af2d0b24c9` (tree `c7677939335651373fbabb54dfa66cfa505ea697`). Workflow-only helper `bc7f4dac50be1822866c52ffe20552fc988d0b81`, [actual hosted job](https://github.com/OnourImpram/tria-rs/actions/runs/51613935902/job/159532822038), artifact 17779811031. Both forced Chromium 151.0.7922.34 software paths passed 22 stages with native queue/GL completion, real composited screenshots and no backend fallback: headed X11/Xvfb WebGPU (explicit software Vulkan) and independent headless WebGL2 (default ANGLE SwiftShader). Actual frame counters advanced 0→44 per lane; no first GPU error or device loss. The helper used the independently checked final fresh npm package without a rebuild.

The self-authored 65×65 strict binary PLY fixture verifies SH degrees 0–3, explicit projection/no implicit camera reproject, malformed load atomicity, blank/empty/low-opacity, opaque geometry depth and rotated anisotropic Gaussian orientation. Actual CPU/WebGPU/WebGL2 center red values agree exactly: degree 0 179, degree 1 153/201, degree 2 195/160/195, degree 3 137/211. Behind-geometry green lift 17; ±45° projected splat selected red samples respectively [243,212,0] and [243,0,212] on all three paths. Twelve distinct visual classes per path and intentional repeats match the strict oracle.

Independent Python/Pillow 13.0.0 audit verified original ZIP CRC, all 159 manifest SHA-256 rows, all 88 raw CPU/GPU RGBA frames, and independently decoded all 44 actual PNGs byte-for-byte equal to archived GPU RGBA. CPU repeated all 22 full hashes across both lanes; WebGPU and WebGL2 all 22 full RGBA **and PNG** hashes match. CPU versus GPU full RGBA matches only 7/22 (four blank stages, front occluder and both anisotropic stages); the other 15 stages passed the analytic/semantic checks, not exact cross-CPU/GPU byte parity. No physical GPU or FPS claim, external model/producer compatibility claim, or KHR_gaussian_splatting conformance claim.

## Evidence files

- `hosted-artifact.zip` is the original immutable 201,208-byte Actions artifact, SHA-256 `164ac9db744c1e161e2bdf256b78b5d7736fdc91e6315bdffebfb2b042b57fdf`. Contains actual screenshots, RGBA arrays, reports, logs and source/artifact receipt. No unpacked image duplication.
- `hosted-receipt.json` and `hosted-SHA256SUMS` are byte-exact copies of the original receipt and manifest inside the ZIP.
- `independent-audit.json` records all 22 per-stage image digests, counters, center samples, independent verification and scope. `independent-audit.py` is the read-only offline verifier.

To reproduce the independent audit (Python with Pillow; no renderer, browser or compiler required):

```sh
python3 docs/evidence/r30-browser-ply/independent-audit.py docs/evidence/r30-browser-ply/hosted-artifact.zip 164ac9db744c1e161e2bdf256b78b5d7736fdc91e6315bdffebfb2b042b57fdf success
```

`FILES.sha256` records each evidence member outside the original ZIP. This is evidence tied to the exact candidate, not a replacement for the full native/platform/release gates.
