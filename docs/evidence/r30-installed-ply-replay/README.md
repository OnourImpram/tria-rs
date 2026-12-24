# Independent installed R30 PLY CPU replay

**Actual PASS: six installed-package tests, zero failures or skips.**
This is independent evidence beside final candidate
`8a15dc8e8f639b41ebd7b7a6259104af2d0b24c9`, not a change to the running
candidate's source, generated Web output, or CI configuration. It uses
only the exact actual R30 v2 fresh package built from source
`12480113842e2fc53a88d96aa76bfde30dd6ecb4`, helper
`60ddb7a24486cd562842476163e4e5892b640f51`, run 51611617510, job
159525035444, artifact 17777869713. The verified helper ZIP SHA-256 is
`efe9f523321a638ed23455b4bc4e77ca1236c0ca9b635ed960332eee1e8260bf`.
The exact npm tarball SHA-256 is
`2e32296bc792fcb596745695353a5c5053920a909a2fcf22c54ddfffa44674a1`,
2,386,667 compressed bytes, 61 regular package files. No npm archive is
copied into this evidence folder.

A fresh isolated Node 24.24.0 / npm 11.21.3 consumer installed exactly
that local tarball using `npm install --offline --ignore-scripts
--no-audit --no-fund --package-lock=false`. Its actual installed 61-file
inventory, byte counts and SHA-256 matched the audited package receipt.
The runtime resolution probe verified real, non-symlinked local package
paths and both actual public entry-point and WASM byte hashes without
evaluating SDK code. Both modules were initialized by the subsequent
actual tests. The default module and asset-enabled module each rendered
on the **CPU**, no browser, GPU renderer/device, or benchmark.

The original pinned source test SHA-256 is
`d3c7b4d7e2c52e23a550e4f3fc1267793d55a7ab98393e07f1ecfab2bb7ecbad`.
The adapter changed only two SDK import lines and one WASM path line,
so the installed test imports `@tria-rs/web` and `@tria-rs/web/gpu`
from the local package. The adapted SHA-256 is
`ac2521cb7e4de1aa6ef60075901f016cfb1dfc99ed9f36778d26d3aa84d75c95`.
All assertions and fixture data are otherwise identical. The five pure
adapter tests verify exact adaptation and fail-closed resolution controls;
these tests do not run a compiler, SDK, renderer, or npm. The actual
installed replay verified all six scoped runtime cases, including degree
0–3 view dependence, explicit projection, packed degree zero, malformed
input and invalid count admission, cross-realm and byte subviews, empty
schema and scene replacement. **All eight observed SH witness JSON records
exactly match the actual fresh v2 source-test records**, including frame
RGBA hashes and changed pixels where recorded. Alpha 255 is composited
opaque-background output, not a statement about source opacity.

Targeted installed PLY TypeScript compile: **NOT RUN**. No existing
locally verified TypeScript 6.0.2 compiler was found, and no toolchain
installation/provisioning was authorized. The actual packed emitted
PLY declarations and both real WASM export sections were independently
checked as bytes. The hosted package's generic strict NodeNext/Bundler
declaration tests and installed sphere/ribbon examples passed separately;
they do not constitute an installed PLY declaration or runtime witness.
The included PLY-specific type smoke/configs and resolver trace validator
remain prepared-only, with pure negative source-alias/stub controls.
Actual GPU presentation remains the separate strict browser gate.

## Exact receipts and reproduction

- `evidence/installed-ply-verification.json`: definitive local receipt,
  archive/runtime digests, exact line changes, eight observed witness
  records and toolchain/acceptance scope.
- `evidence/installed-ply.log`, `evidence/source-ply-sdk.log`: actual
  independent installed and fresh helper source runtime logs.
- `evidence/runtime-resolution.json`, `evidence/offline-install.log`,
  `evidence/web-package-report.json`: real archive/installation evidence.
- `installed-ply-adapter.mjs`, `test-installed-ply-adapter.mjs`,
  `r30-splats-ply.test.mjs`, `consumer/`: exact test-only adapter, pure
  tests, source input and generated replay files. No source import or
  assertion substitution.
- `SHA256SUMS`: exact 16 original evidence ZIP file digests (excluding
  itself and this explanatory README). The original replay ZIP has
  17 entries, 24,822 bytes, SHA-256
  `95c1fbc6b3e1d58bc8ae38d805eb05449f8e4d0bbbe93343d2d4ef73914ba550`.

To repeat only on an explicitly supplied and independently verified
same exact local tarball, create an empty consumer, install it offline
as above, run `node installed-ply-adapter.mjs r30-splats-ply.test.mjs
/path/to/consumer` and verify the generated resolution probe output
against the same exact package receipt before running
`node --test installed-ply.test.mjs` from that consumer. The pure tests are
`node --test test-installed-ply-adapter.mjs` from this evidence directory.
This yields a new execution receipt; it is not evidence of performance,
renderer comparison or GPU/backend parity.
