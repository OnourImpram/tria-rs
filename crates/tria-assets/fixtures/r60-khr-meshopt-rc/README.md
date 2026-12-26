# R60 KHR_meshopt_compression Release Candidate fixtures

This is a **test-first** proposal on accepted Tria source `59c9bc19f1bd1898a4c299f20fc43dc955b2c288`, tree `d3a1120185ff5517b6a0584a97163df9ec388832`. KHR_meshopt_compression is a **Release Candidate, not a ratified extension**. This fixture directory does not establish support or a renderer fidelity claim; native red/green observations must come from an actual guarded run.

## Independently authored

`authored.json` contains eight original minimal glTF source documents, exact small wire hex, independently reconstructed POSITION/normalized COLOR_0/INDICES, and exact logical byte budgets. The source URI strings intentionally include a literal relative prefix and percent escape. No upstream encoder or Tria decoder generated this material. The tiny v0/v1 streams and plain byte records are independent arithmetic, not a native runtime claim.

## Official CC0 reference sample

KhronosGroup/glTF-Sample-Assets, MeshoptCubeTest, exact source commit [6927e3f720516e33929f0361d564a2c075f4b3d2](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/MeshoptCubeTest). Attribution: Arseny Kapoulkine, 2025. License: [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/legalcode). The original README is preserved verbatim as UPSTREAM_README.md. Original `glTF/MeshoptCubeTest.gltf` and `glTF-Meshopt/MeshoptCubeTest.gltf` are renamed Optional.gltf and Required.gltf respectively; the common identical compressed BIN and 10 images are stored only once. The fallback BIN is the exact independent upstream uncompressed representation. There are no original model archive, screenshot or external executable dependencies. All upstream bytes were independently verified using exact byte lengths, SHA-256 and Git object hashes before writing. Their exact primary paths, commits, and hashes appear in external-pins.json.

The pinned [Khronos RC specification](https://github.com/KhronosGroup/glTF/blob/748284ce8a88a147e7369ac404963d561a80b44f/extensions/2.0/Khronos/KHR_meshopt_compression/README.md) and [Three.js r188 GLTFLoader](https://github.com/mrdoob/three.js/blob/ef8cc6431ec0caea30aa9326dcf5d55d83f77391/examples/jsm/loaders/GLTFLoader.js) are primary source comparison points, not copied implementations. The official sample's fallback is the independent native semantic reference; no Three renderer or physical GPU equality is implied.

The tiny and official lanes are deliberately separable. Preserve any setup or unrelated parser failure; only a complete, exact old-behavior guard qualifies the corresponding lane for correction. No product implementation is contained here.
