# R27 same-scene scoped evidence (restored environment)

Actual commands executed against the restored published R26 source
`05def4d7035620640fe47b5587e93b96335187ab` with a fresh isolated TypeScript
build of its committed WASM modules. The CPU WASM SHA-256 was
`e7ecde0ce0f7604677b2c502f5339ea8c4d335db981c63fb03c961aa597b3fa2`;
GPU WASM `d983a5fd7c371f6a583aa889557a7f362e131e1bb6e4f01984e46588038adb5b`.
Linux x64 / AMD EPYC 9V74, 9 logical CPUs, Node 24.24.0, Chromium
156.0.8078.79. Actual configured WebGPU adapter metadata for the successful
paths: vendor `google`, architecture `swiftshader`, `isFallbackAdapter: true`,
format `rgba8unorm`. Software, shared load, not a hardware performance claim.

| Cubes / submitted triangles | CPU coverage | Actual WebGPU coverage | Mask IoU | Foreground-union RGB MAE | Strict paired status |
|---|---:|---:|---:|---:|---|
| 256 / 3,072 | 17.30% | 17.27% | 0.997664 | 0.457738 | VERIFIED |
| 1,024 / 12,288 | 17.15% | 17.21% | 0.984941 | 2.723405 | VERIFIED |
| 4,096 / 49,152 | 17.18% | 17.21% | 0.965420 | 6.268998 | **FAILED** |

Predeclared gates: coverage 8–25%, each of four palettes ≥10% foreground,
all pixels opaque, all seven analytic probes within two RGB bytes/channel,
all nonblack pixels in one of four palette bins within two bytes/channel;
paired IoU ≥0.97, foreground-union RGB MAE ≤5. No tolerance changed. The
4,096 case passed individual color/coverage/probe gates but failed pairing.
The original 256/4,096 run exits nonzero, deliberately retained as
[`actual-256-4096.json`](actual-256-4096.json). The independent 1,024 control
is [`actual-1024.json`](actual-1024.json); CPU-only two workloads are
[`actual-cpu-256-4096.json`](actual-cpu-256-4096.json). Each contains source,
WASM, compiled TS and harness file hashes as they were **at execution**.
Subsequent source edits add bounded queue/presentation timeouts, preserve
failed capture evidence, set the small default, and label stress failure;
the authored geometry, camera, pixels, and thresholds remain as recorded.
Only the failed receipt stack location is made checkout-relative.
The final default CPU-only rerun is [`actual-final-default-cpu.json`](actual-final-default-cpu.json)
and the wrong archive SHA rejection is [`wrong-archive-hash.log`](wrong-archive-hash.log).
No competing third-party archive was available; Three.js **NOT RUN**.

Actual images are retained next to this note. The failed 4,096 screenshot
SHA-256 is `1e57428e17eeca71da6d304884e810ef15f6bf557025d3b4d95fcea6ba08cdac`.
The initial failure did not record its normalized raw RGBA/timing values, so
no 4,096 GPU timing claim is made. The later runner preserves captured bytes,
metadata and samples before any visual rejection.

### Discrepancy diagnosis (not a general renderer fault claim)

Direct decoded PNG comparison at 4,096: 82,481 CPU foreground pixels,
82,630 GPU foreground pixels, 81,103 common. All common foreground RGB values
match byte-for-byte. CPU-only 1,378 and GPU-only 1,527: all 2,905 discrepant
pixels are on a same-color silhouette boundary (no four-neighbor same-color
interior missing in either mask). For an independent geometric check, project
each authored cube's eight corners using its f32 position/size and camera
fov; find the convex projected hull, then the nearest matching-color hull
segment to each differing pixel center. Every discrepant center matches a
hull, with nearest distance min 0.00001246 px, median 0.023254 px, p95
0.030243 px, max 0.039706 px; 2,902/2,905 ≤1/32 px, all ≤1/16 px.
CPU uses fixed 1<<16 subpixel units; browser adapter's raster precision is not
exposed here. Results are consistent with differing subpixel edge decisions at
tiny cubes, not proof of exact adapter internals. No production rendering
change or weaker pixel gates to hide that stress result.

### Timing scope

Six measured quick passes (after two warm passes) per workload. CPU RGBA and
WebGPU submission / serialized native queue-fence p50 are distinct operations:
256: 30.753 / 16.900 / 971.950 ms; 1,024: 51.281 / 6.150 / 1,039.750 ms.
These software-adapter shared-host quick-control measurements do not support
an FPS, hardware speed, or whole-engine ranking. Full raw timings, maxima and
p95 are in the receipts. The exact CPU SHA-256 is stable across repeated
restored runs: 256 `b96a583b2a98d1feb8978fdb72112a71ee7006b37dd7cb1c00fb94486dfffac3`,
1,024 `bc0023425ef71c79f88c28e0d6c8593f219258ec2721addcff6680b04907d476`,
4,096 `c5a12867f5a14e56e9a7d032d281a6eaf6c3927cec59d2b8ed381c106451e0b7`.
