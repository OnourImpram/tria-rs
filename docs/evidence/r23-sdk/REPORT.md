# R23: export attached lights at their current resolved world pose

Baseline pinned source and generated modules: `9fd8062ec14a09c53f46b895ca4724e0b73d0e77`.
CPU SHA256 `12234b3cabf9a83f263f9a9ec653933225bbe3e04130cf132dbd192377bfd41f`;
GPU-capable SHA256 `507b74feb4d7354e3febf0af8924fa63d00cd8db9312dcb69320e798d213cdcd`.
Node v24.24.0 actual emitted modules (CPU readback in both).

The public export returned stale attached light fields because the
render snapshot was the only caller resolving regular lights. The
model-sun path already independently resolved its current orientation.
A legitimate sphere/point-light scene reproduces actual wrong saved
pixels: light attached at [0,0,3], first render center [132,132,132,255];
move its node to [10,0,3] and export without drawing. The old document
still records [0,0,3]. Importing it reproduces the complete old bright
image. A current render is dark [0,0,0,255] at center, and importing
the document only after that draw reproduces the entire dark frame.
Both modules show these exact results. Before first rendering, an
attached light initially at [0,0,0] but parent node at [0,0,3]
also exports its stale authored position. Directional, point, spot,
and rectangular lights all exhibit the same stale behavior on
reparent/movement/rotation; independent lights are not affected.

Extracted the existing regular-light placement implementation into a
single helper used by rendering and export. It operates directly on the
cloned doc light lists during export, preserving the old live rig,
frame count, attachment lifetime and collapsed-basis fallback rules.
The model-sun special handling is unchanged. Canonical JSON captures
resolved world-space lights, not the runtime node-attachment relation.
No raw/public API signatures changed.

Native tests in the isolated clone using the loaned host target:
- native-red.txt: baseline 0/2 (both newly added fixtures fail).
- native-green.txt: source 2/2, current and never-drawn pose, reparenting,
  no live mutations, no hidden draw, collapsed-basis control, detach,
  exact full pixel import and invalid composed transform recovery.
- native-assets.txt: 58/58.
- native-cpu.txt: 43/43.
- clippy-assets.txt, clippy-cpu.txt: strict -D warnings success.
- cargo fmt --check and tsc --noEmit pass.

SDK tests on actual prior WASM: red.txt 2/6 green, 4 exact pending
failures (two current-pose assertions and two full-frame imports);
the invalid-world export control already passes on both modules.
With R22 wrapper and all SDK tests, full-previous-wasm.txt 175/179,
only the same four native-pending failures. Fresh regenerated WASM
and actual JS green still require root's integrated rebuild; no
claim that the previous binary implements the correction.
No generated WASM or GPU build was run by this clone.
