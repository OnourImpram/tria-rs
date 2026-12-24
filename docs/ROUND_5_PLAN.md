# Round 5: evidence-led hardening
The independent audit used R4 code and compiled web modules at `11db9f18` (the published checkpoint tree has the same code, plus the final test/inventory record). Six reviewers were assigned disjoint attack surfaces; failures must be reproduced and regression tests retained. A failed assertion is not necessarily a distinct defect. The main branch remains unchanged while fixes are reviewed.

| Priority | Workstream | Reproduced issue / acceptance |
|---|---|---|
| P1 | Simulation | False CCD contacts near a mesh edge; tunneling and missing contact response at translated coordinates; approaching initial overlap. Validate actual geometric feature, retain relative precision, preserve contact response and controls. |
| P2 | Physics queries | Small/distant sphere false hit, NaN masks valid hit, capsule inside ray and nearly parallel plane. Use robust numerics; consistent inside semantics; retain sensor and stable-handle controls. |
| P1 | Renderer | World-space pick error under translated camera; preserve accurate geometric interpolation. |
| P2 | Renderer | Constant far-depth interpolation violates strict LESS; off-axis stereo shadow slice misses visible corners; negative nearest-repeat seam differs from Vulkan. Retain CPU and software Vulkan conformance tests. |
| P1 | Assets | Motion state switch drops unrelated draw, layer and current GPU state on error; implement preparation/commit within existing APIs. Optional Basis texture fallback must load available core PNG. |
| P2 | Assets | Exported clips lose terminal hold; implicit glTF material inconsistent with explicit defaults. Preserve inactive authored UVs when safe, otherwise record the explicit stage snapshot boundary. |
| P1 | Web SDK | Stale shader handle can select another shader; parent-child physics update order, removed model retains palette on reparented mesh, failed model load/light update modifies prior scene. Preserve state invariants and add dual-module regressions. |
| P2 | Web SDK | Retired selection keys grow memory; bound state by live nodes without losing valid selections. |
| P1 | Release gates | Blank canvas with live status falsely passes web smoke. Synthetic Studio backend switches falsely pass. Check actual canvas pixels and backend on each selected scene; positive/negative controls must discriminate. |
| P1 | Full adapter validation | Running every ignored GPU test exposed a pre-existing wide-line black-texture bug (same R4 and R5 image hashes; mean error 15.5502). Preserve ordinary filtering and choose explicit level-zero sampling for zero UV footprint. Verify both native tiers and WebGL2 shader lowering. |
| P1 | Studio mobile layout | New per-scene width evidence exposed a 651px Shader Graph canvas in a 390px viewport. Require each scene canvas and document to fit the configured width. |
| P1 | Packaging | Clean npm tarball imports a non-existent dist entry. Build on pack with pinned tooling and test extracted package. |
| P1 | Cross-feature CI | Published R4 CI revealed two build gates omitted from the local all-features core pass: GPU material test triggered constant chunk-size Clippy; native no-default-feature test referenced the assets module unconditionally. Fix both and execute the exact gates. |
| P2 | Evidence | Truncated parity log with only 3 of 31 cases incorrectly passes. Match exact expected inventory and limits. |
| P1 | Browser ownership | A pending restore can configure a canvas after the renderer was freed and a replacement renderer has opened it. Reproduced on the working Chromium WebGPU profile: replacement subsequently fails with an invalid cross-device texture view. Serialize/cancel handover and test actual GPU-fenced draws. |
| Verification | Browser | Raw WebGPU canvas failed as well as Tria in default Chromium compositor configuration; correct software Vulkan compositor ran 70 fenced frames for raw/1×/4× and recovered a destroyed device. Add repeatable recovery controls and document actual environment, not a fabricated renderer defect. |

## Integration gate

- Exact targeted red-to-green evidence and baseline controls, with no unsupported hardware claims.
- Full locked Rust workspace tests, both GPU tiers and exact software Vulkan scene inventory, plus new parity tests.
- CPU and GPU WASM rebuilt, source stamps and notices checked, TS/Node full suite; real Chromium canvas/scene checks where supported; package tarball consumer.
- Formatting and Clippy; checkout manifest and exact remote tree equality. Publish on PR #3, not main, until CI and review.
- Record unresolved real-device and authoring boundaries as such. No silent test skip or wider tolerance to make a failing test pass.
