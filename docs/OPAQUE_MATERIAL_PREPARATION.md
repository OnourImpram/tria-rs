# Opaque material row preparation

This optimization reduces CPU material packing and canonical-row lookup work
for repeated immutable materials in ordinary opaque triangle batches. It
does not add a renderer feature, change material appearance, change the GPU
material ABI, change batch keys, or split or reorder a batch.

## Scope and invariants

- The original canonical key remains the exact 60 packed 32-bit material
  words and the five ordered texture binding identities. Distinct allocations
  with the same packed bits and bindings still share a row; distinct bindings,
  receive-shadow overrides and signed-zero packed bits do not incorrectly
  alias. Canonical indices retain their first encounter in the original
  flattened draw order.
- Visible standard opaque triangle records carry their immutable source
  `Draw` reference until that flattening step instead of carrying a copy
  of the entire 240-byte packed material for every instance. An outlined
  draw's already packed selection record is reused on a color-row miss.
- The frame-local shortcut holds at most 16 keys and probes at most four
  slots per lookup. Its key checks the exact live material source allocation,
  receive-shadow flag and ordered texture identities. A collision or a full
  probe range always falls back to the canonical key. A frame never retains
  a source-pointer result from an earlier frame. The cache is not used for
  frames with fewer than 32 visible draws, and after 32 initial opaque
  lookups with no source reuse it is disabled for that frame. This conservative
  heuristic can miss later sharing opportunities but cannot change output.
- Transparent, custom, raw line/point, styled-flat, selected and shadow-caster
  draw records retain their existing order and canonical material semantics.
  The original R44 opaque-unlit and R46 static eligibility conditions use
  the same authored draw tests and exact packed material/pose fields.
  There is no new shader, bind group, storage layout or GPU resource.

## Verification

The native test-first hierarchy follows the original matched R45 dynamic
workload's one indexed L-shaped glyph (8 vertices, 12 indices), four authored
opaque unlit colors, 16 leaves per moving parent, four quarter-turn/translation
phases and perspective camera. Both CPU preparation tiers validate exact full
packed row and draw-record bytes, first-seen canonical row IDs, instance and
triangle counts, one batch, and the existing R44/R46 eligibility flags.
The 256- and 1024-leaf original test-only baseline executed all 16 rows:
respectively 256 and 1024 material packs and canonical lookups, four actual
material rows, and all exact content controls. It intentionally failed the
new operation-count guard. On the corrected source all 16 execute with
four packs and four canonical lookups. Fourteen distinct allocation, distinct
value, mixed authored material/receive/texture/selection, reversed order,
tiny, edited resource and retained prior snapshot controls remain exact.
The deliberate five-source cache collision performs 36 packs across 160 uses
and five canonical rows, with only four cached keys; a no-reuse trial disables
after 32 misses. This is an operation-count proof, not a time estimate.

Actual native Vulkan software rendering on llvmpipe Mesa 25.0.7 exercised
both full 1x/4x and the forced downlevel 1x path. Across 12 dynamic 1024-leaf
phase/mode rows the renderer reported one color draw, 4096 triangles, one
resident mesh, no resident textures and no warm geometry/texture uploads.
Four material packs/lookups remained exact. The same current source with the
memo disabled performed 1024 packs/lookups per frame. The complete same-mode
RGBA buffers agree byte-for-byte between enabled, disabled and repeated
renders, with nonempty authored palette coverage. Three mixed material
renders preserve complete same-device RGBA, and six strict depth/first-wins
tie controls preserve both the complete image and independently expected
red/green center after reversing equal-depth draw order. The forced-disabled
comparison disables only the memo on the current prepared-record architecture;
it is not a claim that every intermediate representation is the old source.

The scoped retained gate also passed all 50 ordinary GPU-crate library
tests, all 21 previous ignored native software Vulkan library tests, 38
actual native Vulkan integration tests in 13 binaries, and all 10 shader
tests (24 Tier1 ES300 entry validations). The prior R44 57-case,
material-table 18-step, R45 105-row and R46 33-row exact-image controls
remain green. All-target/all-feature strict Clippy and rustfmt passed.

Run the native operation and actual adapter gates:

```sh
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --lib r47_material_memo_ -- --nocapture
# With a real Vulkan CPU adapter explicitly selected, e.g. a local lavapipe ICD:
WGPU_BACKEND=vulkan cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml \
  --lib r47_material_memo_ -- --ignored --nocapture --test-threads=1
```

## Performance scope

The motivation came from the matched R45 dynamic browser report: the
1024-leaf Tria workload already issued one indexed scene draw, compared with
64 instanced scene draws for the official Three.js r188 workload. On that
specific software WebGPU host, Tria's median recorded submit interval was
1.70 ms versus 0.90 ms, and median submit-to-fence was 21.25 ms versus
20.05 ms. Those are host-side intervals, not isolated GPU execution times.

A separate native release timing fixture measured the complete
`Prepared::new` call and destruction of its result, using the exact R47
source with a test-only memo-disable switch. Both routes use the current
compact opaque-record representation. Four prebuilt Frame snapshots per
workload and preparation tier were checked for exact packed material and
draw records, batches and Stats before timing.

The test ran twice as fresh processes of the same Rust 1.101.0 release
executable, pinned to logical CPU 3 of an AMD EPYC 9V74 cloud host. Each
workload/tier used 24 alternating ABBA/BAAB blocks, 48 samples per route
averaging 12–128 calls each (all four phases equally), after warmup.
The 112 control rows and 2,688 timed samples passed the independent
raw-log parser. Counter writes were disabled during both timed routes;
the test-only branch checks remain.

Descriptive medians in microseconds per call (canonical -> memo):

| Shared material workload | Process 1 | Process 2 |
|---|---:|---:|
| 1024 leaves, full preparation | 318.731 -> 230.460 | 317.481 -> 232.076 |
| 1024 leaves, downlevel preparation | 317.417 -> 230.717 | 319.230 -> 232.386 |

For these 1024-leaf workloads the median ratios were 1.368–1.383x;
memo was faster in 23–24 of 24 paired block means. The full-tier p95
of *batch averages*, not individual call latencies, was
399.502 -> 296.573 us and 336.243 -> 248.805 us. The 256-leaf shared
and mixed workloads measured 1.356–1.364x and 1.201–1.206x respectively
across both preparation flags and processes. For 1024 distinct source
allocations the median ratio range was 0.9931–1.0027x, not a meaningful
speedup; tiny and empty controls were also at the timing noise scale.

See the [extracted public evidence and reproduction fixture](evidence/r47-prepared-release/README.md),
including [exact control rows](evidence/r47-prepared-release/control-rows.csv),
[encoded test-only patch](evidence/r47-prepared-release/test-only.patch.b64),
[timing samples](evidence/r47-prepared-release/timing-samples.csv), and
[independently reproduced summary](evidence/r47-prepared-release/summary.json).
These are a public numeric extraction of the verified original markers, not
the byte-identical raw archive.

The separate timing-only patch (SHA-256
bfe2059e9eabff7680e57b51237c6910f2cd4b0ba4631eabcca7fc6d714b62eb)
and exact raw logs are in the scoped evidence ZIP (SHA-256
7722388169d6764b8fe50b82b68484ac798e986efa449251adb9702793073d9b).
To reproduce, use the linked README's portable Python step to decode and
verify the original patch bytes, apply that test-only patch to a checkout
matching frozen R47 tree ae975554e7b6394892f81ad88edcb13ea3ecc26d,
and run:

```sh
cargo test --locked --release --manifest-path crates/tria-wgpu/Cargo.toml \
  --lib r47_material_memo_prepared_paired_timing -- --ignored --nocapture --test-threads=1
```

These measurements isolate the memo in current R47, not the full change
from R46. They exclude Stage extraction, rendering, GPU work, submission
and fence waits; the cloud host is not a controlled physical-GPU benchmark.
No browser FPS, complete submit interval or general competitor speedup is
established. A paired published browser comparison must independently bind
the exact built versions and same host/device/profile/scene before
attributing a measured submit improvement to R47.
