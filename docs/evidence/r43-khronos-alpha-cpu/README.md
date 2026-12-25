# Actual installed R43 CPU diagnostic: Khronos Alpha Blend Mode Test

**PASS, local CPU diagnostic only.** The unchanged recipe from exact PR head
01e47decb4f505a3e5c40ff84133adad204ec5b2, script
scripts/fidelity/alpha-blend-mode-cpu.mjs Git blob
8e7f4924a032397afd5b26bd6e94c7802872b378, SHA-256
ab4522dd8eac6f2a88fe5e5068d7eecbf78626ad754a5b5c012b92afaf7dcf74, was executed
once with the immutable installed fresh R43 package in a new offline consumer.
This is the actual runtime follow-up to the earlier source-only
docs/FIDELITY_ALPHA_DIAGNOSTIC.md recipe; it does not retroactively alter
the earlier test-only proof.

## Asset credit and permitted changes

[Alpha Blend Mode Test](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/e124e8d8d7330a5372bc2b4d00d39a4a9d7997ea/Models/AlphaBlendModeTest/README.md),
Ed Mackey, © 2018 Analytical Graphics, Inc.,
[Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/legalcode).
Exact [original GLB](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/e124e8d8d7330a5372bc2b4d00d39a4a9d7997ea/Models/AlphaBlendModeTest/glTF-Binary/AlphaBlendModeTest.glb),
2,978,812 bytes, SHA-256 37c3577d143071b42dd46e9d942b157837eb25c6340112171d7faecaa987b14e,
Git blob f2483d76fa9c97af61a1c2c5b4f7ce548afcf60b. The corresponding exact
license/attribution README Git blob dc60b0177c34f427b6aca27e99c0e45120611755
was read through the official source. No asset or texture binary is
redistributed in this evidence proposal. The full rendered image uses the
unmodified geometry under Tria procedural studio IBL and ACES/exposure 1
with transparent clear, not the upstream HDR. The auxiliary image hides
other objects and changes the isolated OPAQUE card to unlit/linear tone
mapping; these are deliberate diagnostic modifications. Both derivative
screenshots include this attribution/license record. No official reference
image or environment is copied.

## Immutable package and source

Exact successful [fresh Web workflow](https://github.com/OnourImpram/tria-rs/actions/runs/51754729057/job/159995603257),
helper head c4ebebed0e3bc7630bcf44eb72c6e53a69d2954e. Artifact
[r43-fresh-web 17835914286](https://github.com/OnourImpram/tria-rs/actions/runs/51754729057/artifacts/17835914286),
4,782,365 bytes SHA-256
0e8d314bc40fa1f20ef161a248418ae37b2449afd8582cbdc9678b8d0864f513.
Actual nested npm tar 2,449,685 bytes SHA-256
aac5ba24ad32fdd01096f6f0a9f869f0d2d37dc86e37e8c4a92d4c03a9e11eb6.
The archive's 18 CRC-checked members and provider receipt checked.
All 65 tar and installed member bytes matched the fresh package report
before and after render. Exact 209/11 binding closure and stamp bytes
match the PR head's Git blobs ff677cfbc4a617eaf1cc9294420cb27b6321838d and
428e2ed203f4595c4cc99e75b13ca9f6160f6ce7. GPU-capable module WASM SHA-256
bd82a18ca4cbc6a26c75b119b622b4fd117426fb8207cab2cdc6d6af9d66d13a,
used only for CPU via renderCpu and exportPng. No GPU renderer created.
Node 24.24.0, npm 11.21.3; package installation used offline --ignore-scripts,
no registry lookups or dependency/lifecycle execution. The exact source
and official model hashes were verified before execution.

## Actual measurements

Actual full CPU image 2048×1024, 9 draws / 61 triangles, 821,680 of
2,097,152 pixels with positive alpha, transparent corner [0,0,0,0].
The visible OPAQUE and BLEND green checks, distinct blend ramp and distinct
MASK cutoff edges at .25/.5/.75 can be seen in the full Tria output (visual
observation, not an independently predeclared golden-image score).

| Isolated card | Actual RGBA alpha at v=.2/.4/.6/.8 | Expected |
|---|---|---|
| OPAQUE | 255,255,255,255 | exact |
| BLEND | 29,94,161,226 | 29,95,161,227, tolerance ±4; maximum deviation 1 |
| MASK .25 | 0,255,255,255 | exact |
| MASK implicit .5 | 0,0,255,255 | exact |
| MASK .75 | 0,0,0,255 | exact |

All 20 isolated alpha probes passed. Both OPAQUE unlit RGB checks were exactly
[223,229,71,255] at two source alpha levels. Both original PNGs independently
decoded to the exact raw RGBA SHA-256 recorded by the diagnostic; the entire
opaque image was independently sampled at both RGB probe coordinates.
The isolated five card raw buffers are not archived; their exact hashes and
sample values are retained in the actual receipt, and the replay audit
compares the 20 values to the independently derived source expectations.

Full PNG SHA-256 87aae28d7124b514b720feb12bbb6aa138ebfe5b9e87f44c6ab3919db2f28316
(1,468,308 bytes). Unlit control PNG SHA-256
9a7406ad09d14b0509617dd00eb6a5f7ceb2cc3b5b6aaf0525011be1e94c08cb
(121,842 bytes). Original receipt SHA-256
5179ba2de7a5e7b475f99fe1cb84f10d5d9e45211b4a3cc5d988d1f411466b45;
independent-audit.json SHA-256
48585f05d5a25bea7b8364dd44fbe2537aa3b97791546677c7cfc173a638b464.
All paths are actual observed outputs, not generated illustrations.

## Replay and boundaries

Use the exact locally obtained pinned CC BY model and original fresh tar in a
new consumer. The diagnostic performs its own bounded source structural/oracle
checks and creates a new output directory only after successful rendering.

    npm install --offline --ignore-scripts --no-audit --no-fund /absolute/path/to/tria-rs-web-1.0.0.tgz
    node alpha-blend-mode-cpu.mjs --inspect-only /absolute/path/to/AlphaBlendModeTest.glb
    node alpha-blend-mode-cpu.mjs /absolute/path/to/AlphaBlendModeTest.glb new-diagnostic-output

The independent audit requires the exact obtained artifact ZIP, local model,
tar, installed consumer/script and receipt/log/preflight, in the documented
directory structure; it does not rerun rendering. The original script wrote
its receipt and stdout byte-equivalent JSON. No model or package bytes need
be copied into the repository to publish these results.

This is a **CPU diagnostic, not Khronos render-fidelity, certification,
reference-renderer parity, browser/WebGPU, physical GPU, photometric or
performance evidence**. The actual lighting, tone map and background differ
from the official generator; no comparison to its golden image, submission,
external contact, CLA, publication or source mutation has occurred.
