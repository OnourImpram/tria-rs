# R102 — bounded work, geometry and import transactions

This document separates the test-first isolated observations from the ordinary
integrated release gates. A successful isolated job is not an installed
cross-platform release, a physical-GPU benchmark or a registry publication.

| Change | Observable contract | Permanent regression route |
|---|---|---|
| CPU medium static mesh band indexing | Keep the existing bounded reference ratio, allocation limits, order and every output pixel/depth value; use the index for qualifying medium-sized meshes only. | `tria-render` ordinary debug/release test module `r102_medium_band_index_tests`. |
| Native Full particle instance uploads | Bounded 2 MiB byte mirror; unchanged ordered records cause no write, changed contiguous span is written, above-capacity and replacement paths use complete upload/recovery. Tier1 and WASM are not altered. | Dedicated Linux software Vulkan Full1/Full4 readback gate; excluded from the generic adapter selector to avoid duplicate execution. |
| Lathe profile normals | Stable finite unit normals for extreme profile slopes while retaining position, UV and index words and ordinary coordinates. | `tria-geometry/tests/r102_lathe_profile_normals.rs`; independent Three.js r188 profile reference and raw verifier. |
| Packed PCD RGBA | Exactly one packed `rgba` U32 (0xAARRGGBB), including alpha zero with unassociated color; ASCII, binary and LZF field-major binary-compressed input. Prior opaque `rgb`, bounds and exporter policy remain. | Native test plus source and clean-room installed Web fixtures; the ordinary source/installed guard compares all literal rows. |
| Selected index update | Bounded, owned contiguous U32 update for static geometry; invalid range, stale/missing geometry ID or unsupported skin/morph streams deny atomically. Existing API and unmodified vertex attributes remain. | Native standalone WASM-crate unit tests, Web source and installed entry fixtures, strict declaration checks. |
| Studio legacy local import | An asynchronous single or paired import cannot overwrite a newer authored scene edit, including an accepted/cancelled gizmo gesture. Overlay-only visibility does not invalidate. HDR/EXR in-place dispatch remains separate. | Current normalized desktop/mobile browser transaction gate on the same fresh Pages build, including actual chooser, file, history, rendered pixels and no-JS controls. |

## Isolated observations and limits

The [five-lane current proof run](https://github.com/OnourImpram/tria-rs/actions/runs/52924532701)
preserves each original artifact separately. CPU: 19 expected work rows per
profile, two tests per debug/release profile and 76 byte-exact original raw
comparisons. Lathe: ten tests each in debug and release, 171 targeted normals
corrected with original position/UV/index words preserved. Native PCD: six tests
each in debug and release, 57 identical literal rows and 22 prior controls.
Native Full particles: 34 targeted cases resolved; actual queue writes decreased
from 25 to 13 and uploaded bytes from 51,380,288 to 17,826,016 in each of two
software Vulkan Full modes, with 152 cross-run evidence files compared. These
measure queue work and readbacks, not frame-time, physical hardware throughput
or application-wide performance.

The original Web job failed before compilation on its excluded-workspace
manifest selector. The [Web-only harness correction](https://github.com/OnourImpram/tria-rs/actions/runs/52925451926)
targets the exact same frozen product and tests using the standalone
`crates/tria-wasm/Cargo.toml`; it does not repeat the admitted native lanes.
Keep any original failure distinct from subsequent evidence.

## Integrated release gates

The ordinary CI, fresh Web and Studio build-input bindings, canonical installed
package, native Linux/macOS/Windows checks, Rust 1.88 compile checks, software
browser and GPU readbacks, distribution inventory and independent gitless
repack must still pass on the actual integrated candidate. Pages checks use
the single published build, and deployment must be compared against the exact
main build output. A local or hosted software renderer does not certify a
physical GPU, iOS device or universal Three.js superiority.
