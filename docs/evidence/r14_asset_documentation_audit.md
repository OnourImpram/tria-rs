# R14: asset API and format boundary documentation audit

Documentation-only review against the asset R13 source
`47986267e6b73a7cfec7c6da91f97d45b36c9772` (production R12
`99b5d77422dbdc55c84708e6c4380e89b1713053`). The canonical
[asset guide](../ASSETS.md) now distinguishes decoded source resources,
renderable stages and authoring/export state.

| Previous ambiguity | Verified correction |
| --- | --- |
| Motion table stopped at position/normal offsets; all extras omitted | Tangent morphs and conventional target names are retained in supported mesh streams; arbitrary extras remain unsupported. |
| Draco listed as a single checkbox | Default-enabled triangle-list decoder; no Draco morph bindings or strips; valid additional ordinary accessors and decoded-point ordering are verified. Optional fallback behavior depends on the feature. |
| KTX2 listed as though ordinary GLB import could upload compressed data automatically | Feature opt-in, RGBA8 level-zero decode, distinct explicit Basis block transcode, adapter-dependent upload, white CPU/unsupported GPU placeholder and explicit compressed-export failure. Single-image-plane and known-format preflight bounds are documented. |
| AVIF shorthand suggested all alternative textures fail | Native optional AVIF with supported core fallback uses that fallback. AVIF itself is not decoded inside glTF. |
| Missing texture coordinate warnings described too broadly | Selected non-default set/transform requires an attribute; the existing absent default-UV0 compatibility path supplies zero UVs. Incompatible non-primary sets can be omitted with a warning. |
| Limits table did not distinguish a legal oversized inverse-bind accessor or decoded stage views | Full declared count budgeted, only used joint prefix retained. Parser/image limits, logical 512 MiB stage-view cap, and hard stage/texture bounds are separate, not a total process-memory promise. |
| GLB implied general lossless authoring | Documents deliberate source loss cases: normalization, dropped alpha/metadata/extension maps, unbaked authoring requirement, explicit skins and clips, decompressed geometry, PNG output and omitted source camera/light hierarchy. |

The following were checked directly against implementation and the recorded
fixtures, not inferred from a format name:

- Inverse bind prefix and sparse budget checks:
  [R10](r10_inverse_bind_accessors.md).
- Real Blender Draco/core stream import and exact retained re-export:
  [R11](r11_draco_mixed_streams.md).
- KTX2 preflight and bounded synthetic allocation witness:
  [R12](r12_ktx2_preflight.md).
- KTX-enabled and disabled feature-path fixture, byte-identical ordinary
  GLB output and trusted signatures after failure:
  [R13](r13_cross_feature_asset_soak.md).

The historical 0.3/1.0 reference corpus reports retain their version labels
and original counts. R14 adds no new corpus or performance claim. The
renderer compressed-texture contract was also cross-checked: base block
alignment, software white placeholder and unsupported adapter white
fallback are unchanged by the separate mip-chain and color-tag repair.

Checks performed in R14: all 45 relative Markdown links in README,
ASSETS.md and THREEJS_REFERENCE.md resolved locally; `git diff --check`
and `cargo fmt --all -- --check` passed. The public Rustdoc companion
diff changes documentation comments only (non-documentation lines
verified byte-for-byte). No new native or WASM build was started; the
last recorded test gate remains R13 (76 assets tests/doctests, 34 facade
regressions and feature-specific checks).
