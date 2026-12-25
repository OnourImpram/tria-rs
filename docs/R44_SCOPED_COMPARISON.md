# Measured R43 comparison, displayed in R44

We care about useful results, including results where the mature reference is
faster. The actual hosted [official r188 comparison run 51758503611](https://github.com/OnourImpram/tria-rs/actions/runs/51758503611)
succeeded on commit `01e47decb4f505a3e5c40ff84133adad204ec5b2`. It used the
official released `three@0.188.0` tarball, not the historical development
archive. The original [artifact 17837627222](https://github.com/OnourImpram/tria-rs/actions/runs/51758503611/artifacts/17837627222)
is 210,300 bytes, SHA-256
`d47f3bc707cec16f982485fe5e73a82e4b3184e43c2dd79a28e1b6cad70141dc`.
Its `benchmark/same-scene.json` is SHA-256
`d8ce0e793b08f0ecfec4152b3f484d55485c3177df3762e10572db70bf3b699e`.
Both original command exit codes are zero. The earlier
[rejected first attempt](https://github.com/OnourImpram/tria-rs/actions/runs/51755808820)
remains separate; it did not establish comparative steady timings.

## Same authored cube fields

Actual Linux hosted Chromium 151.0.7922.34, 800×600 physical pixels, one sample,
opaque unlit material/camera/geometry contract, 2 warm-up passes and 2 trials
of 3 measured calls for each workload/route (six samples). The host installed
Mesa lavapipe ICD and used the headed X11 software profile; the **actual
configured devices** in both routes reported Google SwiftShader with
`isFallbackAdapter: true`. Matching surfaced identities do not prove
same physical hardware. The worker had a shared Intel Xeon 6975P-C CPU and four
logical CPUs, without isolation, frequency control or competing-work control.

| Cube field | Engine | JS submission p50 / p95 (ms) | Render-to-native-fence completion p50 / p95 (ms) |
|---:|---|---:|---:|
| 256 (3,072 triangles) | Tria WebGPU | 1.05 / 1.30 | 238.05 / 241.10 |
| 256 (3,072 triangles) | Three.js r188 | 0.80 / 1.20 | **17.80 / 21.30** |
| 1,024 (12,288 triangles) | Tria WebGPU | 2.20 / 2.50 | 357.90 / 362.70 |
| 1,024 (12,288 triangles) | Three.js r188 | 0.90 / 1.80 | **30.90 / 32.60** |

Three.js was faster in both completion workloads on this observed software
profile. Submission measures the synchronous render call, while completion
includes actual native queue completion. Neither is GPU execution time or
interactive FPS. These results do not imply a universal ranking, hardware-GPU
performance, renderer feature parity or comparable scene complexity across the
libraries.

Both browser pairs passed strict pre/post visual, device, physical size, sample
and authored-workload controls. Their paired foreground mask IoU was exactly
1; union RGB mean absolute error was zero in both captures at both sizes.
The shared CPU reference comparisons were IoU 0.997664 / 0.984941 and RGB
MAE 0.457738 / 2.723405 respectively on the two workloads. The Tria CPU rendering
route's timings are a distinct operation (CPU WASM extraction and full RGBA
output in Node), not substituted for GPU timings. Three.js's additional single
fullscreen output triangle is accounted for separately from the authored
3,072/12,288 triangles; verified native draw arguments were one instanced
scene draw plus one output draw. Setup, cold first pass, raw times, image bytes,
adapter details and reference-module verification are in the original receipt
and artifact. See [methodology and invocation](SAME_SCENE.md).

## Independent CPU asset diagnostic

Separately, the pinned official Khronos AlphaBlendModeTest was rendered with
the actual installed R43 Tria package, CPU/WASM only. All 20 predeclared
isolated alpha probes passed: OPAQUE 255/255/255/255, BLEND 29/94/161/226 (maximum
error 1), MASK .25 0/255/255/255, MASK implicit .5 0/0/255/255, MASK .75
0/0/0/255. Both isolated OPAQUE unlit RGB checks equalled
[223,229,71,255]. The full image was rendered under Tria procedural lighting
and ACES, **not** an official Khronos environment or comparison against
another renderer. See the [actual source, license and independent audit](evidence/r43-khronos-alpha-cpu/README.md).
The asset is credited to Ed Mackey, ©2018 Analytical Graphics Inc, CC BY 4.0;
the original raw model is not redistributed in this documentation. This
diagnostic is not Khronos certification or broad glTF conformance.
