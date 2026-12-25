# R22: ignore glTF tangent data beside implicit flat normals

The [published glTF 2.0.1 geometry rules](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#meshes)
require implicit flat normals on triangles that omit NORMAL, and require
provided tangents to be ignored in that case. The published Morph Targets
section also requires ignoring their tangent displacements. This is not a
new tangent generation algorithm, nor a claim about arbitrary normal-map
baking or unsupported vertex semantics.

## Observed baseline

An original triangle uses POSITION and UV0, a one-pixel RGBA normal map
[218,128,218,255] and an asymmetric directional light. On the current
integrated release CLI (`tria render`, 192×144) every variant had the same
0.12358941 visible coverage. The material has a neutral diffuse color,
metallic 0 and roughness 0.8. Only optional normal/tangent attribute data
and the tangent-only morph changed:

| Source variant | Image checksum | Center RGB |
|---|---|---|
| No NORMAL, no TANGENT | 52e66ccd21e00ea6 | [195,196,197] |
| No NORMAL, +X tangent | 52e66ccd21e00ea6 | [195,196,197] |
| No NORMAL, −X tangent | 55cab8ee552e3305 | [112,118,127] |
| No NORMAL, +Y tangent | b5fd6992e86a42d4 | [170,172,175] |
| No NORMAL, +X tangent and weight-one morph towards +Y | b5fd6992e86a42d4 | [170,172,175] |
| Authored NORMAL, −X tangent (genuine positive control) | 55cab8ee552e3305 | [112,118,127] |
| No normal texture, with or without −X tangent | 62bf46e2ea90632c | [182,184,186] |

The no-normal negative-X and tangent-morph cases changed every 3,417
covered RGBA pixels relative to the fallback, by up to 83 and 25 channel
levels respectively. The +X and no-normal-map controls were byte-exact.
Authored normals combined with negative-X tangent intentionally change
the result; that behavior must remain.

An independent mixed-attribute GLB used the actual existing 125-byte
Blender Draco compressed triangle bitstream, removing the NORMAL
declaration and its compression attribute mapping, adding core UV0 and
optional core tangent, and rotating the decoded XZ plane to XY. The same
asymmetric normal texture/light reproduced the exact checksums above:
without tangent/+X 52e66ccd21e00ea6, negative-X 55cab8ee552e3305, with
all 3,417 visible pixels changed. The baseline correctly rejected a
malformed mixed tangent shape, count, truncated view span and NaN;
discarding the decoded tangent must not bypass these checks.

## Narrow correction

Read and validate the declared tangent stream through the existing core
or Draco attribute reader before discarding it when triangle normals
are implicit. Validate tangent morph displacement accessors and that
their base tangent is actually declared, then drop only those offsets
in the flat-normal case. Preserve morph slots, names, default/node
weights and supported position/normal data. This allows the existing
normal-map fallback to use the generated face normal and UVs; it does
not create normal/tangent attributes that were not authored/generated
already, or change the behavior of nontriangle geometry. Authored
normal/tangent streams remain untouched.

## Reproduction

```sh
cargo test --locked -p tria --no-default-features --features assets --test r22_flat_normals
cargo test --locked -p tria-assets --test draco_mixed
```

The facade fixture checks complete color/depth equality for all ignored
tangent orientations and tangent-only morphs, actual preservation of
authored normal/tangent and morph semantics, unchanged point/line
attribute behavior, and rejection of bad accessor shape, count,
component type, span, NaN/Inf and a morph without a declared base tangent.
Re-export must not make a discarded tangent active by pairing it with
the newly generated exported normals. The mixed Draco regression uses
the actual Blender bitstream from the existing repository fixture and
checks decoded geometry/UV equality, absent retained tangent and all
malformed core side-stream controls.

## Fixed verification

On unchanged baseline production, the two new core discard tests and
the new mixed Draco discard test failed. The two authored/invalid core
controls and five existing Draco controls passed. After correction all
four core regressions and six mixed Draco tests passed. The nearby
GLB round-trip, shape authoring, asset motion, mixed morph, animation,
gallery, glTF and extension controls also passed: 67 scoped tests total,
including the no-Draco optional core fallback. Scoped strict Clippy and
rustfmt passed (the no-default Draco-disabled test emits the existing
unused raw extension fields warnings).

The rebuilt native CLI was run again on the exact prior source files.
All implicit-normal +X, −X, +Y, tangent morph, and actual Draco core
tangent variants produced checksum 52e66ccd21e00ea6, with every image
byte equal to their no-tangent reference. The authored-normal controls
(including the tangent morph) were byte-exact to the prior release, as
were the no-normal-map controls. The four malformed mixed Draco cases
still rejected with the same accessor/count/span/finite error categories.
No GPU adapter check or general tangent synthesis claim is made.
