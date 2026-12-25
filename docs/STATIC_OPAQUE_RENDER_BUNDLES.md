# Bounded static opaque WebGPU render bundles

A private renderer cache can retain a native render bundle for the **exclusive
static, untextured, opaque, unlit color pass**. It does not cache the scene,
geometry contents, transforms, material values, uniforms or frame uploads.
The first successfully submitted eligible frame is encoded directly. A second
identical ordered command stream records and executes a native bundle; subsequent
identical streams execute that same bundle. This reduces repeated command
encoding, not the logical draw count or shader invocation count.

Admission is intentionally conservative: 128–1024 actual batches, WebGPU Full
tier with first-instance support, no environment, shadow pass, selected draws,
other scene draw streams, or optional graph effects. Any incompatible stream
falls back to the existing direct path. A single shared geometry yielding one
batch is below the threshold regardless of instance count. WebGL2/downlevel
never enters this cache.

The signature compares the actual ordered vertex/index buffer handles, index
counts, instance ranges, pipeline variants, bind groups, draw-ID allocation
and graph key. Frame data is uploaded normally; compatible color/transform
values may change without invalidating the command stream. Changed ordering,
handles, graph, retired geometry, explicit cache clearing or backend fault
invalidate reuse. No unbounded signature map: one pending or ready entry,
at most 1024 command records, using fallible capacity reservation. The cache
does not advance on a rejected extent or a failed submission.

## Native test-first evidence

Run the actual focused software/native Vulkan test on the same configured
adapter and extract the raw files into separate directories:

```bash
mkdir -p evidence/baseline evidence/corrected
# Baseline: apply only the cfg(test) instrumentation and test fixture to the
# accepted pre-change source; do not include the product implementation.
TRIA_R54_BUNDLE_EVIDENCE="$PWD/evidence/baseline" \
  cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --lib \
  r54_static_opaque_bundle_actual_reuse_and_fallback -- \
  --ignored --nocapture --test-threads=1 >evidence/baseline-gpu.log 2>&1
echo $? >evidence/baseline-gpu.exit
# Corrected: run the exact same test with the implementation.
TRIA_R54_BUNDLE_EVIDENCE="$PWD/evidence/corrected" \
  cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --lib \
  r54_static_opaque_bundle_actual_reuse_and_fallback -- \
  --ignored --nocapture --test-threads=1 >evidence/corrected-gpu.log 2>&1
echo $? >evidence/corrected-gpu.exit
python3 scripts/verify-r54-static-bundles.py evidence
```

Observed test-first native result on Mesa lavapipe Vulkan (software, Full
1x/4x and forced downlevel 1x): 114 rows across the three lanes. The baseline
intentionally fails the final target assertion (60 eligible rows missing
reuse, 54 fallback controls healthy). Corrected passes all 114. All 114 full
RGBA captures and 114 serialized logical Stats files matched byte-for-byte
between the baseline and corrected renderer; each row also passed the
independent same-backend direct renderer reference. Cold creation, record,
replay identity, color edits, ordering/equal-depth ties, geometry replacement,
resize, cache clear, a controlled fault marker, transparency, selection,
shadow/effect/line fallback, 512/1024-batch streams and cap/threshold/shared
geometry controls are explicitly covered. The controlled marker is not a
claim of actual native device loss.

The proof establishes native command reuse and exact output/statistics in
the tested workload. It is **not** a measured frame-time speedup, browser
hardware benchmark, compatibility with arbitrary custom passes, or a claim
of superiority over another engine. A browser-native observation must
independently bind fresh generated WASM to source and capture actual
`GPURenderBundleEncoder` creation and execution on the configured device.
