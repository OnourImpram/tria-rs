# R18: preserve mathematically constant alpha before mask comparison

This is a correction to CPU interpolation, not a tolerance at the cutoff.
[glTF Alpha Coverage](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#alpha-coverage)
keeps a fragment when alpha is greater than or equal to the cutoff. The
R17 bound already accepted finite nonnegative cutoffs (above 1 masks the
entire draw); this round investigates an ordinary threshold exactly equal
to the interpolated alpha.

## Observed baseline (CPU)

Existing release `check_glb` was given original memory-only single-triangle
GLBs. No root build or write was needed for these probes. The unlit red
triangle positions were `[-1,-1,0], [1,-1,0], [0,1,0]`, with no color stream
or texture in the first test. The executable fit its ordinary perspective
camera at 192 × 144. Cutoff 0.5 covered 2,580 pixels; cutoff 1 covered only
2,097. Authored COLOR_0 RGBA with three alpha-one values gave the same
counts. With either a constant vertex alpha or material factor of 0.5,
cutoff 0.25 covered 2,580, equal cutoff 0.5 covered 2,097, and the next
representable cutoff 0.50000006 incorrectly covered 128. No MSAA or GPU
sampling is involved.

| Source alpha | Lower cutoff coverage | Equal cutoff coverage |
|---|---:|---:|
| Implicit or authored vertex 1 | 2,580 | 2,097 |
| Material factor or constant vertex 0.5 | 2,580 | 2,097 |
| 2×2 PNG all alpha 255, varying UVs | 2,580 | 2,063 |
| 2×2 PNG all alpha 128 (cutoff 128/255) | 2,580 | 1,994 |

A genuine 254/255 texture against cutoff 1 was fully discarded, as expected.
The tilted triangle `[-1,-1,-1], [1,-1,1], [0,1,-0.2]` had 1,223 versus
1,043 covered pixels at lower versus equality cutoff; alpha 0.5 at its
next-up cutoff incorrectly retained 64 pixels.

A separate existing CLI `tria check - --size 192x144 --json` survey controlled
the perspective camera, eye at the origin, target [0,0,-1], near 0.5, far
10, vertical field of view 0.9. Actual full and near/side-clipped triangles
with constant vertex alpha one produced:

| Positions | Cutoff 0.5 | Cutoff 1 |
|---|---:|---:|
| [-.7,-.6,-2], [.7,-.6,-2], [0,.7,-2] | 5,088 | 4,463 |
| [-.7,-.6,-2], [.7,-.6,-1], [0,.7,-1.5] | 9,674 | 8,188 |
| [-.7,-.6,-2], [.7,-.6,-2], [0,.7,-.2] | 10,954 | 8,649 |
| [-2,-.6,-2], [1.9,-.6,-2], [0,.7,-1.5] | 14,744 | 12,066 |

The existing `PixelTriangle` coverage tests and cutoff 0.5 results distinguish
these interior holes from triangle coverage rules or clipping geometry.

## Cause and bounded correction

CPU triangle interpolation computes three independently rounded normalized
perspective weights. Their sum need not equal 1; even the implicit all-white
vertex color can therefore have alpha just below or above 1. Clip edges
also use two independently rounded products and can change a constant
fractional alpha (e.g. 128/255). Ordinary bilinear texture sampling sums
four rounded products and has the same problem for constant texel alpha.

Preserve the alpha exactly when both clipped endpoints have the same alpha,
when all three triangle corners have the same alpha, or when all *contributing*
bilinear taps have the same alpha byte. A zero-weight tap cannot affect
the answer. Leave RGB, UVs, varying-alpha interpolation and the actual
less-than cutoff comparison unchanged. This also preserves exact arbitrary
constant fractional alpha, rather than only repairing the all-one case.
Texture nearest sampling and GPU hardware interpolation are not changed.

## Red tests and reproduction

```sh
cargo test --locked -p tria-render --test r18_exact_alpha
```

With the new tests and unchanged R17 production source, 3 tests failed and
1 genuine-gradient control passed:
- identity-projected no-color triangle: 6,264 covered at lower cutoff versus
  5,454 at equal cutoff 1;
- near-clipped triangle with all texels alpha 128: 10,954 at lower cutoff
  versus 8,235 at equality;
- exact bilinear alpha byte 1 at UV [-0.16129032, -0.51724136] with Repeat
  in sRGB returned 0.0039215684 rather than 0.003921569.
- True varying vertex alpha [0,1,0.5] passed exact expected old coverage
  at cutoffs 0, 0.25, 0.5, 0.75, 1 (9,674/9,066/6,307/1,975/0).

The fixed tests compare complete CPU color and depth against a lower cutoff
and require no coverage at the next representable cutoff above the exact
alpha. They span perspective and clipped projection, omitted/explicit
color, material factors, uniform RGBA textures, wrapping/color spaces,
zero-weight texture taps and strict varying-alpha controls.

The GPU renderer uses hardware interpolation and sampling. This document
makes no claim of GPU equality or cross-backend parity; that requires
independent adapter testing. No epsilon, shader, lighting or generic
raster coverage changes were made.

## Fixed result

All four focused regression tests passed, including the exact old varying
gradient counts, matching every pixel and depth at equality and discarding
every pixel at the next representable cutoff. All 45 nearby render controls
also passed (49 tests total): flat primitives, ordinary alpha masks, local
lights, directional shadows, outline/post, pixel picking, R4 wrapping,
shared texture views and R17 fully masked draws. Strict
`cargo clippy --locked --offline -p tria-render --all-targets -- -D warnings`
and `cargo fmt --all -- --check` passed. This is CPU evidence only.
