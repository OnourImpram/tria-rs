# R26: actual typed-array metadata and model FileData across realms

Base: parent source `5bfc7477b625c1cf49ee2cf3ade19e41ae35bb79` and
its fresh generated SDK child `2beb27fb3bb79f189263bb7e1e535aba8ba5565f`.
Exact emitted modules used for every red and green run (unchanged):
CPU SHA256 `80746a2991fee3a3fe6a55fd861c51c7d15cfb6081bd6d5d1c23e5e190b4e736`;
GPU-capable SHA256 `f2f605dfb1b66e3e09900ff7d847a33b8e2365d7e0c279835cda128ce0290266`.
Node v24.24.0, actual WASM modules, model/texture CPU readback only.

## Actual safe baseline

The packed transform path already normalized intrinsic typed-array
metadata. The other public typed-stream facades still passed original
views or observed own byte metadata. The generated glue uses
`.length` for allocation and native vector length while TypedArray.set
copies the actual typed elements. Only *overreported* length or
byteLength was tested here, never underreported lengths, small
allocations with oversized writes, or attempts to access unrelated
memory.

Both actual modules: a genuine points Float32Array with 9 actual
position floats but reported length 12 returns four vertices and
indices instead of three; a genuine one-float shader parameter view
with reported length 17 is rejected as too many parameters. Genuine
three-entry UInt32 triangle indices with length 4, 14-float splat
with length 15, and four RGBA bytes with reported byteLength 8
are incorrectly rejected. Geometry edits also fail to honor the
actual position count. The old GLB loader accepts local Uint8Array
and ArrayBuffer but rejects both genuine foreign-realm types with
the file-data TypeError; external glTF resolution has the same
type guard. These are actual SDK-path observations, not a claim
of a low-level exploit. Separate-realm evidence uses Node vm,
not a browser iframe test.

## Scoped correction

Share one intrinsic brand/buffer/byteOffset/length helper for
documented typed streams, producing a plain local view of the
same backing region, without a data copy. Apply it to geometry
create/update, textures' raw pixel bytes, splat record and shader
parameter inputs, and the previously normalized packed transform
path. Preserve ordinary supported number arrays and other valid
typed numeric streams, integer index validation, nonzero subarray
offsets, signed/zero values, texture sizing and native validation.
Model FileData uses the genuine Uint8Array brand and true
ArrayBuffer slot; both local and foreign realms work, wrong
signed/DataView brands still fail. The generated low-level APIs,
raw module/ABI, and CPU benchmark scratch facade are unchanged;
no universal protection against arbitrary prototype mutation is
claimed.

## Verification

`red.txt`: focused actual 0/16 old; `green.txt`: focused actual
16/16 corrected. `full-red.txt`: isolated old package plus the
same tests, 199/215, only the 16 new expected failures.
`full-green.txt`: 215/215 corrected, using the identical WASM.
`typecheck.txt`: tsc --noEmit passed. Initial full test run
exposed a declaration-comment check on the inferred map type;
the final source uses explicit type-level kinds with no public
constructor-map declaration, and the existing declaration gate
passes without relaxing it. The external fixture uses the real
repository ribbon GLB and external binary resolver; its complete
render and clip/bounds/node controls match the local reference.
Source diff and independent review complete, final source commit
`93d2b28f296a5cb315de3f67061d8735140069e3`. No native compile,
browser or generated WASM modification.

Separate incumbent observations for future triage, not expanded
in this tranche: ordinary number arrays with custom iterator are
not the intrinsic-view case and retain their existing conversion
semantics; the CPU benchmark scratch API has independent lifetime
questions, not part of the public resource-view correction.
