# R43 official r188 local comparator diagnostic

Actual baseline checkout `3793ab7149d50dbcf3ca07986e700577ff80d0aa`, with the
R43 benchmark source hashes recorded in the path-redacted `same-scene.json`. Node
24.24.0, Playwright 1.62.1, Chromium 158.0.8127.0 from the isolated
`@sparticuz/chromium@158.0.1` headless software test binary, Linux x64. This
is not a physical GPU benchmark. Shared host load/frequency were uncontrolled.
No Tria native or WASM code was changed or rebuilt; the exact committed WASM
was used with its TypeScript 6.0.2 SDK build. The official reference was the
actual 4,490,394-byte npm `three@0.188.0` release archive, SHA-256
`6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9`,
matching the prior independently pinned R31 SRI and SHA-1. No competitor code
or archive is copied into this evidence.

The official WebGPU bundle was genuinely imported: runtime revision `188`,
three actual loopback served and browser-received concordant module digests
(`three.webgpu.js`, `three.core.js`, `three.nodes.js`), no external requests.
The two deterministic CPU workloads independently passed their retained
image/telemetry checks and emitted exact 800×600 RGBA and matching PNG:
256 cubes/3,072 triangles (17.30% coverage) and 1,024 cubes/12,288 triangles
(17.15% coverage); six CPU render-call samples each. See the path-redacted receipt
for the exact CPU timings, which are **not** a CPU-vs-GPU speedup.

The first browser cold sample failed before visual preflight or steady-trial
measurement with the actual native error `OperationError: A valid external
Instance reference no longer exists.` The comparison was explicitly **NOT
RUN** (the requested browser paths failed); no WebGPU/Three.js steady timings
were published and no comparative performance result is claimed.

A separate genuine, renderer-independent native WebGPU control in the same
browser/profile obtained two independent adapters/devices and configured two
native canvases directly. Both exposed vendor `google`, architecture
`swiftshader`, `isFallbackAdapter=true`. After submitting the first real
clear, both devices reported `destroyed`, and the native completion fence
rejected with the exact same `OperationError`. This establishes the local
headless environment can reproduce the error without either engine; it does
not establish a universal browser defect, nor an engine-specific failure.
The existing headed Xvfb software-Vulkan profile is the separate reproducible
hosted comparator path, still subject to the same strict controls.

Public-safe evidence archive [`actual.zip`](actual.zip): 50,446 bytes,
SHA-256 `bf50589ed41995c254fa33a35bc9a36dea78f235d744edb36d0939a0120b495f`, 10 files. The privately retained original
archive was 50,509 bytes, SHA-256
`5c618bc6036ed3a661663bf4f8dddd6f86d55b22880ecbc8d28cfc54328cf1be`. Only the absolute
checkout/output path strings in `actual-software-webgpu.log` (five) and
`same-scene.json` (four) were replaced with neutral `/tria-checkout` and
`/benchmark-evidence` prefixes; the internal per-file SHA-256 manifest was
regenerated. The inverse replacements were verified byte-for-byte against the
original two text members, and every other member is byte-identical. CPU
PNG/RGBA/scene bytes, numerical observations, exact module receipts and the
independent native control receipt are unchanged. All members were read back,
checked, and confirmed free of the private workspace path prefixes. Both CPU
PNGs were independently decoded and matched every RGBA byte.
