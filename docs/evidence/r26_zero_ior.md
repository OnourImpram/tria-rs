# R26: preserve the ratified KHR_materials_ior zero sentinel

The ratified Khronos
[KHR_materials_ior extension, Specular-Glossiness Backwards Compatibility Mode](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_ior/README.md#specular-glossiness-backwards-compatibility-mode)
defines zero as the legacy compatibility value, not an ordinary index
below one: the effective IOR is infinite, represented by a sufficiently
large number within rendering precision. The
[extension schema](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_ior/schema/material.KHR_materials_ior.schema.json)
specifies the separate zero or >=1 ranges. This is relevant to assets
converted from legacy specular-glossiness to metallic-roughness plus
the supported specular extension. This is not support for the deprecated
specular-glossiness extension itself.

## Actual baseline

A generated valid GLB has one triangle with POSITION, NORMAL and
COLOR_0, metallic-roughness material and optional extension factors.
Three variants were rendered using a previously emitted idle CLI
(binary SHA-256
`28c2228cff4fe33680b3397d4b670555fa57a5097bb07010f79866feec2982cd`):
ordinary dielectric, specular factor .65 and tint [.4,.75,.9],
and the same specular parameters plus transmission .5. Of 36 fixtures,
all 21 ordinary valid cases (default, 1, 1.5, 2.42, 1e10, 1e20 and
f32MAX) rendered successfully. All six valid +0 and -0 cases were
rejected with `material extension factor out of range`, alongside the
nine invalid controls (-1, .5 and 1e100). Native SceneDocument zero
also failed the existing material validation.

The actual 192×144 reference images for IOR 1e10, 1e20 and f32MAX
are byte-for-byte identical within each of the three configurations:

| Configuration | 1e10 / 1e20 / f32MAX checksum | IOR 1 | Default / 1.5 |
|---|---|---|---|
| Dielectric | 7f847185471a2b64 | 09b305f6e901748c | df585cbf1802563b |
| Tinted specular | 09857be616471ccf | 79aba2128122a233 | 9029c18642e850ed |
| Tinted specular and transmission | cf93e57eb0d876b6 | 06ac14f629f18943 | 5660f66cdcddd8b6 |

In each configuration the very-high-IOR reference differed from IOR 1,
1.5 and 2.42 at all 3,417 visible pixels. The fixture establishes a
nontrivial finite limiting reference, not by substituting the default
or IOR 1. Source review at integrated R25
`5bfc7477b625c1cf49ee2cf3ade19e41ae35bb79` independently confirmed the
rejection at raw glTF factors, native Material validation and canonical
scene schema, and the previous IOR clamp to at least one on rendering paths.

## Scoped correction

Preserve the authored zero as zero through GLB load, stage Material,
native scene JSON, native/JS material authoring, and GLB export. Reject
other finite values below one and nonfinite values. Validate the
parsed/JS f64 domain before conversion to f32, preventing representable
tiny nonzero numbers and numbers just below one from rounding into the
allowed domain. Native f32 validation admits zero or >=1; the scene
schema expresses the two possibilities with `oneOf`. Canonical scene
JSON normalizes signed zero as it did for other numeric fields.

The common renderer helper maps zero to finite IOR 1e10; the
f32 dielectric Fresnel base is then exactly one prior to the existing
specular scaling. The CPU raster, environment refraction and standalone
clustered BRDF helper use that same effective value. Full and downlevel
GPU tiers receive the effective value via the existing packed material
IOR lane; the GPU record width and WGSL formulas are unchanged. Positive
IOR rendering remains unchanged. The legacy numerical value is not
written into authoring formats. Thin-film iridescence IOR keeps its
separate >=1 domain.

This implements the static compatibility sentinel within Tria's current
PBR/IBL/transmission approximation, not new optical physics. The glTF
Asset Object Model animation-pointer/interactivity rule about switching
this mode is not a feature of Tria's supported animation channels;
native authoring setters still allow the user to explicitly choose a
material's IOR before export. No dynamic glTF AOM mode-switch support
is claimed.

## Regression commands

```sh
cargo test --locked -p tria --no-default-features --features assets --test r26_zero_ior
cargo test --locked -p tria --no-default-features --lib schema_is_valid_json_and_states_defaults_and_ranges
cargo test --locked -p tria --no-default-features --test cli the_committed_schema_is_current
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --lib material_pack_uses_large_finite_ior_for_legacy_zero_only
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r26_zero_ior -- --ignored
cargo test --locked --manifest-path crates/tria-wasm/Cargo.toml --features assets --lib legacy_zero_ior_roundtrips_and_invalid_declared_values_are_atomic
```

Native witnesses generate valid tiny GLBs with zero and a high-IOR
reference, compare CPU color/depth with and without IBL, preserve
authored zero and the independent specular/transmission factors across
GLB return, and test the clustered BRDF helper. They reject .5,
negative, tiny nonzero, just-under-one, overflowing and nonfinite
declarations, preserve ordinary finite positive and default controls,
check canonical SceneDocument, and retain thin-film IOR bounds. The
adapter witness asserts actual full and forced downlevel tiers and
compares zero/high/Ior1 with direct and environment lighting. Native
raw WASM and shared JS witnesses verify creation/update/readback and
transactional rejection of disallowed f64 values.

## Executed verification

With the exact R25 source `5bfc747` temporarily restored for the
native production files, the same R26 regressions compiled and
failed with exit 101 in all three intended ways: glTF valid authored
zero rejected; declared 0.999999999 rounded to one and was incorrectly
accepted; the standalone clustered helper used IOR 1 instead of the
high reference (linear RGB [0.11786021,0.06539066,0.02877499] versus
[3.226352,3.1738822,3.1372666]). Restoring the R26 correction gave all
three focused native groups green. The thin-film control validates a
referenced scene material on instantiation, as native scene parsing
can leave unused material validation until instantiation. It was
adjusted test-only to respect that existing behavior.

The corrected isolated CLI actually rendered all six previously
rejected +0/-0 GLB files. All 27,648 RGBA pixels matched their
corresponding 1e10, 1e20 and f32MAX references exactly:

| Configuration | corrected zero checksum |
|---|---|
| Dielectric | 7f847185471a2b64 |
| Tinted specular | 09857be616471ccf |
| Tinted specular and transmission | cf93e57eb0d876b6 |

These checksums match the original idle CLI high-IOR witness.
All nine invalid GLB controls remained rejected; ordinary IOR 1,
default/1.5 and 2.42 remain distinct. A native SceneDocument with
authored zero successfully exported a 15,160-byte GLB whose
`KHR_materials_ior.ior` is exactly zero. The focused native witness
also passes complete source/returned GLB color and depth equivalence
with and without procedural IBL.

A separate real native Vulkan baseline temporarily restored only
the old raw GPU pack while keeping valid zero native material
validation. The first full-tier direct lighting case differed from
the high-IOR reference at 2,867/5,103 pixels (exit 101). Restoring
the effective IOR lane passed the entire actual adapter witness,
asserting both `WebGpuFull` and forced `WebGl2Downlevel` on Mesa
llvmpipe 25.0.7 (LLVM 19.1.7). Exact zero/-0 versus 1e10 RGBA
comparisons passed for all three plain, tinted specular, and
tinted-specular-with-transmission configurations, under both direct
and procedural environment lighting. IOR 1 remains distinct. This is
a native software Vulkan adapter, not browser or physical GPU proof.

Scoped locked/offline gates (2 build jobs, debug info and incremental
disabled) passed:

| Test scope | Passed | Intentional ignores |
|---|---:|---:|
| Facade assets: r26_zero_ior, r25_transmission_coverage, r24_signed_normal_scale, glb_round_trip, r22_flat_normals, v1_assets_motion, scene_roundtrip, cli | 53 | 0 |
| No-default schema unit and canonical CLI | 2 | 0 |
| tria-assets gltf/v1_extensions, gltf_extensions lib | 26 | 0 |
| tria-render lib and integration tests | 194 | 5 timing probes |
| Native Vulkan R26 adapter-required both-tier witness | 1 | 0 |
| GPU packed effective IOR unit | 1 | 0 |

Strict `-D warnings` Clippy passed for the facade lib/focused test,
renderer all targets, asset all targets, and standalone GPU lib/focused
test. Workspace and standalone GPU/WASM source formatting, JS syntax,
schema-only field changes, and whitespace checks passed. The shader
ABI was unchanged and the actual packed unit confirmed the sentinel
is mapped only for rendering.

The raw native WASM and shared JS witnesses were added and syntax/
format checked; their runtime execution remains assigned to the
integrated R26 build. No additional isolated WASM build or browser run
was performed. Source/diagnostic commits: `1f7c3bd`, `ca6cc5d`,
`7916b55`. Evidence files were retained outside source.
