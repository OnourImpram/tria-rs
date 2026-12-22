> Record from the time of version 0.3.0-alpha.1, against three.js 0.187.0. The commands below repeat it. A later comparison is in the [report of version 1.0.0](THREEJS_V1_BENCHMARK_REPORT.md). The current state is in the [README](../README.md) and in the [comparison with three.js](THREEJS_REFERENCE.md).

# Numerical comparison against the supplied Three.js snapshot

This test exercises the same generated inputs through two independent implementations. Tria uses its public Rust APIs. Node loads the core module from the supplied archive, package `0.187.0`, runtime revision `188dev`. The test checks the SHA-256 of the entire archive before reading the module into a temporary directory. No Three.js runtime is linked into the framework.

## Results

| Input seed | Input rows | Compared output groups | Scalar comparisons | Failed groups | Largest absolute difference |
|---|---:|---:|---:|---:|---:|
| [0x54524941](evidence/differential.json) | 1,024 | 15,360 | 136,192 | 0 | 1.195 × 10⁻⁵ or less |
| [473021](evidence/differential_secondary.json) | 4,096 | 61,440 | 544,768 | 0 | 1.205 × 10⁻⁵ or less |

Each row generates 15 output groups. A matrix counts as one group and contributes 16 component comparisons. A ray miss contributes a hit/miss decision and zero scalar comparisons. Across the first seed, each ray query yielded 512 hits and 512 misses. The reports record maximum errors per group, the zero-based case with the largest fraction of tolerance, input and archive hashes, and tool versions.

## Reproduce

Use the audited ZIP from [the source inventory](THREEJS_SOURCE_AUDIT.md), Python 3.10 or newer, Node.js with ES modules and the workspace Rust toolchain. The Rust subprocess uses Cargo's offline and locked modes. Populate the workspace cache first if needed.

```sh
cargo fetch --locked
python3 scripts/differential.py "/path/to/three.js-dev(1).zip" \
  --report docs/evidence/differential.json
python3 scripts/differential.py "/path/to/three.js-dev(1).zip" \
  --seed 473021 --samples 4096 --report docs/evidence/differential_secondary.json
```

The driver exits unsuccessfully on a mismatched archive, invalid probe output, missing hit/miss coverage, or any failed comparison. It writes up to three mismatch examples per failed group.

## What was checked

- Local and parent-composed transforms, inverse world matrices, transformed points and inverse-transpose normals. The generator uses two levels, arbitrary axis-angle rotations, independent signed scales with magnitudes from 0.5 to 2.5, and translations from −8 to 8 per axis.
- A Y-up view, perspective and asymmetric orthographic projections, and perspective projection multiplied by view. Both implementations use WebGPU's zero-to-one depth convention. The generator samples a vertical field of view from 0.45 to 1.85 radians, near distances from 0.2 to 1.5 and far distances from 20 to 250.
- Near-plane origins and unit directions in both cameras. The reference unprojects the same NDC point at depth 0 and 0.5. The Tria probe calls each camera's ray constructor.
- Double-sided ray/triangle and ray/box intersections. Inputs cover varying depth axes and approach signs, parallel and backward rays, oblique triangles, origins inside boxes, and cases that hit only one primitive. For an origin inside the box, the comparison uses the exit point.

The generator quantizes every input to binary32 before sending the same decimal stream to both probes. Node computes with JavaScript numbers. Python recovers the exact binary32 value from each Rust output decimal before computing its error. A component passes when

```text
abs(tria - reference) <= 0.00005 + 0.00001 * abs(reference)
```

Hit/miss decisions require exact agreement. The threshold is a regression criterion for this input range. It gives no error guarantee for arbitrary scenes, especially extremely ill-conditioned transforms. These probes do not cover pixels, animation, resource behavior, performance or full API equivalence.

## Test sources

- [Input generation and comparison](../scripts/differential.py)
- [Three.js reference probe](../scripts/differential-reference.mjs)
- [Tria public API probe](../crates/tria-camera/examples/differential.rs)
- [Adversarial math cases](../crates/tria-math/tests/numerics.rs)
- [BVH and geometry cases](../crates/tria-geometry/tests/spatial.rs)
