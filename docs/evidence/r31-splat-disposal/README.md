# R31: reject disposed PLY facade before byte marshalling

This is a narrow **TypeScript-only source** correction and safe native-boundary
regression against the exact already-built R30 WASM modules. No new WASM
build, hosted CI, full suite, browser/GPU or installed-package test is claimed.
The final R30 candidate is unchanged. The test-only source object is
`dc2dd1b69e2b71bdf07dfa6f1478f11e6a5cb4b2`; the separate source correction is
`2db96d8b175169fc4a674aface401281afe4a99f`.

The public PLY facade captures its raw engine. R30 disposed the raw engine
without an owner check at the PLY facade; generated glue copies bytes
before the raw native invocation. A normal deferred file read can finish
after its owner is disposed. To safely test the boundary, the 479-byte
synthetic fixture's stale raw entry is counted by a temporary prototype
spy which immediately throws, **without** delegating to the marshalling
code or invoking a stale native pointer. Valid live calls delegate to
actual native code. Another independent engine's existing PLY pixels,
resident count/degree and valid deferred load/project/render are checked
before the stale-boundary assertion. This is not a leak, trap or memory
corruption reproduction.

Actual Node 24.24.0, both CPU and asset-enabled WASM modules from the exact
R30 package:

- R30 baseline: 0/2 passed, 2 failed at the intended final assertion,
  stale raw entry 1 instead of 0. All earlier independent live controls
  completed; the stale spy prevented native invocation.
- Corrected source: 2/2 passed, stale raw entry zero and synchronous
  disposed-owner rejection. Other live controls unchanged.
- Focused R13 lifecycle soak (5), R28 loop disposal (5), R30 PLY (6) and
  new disposal (2): **18/18**, no skips; all eight R30 SH witness records
  exactly match the fresh R30 source witness (including actual hashes).

The fix keeps a private lifetime token per raw engine, independent and
non-retaining of the engine wrapper; disposal marks it synchronously
before cleanup/free. PLY load checks owner liveness before byte view
normalization or the generated raw call. Existing loop liveness uses the
same token; public facade constructor and WASM ABI are unchanged, no
other splat behavior changed. The helper is available internally for
future async asset adoption checks, not publicly reexported. The exact
source correction must still pass integrated TypeScript/fresh package and
mandatory release gates. No local verified TypeScript compiler was
available; no toolchain was provisioned.

The actual raw evidence is retained. The baseline log replaces two private checkout URL prefixes with portable
`file:///tria/` and normalizes four whitespace-only lines; the original
SHA-256 and exact normalized SHA-256 are recorded in `receipt.json`.
Corrected and scoped Node logs are unchanged raw output. This separate
evidence-only object does not modify the production source correction.
