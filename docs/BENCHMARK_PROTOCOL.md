> Record of version 0.3.0-alpha.1. The commands below repeat it. Later measurements are in the [report of version 1.0.0](THREEJS_V1_BENCHMARK_REPORT.md). The current state is in the [README](../README.md) and in the [comparison with three.js](THREEJS_REFERENCE.md).

# Measurements for 0.3.0-alpha.1

The two experiments answer different questions. Times are wall-clock observations on a shared Linux x86-64 execution host. Frequency, process scheduling and competing work were uncontrolled. Retain raw samples and use a dedicated machine before setting regression budgets.

## CPU transform traversal

The [pairing script](../scripts/benchmark.py) checks the SHA-256 of the supplied Three.js archive before loading its core module into Node. Run only on a trusted archive. The Rust path invokes the [release harness](../crates/tria/benches/workloads.rs) without asset features. The reference uses Node v24.24.0 and Three.js 0.187.0, source revision 188dev. Rustc was 1.88.0.

Five process pairs alternate execution order. Within each process, each size gets five warm-up traversals then 15 timed batches. Each batch visits 20,000 nodes in total by repeating the same traversal 200, 20 or 2 times. Divide by repetitions to obtain time per traversal. Take the median within a process, then the median across processes. The table uses microseconds. The brackets contain the range of the five process medians.

| Nodes | Tria visit_world, µs | Three.js updateMatrixWorld and readback of X, µs | Tria cull and extract, µs |
|---:|---:|---:|---:|
| 100 | 4.000 [2.996–4.790] | 11.218 [8.483–20.944] | 26.303 |
| 1,000 | 40.461 [28.853–42.600] | 84.537 [75.003–141.673] | 279.307 |
| 10,000 | 586.355 [416.300–1,003.200] | 3,849.328 [3,107.614–4,350.601] | 9,063.855 |

Both operations use the same grid coordinates and consume the X translation from every node. Tria visits a forest of roots and streams each computed f32 transform into a callback. Three.js has an identity parent, recomputes and stores local and world Number matrices with `updateMatrixWorld(true)`, then iterates the children to consume the translations. This is a comparison of two concrete API paths with different writes, storage types and bookkeeping. The extra Tria column includes culling and frame construction and has no paired Three.js measurement. No renderer, shader or browser work is timed here.

[Tria CSV](evidence/tria.csv) · [Three.js CSV](evidence/three.csv) · [Process medians](evidence/traversal.json)

```sh
python3 scripts/benchmark.py "/path/to/three.js-dev(1).zip" --pairs 5 --output dist/times
```

## Rendering and synchronous readback

The [capture program](../apps/studio/examples/capture.rs) creates a single 641 × 480 frame per scene after loading the assets. It first runs a reference comparison, warms the data caches and captures the higher-resolution images with a different renderer. It measures 15 calls per backend, alternating the order each round. CPU output remains in the framebuffer. The wgpu interval includes submission, synchronization, removal of padded rows and transfer to CPU memory. Each timed submission checks that no additional mesh or texture uploads occurred. The 1× comparisons disable shadows. The 1440 × 1080 gallery captures use 4× MSAA and a 1536-pixel shadow map. Timings exclude event handling, scene assembly, continuous animation and presentation.

| Scene | Submitted triangles | Instances | Indexed color draws | CPU median ms | Vulkan with readback median ms |
|---|---:|---:|---:|---:|---:|
| Atlas | 36,552 | 16 | 16 | 44.309 | 34.802 |
| Material array | 64,400 | 35 | 1 | 45.826 | 46.888 |
| Kinetic blocks | 7,776 | 648 | 1 | 43.401 | 17.035 |

Mesa llvmpipe 25.0.7 with LLVM 19.1.7 executed the Vulkan path in software. Both columns therefore use CPU resources. The material array had a 185.294 ms Vulkan maximum despite a 46.888 ms median. These values do not predict physical GPU performance, interactive FPS or Three.js rendering cost.

[Raw 90 measurements](evidence/frame_samples.csv) · [Adapter, color error and batch counts](evidence/frame_comparison.txt)

```sh
mkdir -p dist/frames
cargo run --release --locked --manifest-path apps/studio/Cargo.toml --example capture -- dist/frames > dist/frame_samples.csv
```

The image error score sums absolute differences across every RGBA byte of the paired images, including background. The denominator is three times the number of CPU depth samples below 1. This custom normalization penalizes missing silhouettes and avoids diluting errors in the background. It is not a perceptual metric. The three gates require an error below 4.0 and over 2,000 covered pixels per scene.
