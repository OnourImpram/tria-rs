# R28 renderer-owned animation loop disposal

## Provenance

The actual initial defect, regression and correction were evaluated on the
isolated R27 source `9b6aebaf8e5c195afea3203ce166572433a1d08c` on Node 24.24.0,
TypeScript 6.0.2, using the tracked CPU WASM SHA-256
`e7ecde0ce0f7604677b2c502f5339ea8c4d335db981c63fb03c961aa597b3fa2`
and GPU-module SHA-256
`d983a5fd7c371f6a583aa889557a7f362e131e1bb6e4f01984e46588038adb5b`.
A workspace reset occurred after the tests completed and before the source
commit succeeded; original raw test log files and local code were lost.

The exact retained source/test replacements were reconstructed against
restored R27 `31d5b223b5a9f423ca0d20935e7bde4665fa9db5` (tree
`9e15de8eb66bd6b933c585672a0982a1f8246e32`). All original SDK source anchors
matched, and the tracked module hashes are identical. Recovered source commit
`ab6410bfe0738509686bde8af8431515b1e40600`, tree
`7c647078e729606fc7125efa9879b36fe14cac89`, passes diff check. No post-reset
compiler or Node execution was performed in this branch; a fresh hosted
verification is necessary for the recovered integrated revision.

## Prior observed differential before reset

The public SDK documents that an animation loop ends when its renderer is
freed. The actual engine and SDK GPU wrapper were used with simulated DOM/RAF
and a stub raw renderer, as in existing JS lifecycle tests. A hidden page
had zero queued frames and one document visibility listener. Calling
`renderer.free()` freed the raw renderer once, changed its state to `freed`,
but left `loop.running === true` and the listener registered. A subsequent
visibility transition scheduled an otherwise unnecessary frame; that frame
finally stopped the loop. Visible and callback-triggered frees similarly
left a pending frame. No real browser, physical GPU or memory measurement
is asserted for these tests.

The correction privately registers only SDK GPU renderer owners in a weak
map, tracks live associated loops, removes the owner before stopping its
loops during free, and unregisters on every stop path. Other renderer or
engine-only loops remain independent. A custom structural renderer keeps
its existing next-frame state polling. No raw ABI or package metadata change.

The identical five regression tests yielded **1/5 before, 5/5 after**. Four
prior failures were the hidden paused state `[true,0,1]` instead of
`[false,0,0]`, visible and callback state `[true,1,1]` instead of `[false,0,0]`,
and the shared renderer's two loops remaining running. The structural custom
renderer control passed before and after. Existing CPU and GPU SDK test files
plus the new five tests passed **64/64**; TypeScript no-emit, emitted build,
and README tests **10/10** passed. These are historical observed results,
not restored raw evidence or a fresh full SDK/browser result.

Reverify on the recovered code from `packages/tria-web`:

```sh
node --test test/r28-renderer-loop-disposal.test.mjs
node --test test/cpu.test.mjs test/gpu.test.mjs test/r28-renderer-loop-disposal.test.mjs
npm run typecheck
npm run build
node --test test/readme.test.mjs
```
