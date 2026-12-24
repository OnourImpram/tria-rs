# R27 CPU SDK scratch-buffer initialization

New exact differential after workspace restoration:
- Baseline: `05def4d7035620640fe47b5587e93b96335187ab` (restored remote R26).
- Reconstructed correction: `37cfe3fc6158a87bb475611f1b011bc56224ad8c`.
- Identical test SHA-256: `7cc38bc10efa92f51dec8ee4eb1bedec9ca38ec15e79d1b3c9f771a26b5b2d7b`.
- Identical CPU WASM SHA-256: `e7ecde0ce0f7604677b2c502f5339ea8c4d335db981c63fb03c961aa597b3fa2`.
- Identical GPU-module WASM SHA-256: `d983a5fd7c371f6a583aa889557a7f362e131e1bb6e4f01984e46588038adb5b`.

The prior isolated source and evidence Git objects were lost before integration.
The exact replacement and fixture were recovered from the retained execution
transcript. Its earlier baseline `521feab8` used older CPU and GPU binaries
(`80746a29...` and `f2f605df...`). The results below are **newly reproduced**
against the restored, newer R26 binary; they do not rely on the lost object's
prior result. Node v24.24.0, TypeScript 6.0.2. No Rust/WASM rebuild,
browser, GPU execution or shared compilation cache was used for this differential.

In a fresh JavaScript process initialized with `initTriaSync`, the valid CSS
row `Float64Array.of(.5,0,0,1,1)` and 3D curve row
`Float64Array.of(.5,0,0,0,1,2,3,2,4,6,3,6,9)` separately threw
`TypeError: Cannot perform Construct on a detached ArrayBuffer`. In each
process, memory grew from 1,245,184 to 9,371,648 bytes during the first
pointer accessor. Repeating the calls succeeded with `.5` or
`[1.5,3,4.5]`, respectively, matching the independent allocating Rust exports.
The correction resolves all five stable scratch offsets before obtaining
its current memory buffer, then refreshes each view and updates the cached
buffer. No extra copy or ABI change is introduced.

Run from `packages/tria-web`:

```sh
node --test test/r27-scratch-lifecycle.test.mjs
npm run typecheck
npm run build
node --test test/readme.test.mjs
```

The identical four new tests produce baseline **2/4** (both first calls fail;
both controls pass), then corrected **4/4**. They also verify exact allocating
reference results through a standard one-page memory grow, actual zero-copy
small output views, 4096-row scratch capacity and the 4097-row allocating
fallback for both evaluators, and all 160,000 instance output floats.
TypeScript no-emit check, emitted build and the existing README test file
(10/10) pass. Test inputs are ordinary typed arrays with complete records.
This scoped differential does not claim coverage of unrelated SDK APIs or
arbitrary metadata overrides. No performance measurement was performed.
