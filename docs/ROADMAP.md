# Plans

What works today is in the [README](../README.md) and in the [comparison with three.js](THREEJS_REFERENCE.md). There are no dates.

| Gap | What has to exist before it counts as done |
|---|---|
| Real devices | Recorded runs of this version on graphics cards of several makers, on macOS and on phones, with resizing, sleep and a lost device |
| Tier 0 against the CPU | The picture comparisons in `crates/tria-wgpu/tests` run in CI on Vulkan, not only `readback.rs` |
| Refraction | `transmission` that bends what is behind the surface, compared with reference pictures |
| Picking | Lines, points, sprites and GPU skins in their pose |
| Large scenes | Indirect draws or GPU culling, with measurements against the present CPU culling |
| Web package | Joints, mesh colliders, sound, text and HDR environments in JavaScript |
| Security | Fuzzing in CI and a fresh advisory check of all five lockfiles |
| Publication | Owned package names on crates.io and npm, and API checks between versions |

Write a new [decision](decisions) when you change handedness, color spaces, depth, who owns a pose, or the meaning of public handles.
