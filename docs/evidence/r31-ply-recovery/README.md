# R31: real software-browser PLY loss/resize/transport witness

**Both forced backends passed.** The exact R31 test-only source `c8966f22a294a7d765c00b18971dfbee6ca65938` (tree `ce62d788022023daa49bf75feb0e3b570a6bd4e2`) uses final bound R30 product `8a15dc8e8f639b41ebd7b7a6259104af2d0b24c9` and exact successful fresh installed SDK artifact 17777869713. Workflow-only helper `34803d9e81bc0d1e85b9822925399f9b1f1ea44a`; [actual run/job](https://github.com/OnourImpram/tria-rs/actions/runs/51618612137/job/159548533325), artifact 17782031423. Chromium 151.0.7922.34: forced headed X11/Xvfb software WebGPU and independent default headless software WebGL2. No fallback, no rebuild, no expected-red relabeling.

WebGPU actual native device 1 destroyed; first resize after native loss did make one additional configure call on the old device (trace count **1→2**), but returned normally with SDK state lost, typed `device_lost` and the latest requested 97×65 extent. Lost render rejected with that code. One acknowledged native loss, new configured device 2, callback order lost/restored exactly once, no uncaptured error or additional loss. The suspected user-facing loss/resize failure **was not reproduced** on this exact host; one extra configure on the lost device is observed, not grounds for an unverified production change.

Actual browser MessageChannel transferred the 1,774-byte degree-3 PLY view at offset 5 in a 1,786-byte buffer; sender and parsed receiver detached, returned storage cleared. Native cloud remained resident, detached/malformed reloads rejected, and CPU retained initial full projection while lost and camera moved. Manual restore while zero-sized produced no frame/engine extent change. Same-size restored image retained old explicit projection (red 137) exactly; resize to 97×65 re-evaluated the latest camera (red 211) and full CPU/GPU hashes each matched an independently projected fresh reference; return to initial 65×65 red 137 matched both initial images exactly.

WebGL2 real `WEBGL_lose_context`, native lost/restored events and callbacks exactly once. The intentionally lost error was 37442 (`CONTEXT_LOST_WEBGL`); premature manual restore returned typed device_lost. Successful degree-1 replacement while lost clears the old projected batch. Restored 97×65 screenshot and CPU frame were fully opaque black with resident 1/degree 1; explicit project produced red 153; successful scene import retired cloud (resident0/degree0), exact blank. No unexpected native error.

Independent offline Pillow 13.0.0 audit of the actual original archive verified CRC, all 56 manifest hashes (57 files), all 9 actual composited PNGs decoded byte-for-byte to archived GPU RGBA, all 18 visible CPU/GPU raw arrays and 2 lost-state CPU arrays, bounds, center pixels, frame counters, residency, input/SDK pins and native loss/transport traces. There were no stage errors; initial WebGPU and GL2 CPU/GPU images also independently match the respective earlier R30 degree-3 witness hashes. See the JSON audit for exact per-stage digests and native operation details.

## Evidence

- `hosted-artifact.zip`: exact original 104,985-byte artifact, SHA-256 `7da54b9cf828721a5c9f4ed655fb19493b80e43eec1bb727b24d3aba0b0ad7b3`. Contains all raw images, telemetry, console logs, device/context diagnostic traces and input/receipt manifest.
- `hosted-receipt.json` and `hosted-SHA256SUMS`: exact copies of original receipt and manifest from the ZIP. No unpacked raw image duplication.
- `independent-audit.json` and `independent-audit.py`: independent decoded-image, native trace and source-boundary validation. Re-run with Python/Pillow:
  ```sh
  python3 docs/evidence/r31-ply-recovery/independent-audit.py docs/evidence/r31-ply-recovery/hosted-artifact.zip 7da54b9cf828721a5c9f4ed655fb19493b80e43eec1bb727b24d3aba0b0ad7b3 success
  ```
- `FILES.sha256` hashes the evidence members outside the raw ZIP.

**Scope:** manual recovery, a tiny self-authored single-splat PLY and one deliberate actual loss each, software Chromium only. No hardware or FPS claim, no dedicated worker/OffscreenCanvas transfer or automatic PLY restoration proof, no large-cloud or repeated-loss stress qualification. Legacy packed-load compatibility and Gaussian glTF support were not changed or evaluated here. Full platform CI remains separate.
