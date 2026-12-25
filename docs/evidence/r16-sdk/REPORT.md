# R16 checked SDK physics primitive construction and mass conversion

Exact source dependency: native physics ba33aab3a2511c05530d639ba635a6bdb7685274, merged into SDK docs/soak/R12 branch f19c5ff at fe49d5c8dda143a620ca57122d1c19c9566a5545. The SDK delta depends on the checked native constructor. No generated WASM or ABI changes.

Actual baseline compiled R11 pin 111544b, CPU b1156605e30f038e44082f3be64ca7e2fb76b6721dd7c9fd4b1818a3a4b283ed and GPU cd712c3b712ec820780ab486d1f1b9ec6993d320956dbb90df9ab70e31b2bbd0.

## Evidence

- Both modules accepted minimum positive f32 mass 2^-149 for all three public primitive APIs (sphere, box, capsule). In actual emitted R11 WASM all six creations succeeded, all six first 1/60-step calls returned success, but transforms contain NaNs, worldPosition and renderCpu fail invalid transform/scene. See r11-raw-probe.jsonl.
- Both modules and all three shapes with f32::MAX mass and moderate size 2 admit despite legacy f32 mass/inertia moment calculations overflow (legacy maps nonfinite moments to locked inverse inertia; native R16 checked constructor errors explicitly). Public body position alone need not be invalid in this case; defect is admitting unrepresentable physics properties.
- Positive 2^-150 and negative -2^-150 JavaScript numbers became +/-0 at the original wasm conversion boundary and created static bodies silently. Exact zero remains deliberately static; both masses 1e-18 and 1e18 move normally, all three shapes. The positive sub-f32 number and negative mass cannot be distinguished from exact zero by core after coercion.
- New SDK cases against actual baseline: four red at missing inverse mass rejection and underflow rejection; two ordinary/static/extreme-positive cases green. With new TS converter on same actual R11 wasm, four cases green (underflow and ordinary controls), two deliberately native-dependent reds remain until integrated R16 rebuild. No fake green claim. All 138 previously applicable real R11 SDK tests pass with this wrapper, tsc --noEmit passed.

## Scope

Keep raw ABI signatures, existing radius/half extents/mass validation and existing engine node transform semantics. Use exact RigidBody::try_dynamic for all three primitives before popping free body slot, mutating a body, allocating stable ID, or linking scene node. Propagate native typed BodyError through the existing SDK error path. Do not alter ground/mesh or simulation step. In the TS public API, reject a negative/nonfinite mass and a positive nonzero input that rounds to zero before wasm conversion; all other admitted masses are governed by the core checked constructor. Exactly zero static behavior and previously admitted finite masses 1e±18 preserved. No blanket magnitude cap.

Native regression covers retained free slot and original body state, no links/IDs, zero live body count and unchanged scene pose/pixels after all six invalid mass/inertia calls; next valid creation reuses the free native slot and consumes the next handle once. Positive native regression covers all primitive shapes for mass 0, 1, 1e-18, 1e18, finite positions and identity orientation with gravity. Native and strict lint result logs pending at this point.

Exact merged source validation complete: asset-enabled native 55/55, CPU-only native 40/40, strict asset-enabled all-targets Clippy and crate fmt passed. Both new native tests confirm checked construction leaves private body/free slot tables and public links/handles unchanged, identical rendered pixels on rejection, and preserved valid motion for static and 1e±18 masses. Native-only build used an existing cache, two jobs, debug information disabled and incremental compilation disabled. No native WASM or browser rebuild performed. R16 SDK JavaScript regression tightened to actual Error with inverse-mass/inertia terms, RangeError with mass for underflow; 4/6 green against old R11 binary and two native-pending red.
