# Texture bind-group residency

Changing the pixels of a streaming texture (for example a video or canvas) replaces
its scene `Arc<Texture>`. The renderer uploads a new texture for that Arc and prunes
the old GPU resource once the source Arc is retired. This does not require rebuilding
bind groups that reference only unrelated live textures.

The cache prunes each compound five-texture PBR key by checking all nonzero slots,
and prunes single-texture and custom-shader keys by checking their respective texture.
The zero key is the permanent fallback. This runs before inserting new textures
for the current frame. Keeping the cache's weak reference until pruning prevents
an old address from being recycled early; after pruning, all groups using a retired
address are gone. A replacement may safely reuse that address.

Custom uniform-buffer growth and explicit `clear_cache()` still invalidate the relevant
groups. Resize recreates the transient render targets and global groups but does not
evict resident textures or their independent material groups.

## Native regression

```sh
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --lib residency_tests -- --ignored
```

Requires a usable GPU adapter. Both tests exercise full and forced downlevel tiers:

- Compare actual bind-group handle identity before and after retirement, for every
  PBR slot, the single-texture group, custom groups and zero-key fallbacks.
- Alias a new uploaded GPU texture at a retired key to deterministically cover a
  recycled identity without depending on allocator pointer reuse. Affected groups
  must have new handles while unrelated groups must retain their original handles.
- Read exact left/right target pixels before and after replacing one texture,
  resizing, and retiring that texture, with expected upload and residency counts.

## Browser counterfactual

With the SDK built, the script below uses real WebGPU to draw 64 distinct textured
instances sharing one mesh, 1× MSAA, at 128×128. It observes the browser's actual
`createBindGroup` and `createTexture` calls (delegating to the originals), waits for
GPU work after each frame, and samples the displayed pixels from a screenshot.
The existing [headless Vulkan profile](WEBGPU_LIFECYCLE.md) is required on our
software-rendered Linux environment.

```sh
tsc -p packages/tria-web
node scripts/verify-webgpu-residency.cjs
# To verify the old behavior on a pre-fix WASM package with this test copied into it:
node scripts/verify-webgpu-residency.cjs --baseline
```

The pre-fix [22-frame baseline](evidence/webgpu_texture_residency_baseline.json)
(on Chromium 156.0.8078.79, software GPU) verifies the performance opportunity:
eight updates, each replacing only one 2×2 texture, create 512 five-slot material
groups **and** 512 single-texture groups. Only eight groups of each kind are needed;
the other 1,008 group creations are independent of the changed texture. Removing
one texture recreates 63 groups of each kind. Static and resized frames create no
material groups. The rendered pixels are correct on the old path; this is excess
resource work, not a visual correctness failure.

The optimized gate requires exactly one five-slot and one single-texture group creation
per update, no group creations on retirement alone, and accurate changed, unchanged,
resized and replacement sampled pixels. It also records raw CPU submission times for
context; software-browser timings do not certify hardware speed or FPS.

[Native focused GPU regression results](evidence/native_texture_residency_r7.json).

## Integrated R7 result

The [optimized browser measurement](evidence/webgpu_texture_residency_r7.json),
using the freshly rebuilt integrated R7 WASM (revision and binary hashes
embedded), passes all 22 GPU-fenced frames. Across eight single-texture
updates, material bind-group creations dropped from 1,024 to 16
(**98.4375% fewer**, exactly one PBR plus one single-texture group per update).
Texture retirement creates zero material groups, compared with 126 on the
baseline. Replacement creates exactly two; static frames and resize create
none. Texture uploads remain exactly one for each changed texture.

Every sampled screen coordinate, RGBA value and submitted draw/residency stat
matches the recorded baseline exactly across all 22 frames, including
the removed pixel becoming black, the replacement color appearing, and the
unrelated texture remaining unchanged. This measures resource creation,
not a general hardware frame-rate improvement.
