# R24: published glTF signed normal map scale

The [published 2021 glTF 2.0.1 Material Normal Texture Info specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#materialnormaltextureinfoscale)
and its embedded JSON schema describe the normal texture scale as a
number, default one, without a minimum. The additional texture section
defines multiplication of the mapped normal's X and Y components before
normalization. Negative scale reverses both components; it is not negative
color, opacity or occlusion. The independent occlusion strength property
does have the unit-interval constraint.

## Actual baseline

The original R22 normal-map triangle has authored NORMAL, UV0 and a one-pixel
normal texture with bytes [218,128,218,255], with the asymmetrical
directional light. Changing only normalTexture.scale, the existing
integrated release CLI refused all three finite signed values −0.5, −1
and −2 (1,408–1,412 byte GLBs) as a material texture scale out of range.

The paired positive values and equivalent complemented R/G normal texture
bytes [37,127,218,255] were accepted:

| Source | Checksum at 192×144 | Center RGB |
|---|---|---|
| Default / +1 | 52e66ccd21e00ea6 | [195,196,197] |
| +0.5 / +2 | 109eb08c20891953 | [193,194,196] |
| Scale zero / no normal map | 62bf46e2ea90632c | [182,184,186] |
| Complemented XY, +0.5 | 6a3bb4663529b806 | [155,158,163] |
| Complemented XY, +1 / +2 | 55cab8ee552e3305 | [112,118,127] |

The complemented maps give the corresponding expected inverse normal
orientation, independent of the parser's negative-value rejection.
The identical quantized colors for a few scales on this fixture are not
a general statement about strength monotonicity. The baseline native
material validator and scene schema separately imposed a nonnegative
restriction; CPU and WGSL normal mapping only evaluated positive scale.

## Correction

Keep the same scalar field and signed value in parsing, stage material,
SceneDocument, GLB export and Web API. Require finiteness instead of a
nonnegative value, and evaluate the existing tangent-space perturbation
for any nonzero scale in the CPU and WGSL paths. Exactly zero continues
to bypass perturbation. All positive values and the default retain the
same arithmetic and validation. Occlusion retains its existing range;
no texture is rewritten, no new color conversion or normal synthesis
is introduced, and no different behavior for large existing positive
values is claimed.

## Regression commands

```sh
cargo test --locked -p tria --no-default-features --features assets --test r24_signed_normal_scale
cargo test --locked -p tria --no-default-features --lib schema_is_valid_json_and_states_defaults_and_ranges
cargo test --locked -p tria --no-default-features --test cli the_committed_schema_is_current
cargo test --locked --manifest-path crates/tria-wasm/Cargo.toml --features assets --lib signed_normal_scale_can_be_created_and_updated_but_nonfinite_changes_are_atomic
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r24_signed_normal_scale -- --ignored
```

The native test fixture uses explicit NORMAL/TANGENT and constant
center-of-texel UVs, with the RGB [218,220,218]/[37,35,218] pair: both
mapped XY values are exact f32 sign complements. It compares complete
CPU color/depth for −0.5, −1, −2 against positive complementary maps;
verifies that the actual positive original map differs; preserves the
signed scale and original map bytes on GLB export; and checks zero,
negative zero, default, finite native SceneDocument values,
nonfinite rejection and independent occlusion strength validation.
The raw WASM and shared JavaScript SDK tests separately verify signed
create/update/get, positive and zero controls, and transactional rejection
of nonfinite values (including finite JavaScript numbers that overflow
f32). The existing positive every-field witnesses are unchanged.

The adapter-required witness uses a native one-texel linear normal map
with nearest sampling and authored tangent bases of both handednesses
(mirroring V as appropriate). It checks signed/positive equivalence and
zero controls independently on full and forced downlevel tiers, asserts
the actual selected tier, and verifies that the bases genuinely change
the rendered lighting. It is not a substitute for running an actual
adapter.

Review note outside R24 scope: the Web TypeScript alphaCutoff comment
still described a 0–1 range after the separate R17 fully-masked material
repair. That adjacent comment is not changed in this signed-normal
patch.

## Executed verification

Isolated source: production correction `478d01e`, expanded test witness
`1c1f03d`, based on the R22 asset source. Original production files
restored temporarily with the same R24 native facade regressions gave
exit 101: negative glTF import rejected with `Invalid("material texture
scale out of range")`, and signed finite native material creation
rejected at `-f32::MAX`. Zero/default behavior passed (2 red, 1 green).
Restoring the correction gave 3/3 green, including exact CPU color and
depth and signed GLB re-export/reimport.

The separate 192×144 actual CLI fixtures from the original integrated
release were rendered again with the corrected isolated binary:
−0.5, −1 and −2 matched their positive complementary-XY reference
at every one of 27,648 RGBA pixels (maximum channel error 0). The
respective image checksums were `6a3bb4663529b806`,
`55cab8ee552e3305`, and `55cab8ee552e3305`. All nine previously
accepted positive, complementary, default, zero, and absent-normal-map
controls also matched the original release RGBA bytes exactly.
Zero/no-map and default/+1 matched one another exactly.

A real native Vulkan execution on Mesa llvmpipe 25.0.7 (LLVM 19.1.7)
selected both `WebGpuFull` and forced `WebGl2Downlevel`. Both authored
handednesses, each of the three signed scale pairs, and zero/no-map
controls passed exact 81×63 pixel comparisons. This is a software
Vulkan adapter, not a physical or browser GPU. Reverting just the
WGSL condition to the old `> 0` while leaving native signed validation
fixed separately caused 2,867/5,103 differing pixels, maximum channel
error 39, on the first −0.5 versus complementary +0.5 full-tier
witness (exit 101). Restoring the corrected WGSL passed the entire
both-tier/both-handedness witness again.

Scoped tests passed (offline, locked; two build jobs, incremental and
debug info disabled):

| Command scope | Passed |
|---|---:|
| Facade, assets feature: cli, glb_round_trip, r22_flat_normals, r24_signed_normal_scale, v1_assets_motion | 32 |
| No-default scene schema unit and committed-schema CLI equality | 2 |
| tria-assets: gltf, v1_extensions | 24 |
| Native Vulkan adapter-required R24 test | 1 |
| Native tria-wasm raw setter, assets feature | 1 |

Strict `-D warnings` Clippy passed for asset all targets, facade
lib/focused test, render lib, standalone GPU lib/focused test, and
standalone raw WASM host lib/tests. Workspace formatting, focused
standalone GPU/WASM source formatting, JavaScript syntax and diff
checks passed. The isolated older checkout's standalone GPU full
format check reported pre-existing R17 formatting only in unrelated
`scene.rs`/`readback.rs`; those files are not part of R24.

The shared JavaScript regression was added and syntax checked, but
actual JavaScript execution requires the integrated package's next
WASM build. No WASM re-emission or physical/browser GPU verification
was performed in this isolated R24 gate. The source accepts all finite
f32 scalars, preserving existing handling of extreme positive values;
rendering correctness is demonstrated for the ordinary finite values
above, not an additional guarantee about overflow at extreme strengths.
