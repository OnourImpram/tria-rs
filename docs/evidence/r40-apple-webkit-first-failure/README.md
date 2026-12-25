# R40 original Apple WebKit mandatory smoke failure

This preserves the first failed attempt on the exact final R40 candidate
`f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9`, tree
`aebc9276aad0ab4cf0e75bda904a1238936015f0`. It is evidence of an actual
failed mandatory gate, not evidence of a deterministic R40 regression or
a diagnosed browser/driver fault. The original runner artifact is
[17822851984](https://github.com/OnourImpram/tria-rs/actions/runs/51718368212/artifacts/17822851984)
(8,434,149 bytes, SHA-256
`2f9f775f44cd08b5f90ab9d49a76beafbc31d8ad4f8ff6c5288234c160c42f7e`).
The full original ZIP was retrieved once, independently checked against
the provider length/digest, all 22 member CRCs and actual member hashes.
It is not duplicated in this small text evidence set. The copied
diagnostic is the exact archived member; the log excerpt preserves
19 selected original decoded provider lines without editing individual
lines. The full manifest and audit results are in the receipt.

The Studio fresh-build binding (188 exact inputs) independently matches
the final candidate. The archived HTML, binding and diagnostic agree.
Native Apple Paravirtual Metal readback was PASS (12/12). Desktop
WebKit 26.5/revision2336 on macos-26-arm64 image20261215.0569.1
then failed the strict backend assertion during zero-based scene7
(Live Shader Graph). Seven distinct canonical canvas PNGs, six rejected
attempt PNGs, and the exact failure diagnostic were archived; the smoke
did not complete all ten scenes and the subsequent desktop WebGL2/iOS
smokes were not reached in this failed attempt.

The passive diagnostic was captured before intentional browser cleanup,
with five hooks installed, no dropped diagnostics, one native device and
one context. First native loss index20/ms18504 reported reason
`destroyed`, empty message, scene7/serial23, preset0/FRAG and no first
uncaptured error. No intercepted device destroy or canvas unconfigure
preceded the loss. Seven ordinary Studio frees returned. The first
GpuCanvas free occurs only afterward (index21/ms18585) at preset6,
VERT+FRAG, followed by CPU fallback and exact assertion failure:
`Backend changed while capturing scene 7: CPU · Rust/WASM`.
The original saved splat PNG was valid against its earlier rejected
stale-physics witness; this is not a splat or dual-UV rendering test.

The same source-level Studio/smoke workflow files were unchanged from
R39. Both R39 equivalent Apple mandatory jobs 159839182103 and
159850410806 completed all three browser profiles on the same runner
image/WebKit revision. Historical R27 job159445880884 observed the same
native reason/message, scene, serial and preset ordering; the existing
`docs/STUDIO_GPU_LIFECYCLE_TRACE.md` explains why a destroyed reason
does not identify the underlying cause or prove an explicit app destroy.
R40 changed renderer internals, so an interaction is not ruled out by
the absence of an observed validation error. No causal or hardware-wide
claim is justified. Keep the strict gate, retain this failure separately
from any later exact-source retry, and do not accept CPU fallback in
place of the intended WebGPU result.
