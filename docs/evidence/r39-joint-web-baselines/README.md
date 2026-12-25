# R39 joint Web baseline (actual original)

This directory preserves the single original joint diagnostic archive and two
independent archive-only audits. The diagnostic ran the exact previously
accepted R38 installed npm package, not a fresh build or a corrected R39
package. The R39 fixtures were test-only. The successful workflow wrapper means
that its strict guards classified the observed outcomes, not that every target
behavior passed.

- R38 accepted source: `69b8a755554b7fd90c144fede2c0e7d691866d0d`.
- R39 common test-only source: `3bfd1795e5d2c843474b5c2f6d169a2cefe3a0e5`
  (tree `7c1d520f60fd7ade6941143da52e050afc9df4a6`).
- Diagnostic workflow: `397e15c777e526f4bfe377f99be3bb4522ec3467`
  (tree `8e4a62138f30b8734327613a0d73b1c819dd0d02`).
- [Actual run 51700362327](https://github.com/OnourImpram/tria-rs/actions/runs/51700362327),
  job 159820023566, [artifact 17815390741](https://github.com/OnourImpram/tria-rs/actions/runs/51700362327/artifacts/17815390741).
- Original archive: 125,349 bytes, SHA-256
  `fd12434c660ee871dba740045965775385dcf3ab425a43268978480aa300de5c`.
  Both audits independently checked all 113 entries, all 112 SHA-256
  manifest rows, and the entire prior R38 package inventory.
- Prior actual R38 fresh archive: artifact 17813265103, 4,948,876 bytes,
  SHA-256 `9e89646818cfc176154f9df75863dd8f21bd68958161175456143d3934f63717`.
  Installed npm archive: SHA-256
  `e1f6cc2ad9b1a134519dae8f8243911c184d24f5805e6e9165e471758b20521e`,
  exactly 65 members; binding 208 inputs / 11 outputs. The helper verified
  the unmodified installed member inventory before and after actual execution.

## SDK custom resolver returned-buffer ownership

The installed asset-capable SDK executed four tests against actual WASM.
Three positive controls passed; the reused scratch storage target failed
with the original test exit 1. The independent guard accepted only the
specific observed returned-buffer alias, not arbitrary test failure.

- Independent returned resources and disjoint subviews preserved both
  triangles exactly. The budget-rejection control preserved the previous
  rendered scene and never entered native adoption.
- With one reused scratch range, the resolver returned the correct distinct
  bytes and progress reported the first dependency complete before reuse.
  Both later raw-map byte hashes were instead those of the second dependency,
  with the same backing at offset 4. Actual geometry bounds were both at
  the right triangle, the left pick was null, and the left pixel was black.
  Nonblank pixels decreased from 256 to 128; both RGBA and serialized scene
  hashes differed from the independently returned reference.
- Classification: `confirmed_guarded_red`. This demonstrates an observable
  ownership behavior, not a violation of an earlier explicit immutable snapshot
  guarantee. The new contract is intended to strengthen practical scratch
  reuse after completion. This is not a native pointer, exploit, or memory
  safety witness.

See [hosted receipt](hosted-resolver-buffer-receipt.json),
[independent audit](sdk-independent-audit.json), and its
[exact verifier](verify-sdk-independent.py).

## Genuine browser lost-render viewport behavior

The separate headed Chromium 151 WebGPU and WebGL2 diagnostics used the
same original audited install. The native WebGPU device-loss barrier and the
typed device-lost error were observed in each WebGPU case. The first
cross-size rejected WebGPU render changed the target engine viewport from
81×49 to 97×65 despite no successful frame; the same-size WebGPU and
cross-size WebGL2 cases were healthy controls.

WebGPU original exit 1, `confirmed_guarded_red`; WebGL2 original exit 0,
`healthy_control`. Both independent browser guards gave exact qualifying
receipts. All three actual native loss cases, nine PNGs, 30 RGBA buffers and
21 scene serializations were audited, including exact PNG decoding.
These native-loss controls establish actual software-browser behavior,
not universal physical GPU coverage.

See the [WebGPU hosted receipt](hosted-lost-render-webgpu-receipt.json),
[WebGL2 hosted receipt](hosted-lost-render-webgl2-receipt.json),
[independent browser audit](browser-independent-audit.json), and its
[exact verifier](verify-browser-independent.py).

## Replay the archive-only audits

From the repository root, set `R38_FRESH` to the original R38 fresh archive
above. The following commands verify existing evidence and do not run the
product, download dependencies, or launch a GPU. The browser auditor uses
Pillow for exact PNG decoding.

```sh
D=docs/evidence/r39-joint-web-baselines
python3 -B "$D/verify-sdk-independent.py" "$D/original.zip" "$R38_FRESH" \
  < scripts/verify-r39-custom-resolver-buffer-ownership.py
python3 -B "$D/verify-browser-independent.py" "$D/original.zip" "$R38_FRESH" \
  scripts/verify-webgpu-first-lost-render-viewport.cjs \
  scripts/verify-webgpu-first-lost-render-viewport-receipt.py
```

The original archive is authoritative and is preserved once. Extracted
receipts are exact original members for convenient review, not reconstructed
or new executions. Corrected verification and final release gates are
separate from this baseline.
