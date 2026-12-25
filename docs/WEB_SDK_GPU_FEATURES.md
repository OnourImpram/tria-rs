# Pixel picking and sampler browser acceptance

```sh
tsc -p packages/tria-web
node scripts/verify-web-sdk-features.cjs
```

This test uses the real browser canvas on each forced backend. See
[WebGPU lifecycle](WEBGPU_LIFECYCLE.md) for the headless Linux profiles.
It draws two opaque unlit triangles with independent two-texel red/blue
textures and constant UVs. One uses default linear filtering, the other
nearest filtering. After GPU completion, the verifier samples real
screenshots of the canvas.

The [R6 results](evidence/web_sdk_gpu_features_r6.json) from Chromium
156.0.8078.79 agree exactly across software WebGPU and WebGL2:

| UV/update | Default linear RGBA | Nearest RGBA |
| --- | --- | --- |
| 0.4 | 218, 0, 149, 255 | 255, 0, 0, 255 |
| 0.6 | 149, 0, 218, 255 | 0, 0, 255, 255 |
| Replace nearest with 3×1 red/green/blue, UV 0.4 | 218, 0, 149, 255 | 0, 255, 0, 255 |
| 0.5 after replacement | 188, 0, 188, 255 | 0, 255, 0, 255 |

The same test then replaces the scene with a wide red line and a green
sprite. `pickPixel` resolves each source node and expanded triangle
before it is rendered and leaves the engine's frame count unchanged.
The sampled interior pixel is red or green respectively; an exterior
pixel is black and has no geometric pick. This tests the coincidence
of geometric coverage and actual rendered coverage for these cases.
It does not claim that `pickPixel` implements texture-alpha or
post-processing visibility, or that all hardware drivers and browser
versions have been certified.
