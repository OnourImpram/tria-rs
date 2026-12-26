# Stable Forward+ XY lookup under camera jitter

Forward+ assigns point and spot lights to a stable, unjittered camera grid.
Rasterization uses the current jittered projection. Looking up a cell directly
from the current fragment pixel can therefore omit a valid light across a
tile boundary. An exposed viewport edge can even reveal a sample outside the
stable grid.

The renderer keeps the existing unjittered cell descriptors and light indices.
For API-consistent jitter on the supported finite affine/canonical perspective
shape, mode 2 evaluates the stable VP's X, Y and W rows at the fragment's world
position. That is the same represented position used for punctual
attenuation. It computes a conservative row-error and ratio interval before
choosing a tile. A potentially nonfinite or near-zero W, out-of-viewport point,
or uncertainty interval touching more than one tile uses the existing
all-punctual-lights loop, without duplicate light evaluation. An uncertain
camera state also uses the all-light mode. With jitter disabled, the original
mode 1 fragment-screen arithmetic remains unchanged.

The public `GlobalsV5` 272-byte layout, custom frame uniform, bind-group
layouts and shader composer modes 0 and 1 are unchanged. Mode 2 appends three
private stable clip rows (48 bytes) to the existing cluster cell data:
six vec2 words carrying exact f32 bits in full storage-buffer profiles; three
raw RGBA32Float texels after the existing packed cell texels in the downlevel
profile. The mode-2-only accessor cannot observe those optional rows in modes
0/1. No new resource binding is required.

This is an XY lookup correctness correction, not a redesign of light spheres,
the existing depth-slice policy, arbitrary projective/scaled camera semantics,
shadows, light attenuation, post-processing, or temporal history. The extra
guard arithmetic and private rows have a cost when jitter and dynamic lights
are active; the conservative all-light fallback can cost more at uncertain
boundaries. No performance or physical-GPU superiority is implied.

## Reproduction

```sh
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml \
  --test r65_cluster_jitter r65_cluster_jitter_analytic -- \
  --exact --nocapture --test-threads=1

mkdir -p /tmp/r65-jitter-raw
TRIA_R65_JITTER_RAW=/tmp/r65-jitter-raw \
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml \
  --test r65_cluster_jitter actual_clustered_jitter_matches_same_vp_all_lights -- \
  --ignored --exact --nocapture --test-threads=1
```

Use a genuine Vulkan software adapter (llvmpipe, with the corresponding
installed Vulkan ICD), not an emulated image or skipped test. The fixture
requires actual Full 1x, Full 4x, and forced downlevel 1x devices. The separately
represented camera is compared against the real all-light branch using the
same physical jittered VP and full receiver coverage. The test asserts every
complete RGBA byte, including exactly one independently illuminated pixel per
case, same-frame repeats, ordinary nonboundary lights, exact jitter reset,
orthographic fallback, and signed/internal/exposed corners and edges. The
original test-only baseline is separate; no tolerance or altered reference
is needed to admit an omission.
