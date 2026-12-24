# Immutable draw IDs and bounded draw-record dirty spans

The draw-ID vertex stream is always the sequential integers 0 through the
draw-record count minus one. This holds for color, shadow, selected and
downlevel first-instance-offset draws. A retained GPU buffer need not rewrite
its initialized prefix every frame. Its high-water count now grows only when
more IDs are needed; shrink and regrowth within that count need no write.
Reallocation, explicit cache clear and a new device reset the initialized count.

The full WebGPU-tier storage path also tracks one exact host byte mirror of the
current draw-record table. It compares whole 160-byte records at the common
prefix and suffix; a change results in **one enclosing dirty-span write**, not
many tiny scattered calls. A byte-exact unchanged frame writes nothing. A
shrinking equal prefix writes nothing, but the newly active suffix on later
growth is conservatively treated as unknown. GPU buffer replacement invalidates
the mirror and writes the full table. Explicit cache clear releases the host
mirror and resets IDs; a restored device starts with a new empty cache.

An additional allocation is not always desirable. The mirror is limited to
the existing allocated buffer size and a **16 MiB host cap** (over 104,000 draw
records). If reservation fails or storage exceeds the cap, forget the mirror
and use the original full write. An undersized GPU allocation is rejected
before any write. The downlevel draw-record data-texture path remains unchanged;
the sequential ID optimization also applies to that tier.

This preserves byte ordering, draw IDs, all material/skin/morph metadata and
shader behavior, even if camera movement changes extraction order. The host
cost is an exact prefix/suffix comparison and a bounded CPU mirror: a
4096-record table holds 655,360 mirrored bytes. On a highly dynamic frame with
changes near both ends the enclosing span can still be almost the full table,
and copying the update into the mirror adds CPU work. No frame-rate improvement
is inferred from byte counts alone.

## Verification

```sh
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --lib draw_upload::tests
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --test draw_uploads -- --ignored
```

The pure tests replay exact GPU memory in a simulator with a single-write
bound, changed/unchanged/empty/shrunk/expanded records, invalidation, cap and
undersized-allocation guards, including 512 seeded mutation cases.
The actual native test compares every frame's entire RGBA target against
a reference whose cache is invalidated before each draw, on full Vulkan
1×, 4× MSAA and forced downlevel. Transform/material changes, ordering,
growth/reallocation, shrink, empty/restore and explicit cache clear are covered.
[Native results and strict Clippy](evidence/native_draw_uploads_r10.json) pass.

```sh
tsc -p packages/tria-web
node scripts/verify-webgpu-draw-uploads.cjs
node scripts/verify-webgpu-draw-uploads.cjs --compare docs/evidence/webgpu_draw_uploads_baseline.json
# On an isolated, already built pre-fix R9 package:
node scripts/verify-webgpu-draw-uploads.cjs --baseline
```

The actual [R9 browser baseline](evidence/webgpu_draw_uploads_baseline.json)
uses a software Vulkan Chromium profile (see [WebGPU lifecycle](WEBGPU_LIFECYCLE.md)).
It observes real writes, reconstructs both active GPU buffer byte tables from
the writes, verifies sequential ID values, fences each frame, and checks
complete raw RGBA screenshot hashes at fourteen phase endpoints.

Across 23 baseline frames, the 4,096-instance steady draw ID stream repeatedly
writes 16,384 identical bytes, while the draw-record stream writes 655,360 bytes.
Five warmed static/material-only frames have **zero changed draw-record bytes**.
Thirty-two contiguous edits require only 160,800–168,160 bytes in a single
enclosing span; scattered edits have a much larger span, around 572 KB.
Camera-driven order changes may affect nearly the entire table, as measured,
so the optimization does not assume camera-only updates leave records fixed.
Growth to 5,000/5,200/6,600 draws tests both retained and new GPU allocations;
empty/restore and deliberate real-device loss/renewal are also included.

| Actual baseline stream | Baseline upload bytes | Optimized gate expected bytes |
| --- | ---: | ---: |
| Sequential IDs | 390,340 | 69,184 |
| Full-tier draw records | 15,613,600 | 10,358,400 |

These are observed before counts and predeclared target after counts, not an
optimized browser performance claim prior to the regenerated R10 WASM gate.

### Actual regenerated R10 pre-portability browser gate

[23 fenced frames](evidence/webgpu_draw_uploads_r10_pre_ios_fix.json) of Chromium
156.0.8078.79 software Vulkan WebGPU against exact generated revision `cb7c317`
matched the predeclared upload counts above. Every active draw ID and draw
record byte-table hash, draw statistic, and all fourteen complete raw RGBA
screenshot hashes matched R9, including actual destruction and renewal of the
WebGPU device. ID uploads fell **82.276%** and draw-record uploads **33.658%**.
This run predates a separate iOS material-key feature-unification portability
fix; a subsequent regenerated artifact must pass the same gate. These are
measured byte reductions, not a claim of physical GPU frame-rate improvement.

### Final regenerated R10 browser gate

The [final portability-fixed artifact](evidence/webgpu_draw_uploads_r10.json),
revision `b2c810e`, repeated all 23 fenced frames with the same expected totals.
Every active byte hash, draw statistic, full screenshot hash, upload offset,
length, buffer capacity and dirty-span plan also exactly matched the earlier
R10 run, providing a bit-preserving control for the material-key portability
fix. The measured reductions above are thus verified on the final generated
R10 binary, which includes the fix for the iOS bytemuck build error.
