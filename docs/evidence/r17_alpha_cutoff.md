# R17: legal fully masked glTF geometry

The [glTF 2.0 material schema](https://github.com/KhronosGroup/glTF/blob/main/specification/2.0/schema/material.schema.json)
sets the minimum alpha cutoff to zero and has no maximum. The
[Alpha Coverage specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#alpha-coverage)
explains that a cutoff greater than one makes the material fully transparent. It
does not invalidate other primitives or require deleting the author's mesh.

## Observed baseline

The R11 integrated release executables `inspect_asset` and `check_glb` were
invoked with an original in-memory GLB built from two separated triangles. One
primitive was opaque, the other MASK with fully opaque base color. The raw source
was 892 bytes at integer or three-character decimal cutoff, 896 at 1.001.

| Cutoff | Asset inspector | Stage renderer |
|---|---|---|
| −0.1 | invalid material factor | same invalid source |
| 0, 0.5 | 2 triangles, 0 warnings | 1,990 covered pixels each |
| 1 | 2 triangles, 0 warnings | 1,747 covered pixels |
| 1.001, 2 | 2 triangles, 0 warnings | entire valid scene rejected: `InvalidMaterial`, field `alpha_cutoff`, expected a number from 0 to 1 |

The equality-at-one coverage observation is a separate interpolation precision
issue in the baseline renderer, not changed or claimed fixed here.

The root cause was a narrower native material range than the source format.
The scene JSON schema also incorrectly imposed an upper bound of one. Neither
format requires clamping or changing the authored cutoff.

## Correction and regression cases

The native range is now finite/nonnegative, and JSON schema agrees. Values
above one are explicitly whole-draw masked before CPU/GPU raster, shadow and
outline work. This avoids a threshold comparison affected by interpolation
roundoff, including at the next representable float above one. The guard also
covers native thin lines and points without changing their existing ordinary
per-fragment alpha-mask boundary. Authored scene data, snapshots, exact GLB
cutoffs and geometry-only picking are retained. Existing thresholds at or below
one are unchanged.

The focused facade tests generate an independent synthetic GLB with an unlit
green peer and red MASK primitive. The native test uses intentionally adjacent
floating-point cutoffs, verifies every pixel and depth against the visible-only
reference, and checks all primitive topologies, outline and shadow bounds.
The local-light test uses a real spot-light blocker with an open-floor reference
and a 0.5 cutoff shadow-producing control. GPU preparation tests compare the
authored-but-masked case to visible-only draw records. The adapter-required
readback test compares actual RGBA and submitted draw/shadow statistics.

Reproduction commands:

```sh
cargo test --locked -p tria --no-default-features --features assets --test r17_alpha_cutoff
cargo test --locked -p tria-render --test r17_alpha_cutoff --test local_lights --test frame_invariants
cargo test --locked -p tria --no-default-features --test cli the_committed_schema_is_current
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --lib fully_masked_draws_make_no_gpu_records
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test readback fully_masked_draws_leave_gpu -- --ignored
```

The GPU tests require a separate compiled GPU gate; source tests and adapter
readback evidence must not be treated as equivalent. No changes to shaders,
morph animation, compressed texture policy, geometric picking or native alpha
interpolation are made in this round.

## Native verification

On the isolated R17 branch, the 18 scoped render tests (6 frame invariants,
10 local-light tests and 2 new cutoff tests), 3 focused facade tests, 9 GLB
round-trip tests and 11 CLI tests passed. The no-default-feature schema unit
and canonical CLI schema equality checks also passed. The largest finite
`f32` cutoff and the nearest representable value above one survived exact GLB
and SceneDocument round trips. Negative/nonfinite controls fail at the
appropriate material/stage boundary; structural SceneDocument JSON parsing
continues to check representation separately from material validation.
Strict scoped Clippy and rustfmt checks passed. GPU preparation/readback
regressions are supplied for integration verification, not claimed as run here.
