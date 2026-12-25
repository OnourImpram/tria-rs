# Export a Three.js GLB and inspect it headlessly with Tria.rs

This small asset-interchange exercise uses a known Three.js release to export
one named blue triangle with a nested transform, then uses an exact installed
Tria tarball to load it, render a CPU PNG and pick the triangle. It is not a
live scene-graph bridge, API replacement, performance benchmark, renderer
pixel-parity claim, or proof of support for all glTF extensions.

**Verification state:** the [actual hosted bridge receipt](evidence/three-glb-bridge/README.md)
passed all checks with official Three.js r188 and the independently verified
fresh R28 npm tarball. The single procedural GLB fixture loaded with its
name, transforms, unlit material and bounds intact, produced a blue CPU
render and an exact triangle pick. The saved GLB, PNG and report are evidence
of this one scoped interchange test, not general compatibility or speed.

## Provenance and dependency boundary

The reference is official **Three.js r188 / `three@0.188.0`**, not the older
user-provided 188dev archive used in separate historical workloads.
The official [GLTFExporter documentation](https://threejs.org/docs/pages/GLTFExporter.html)
describes the addon import and binary-export options. The exact
[r188 release](https://github.com/mrdoob/three.js/releases/tag/r188),
[pinned source manifest](https://github.com/mrdoob/three.js/blob/ef8cc6431ec0caea30aa9326dcf5d55d83f77391/package.json)
and [pinned exporter](https://github.com/mrdoob/three.js/blob/ef8cc6431ec0caea30aa9326dcf5d55d83f77391/examples/jsm/exporters/GLTFExporter.js)
were reviewed. The browser GLB writer uses `FileReader`. Ordinary Node 24
has no `FileReader` by default, so the exporter leg runs in a real browser
with no renderer; the actual installed Tria CPU engine runs in Node.

The following release metadata was read from the [official npm registry](https://registry.npmjs.org/three/0.188.0)
and the official GitHub APIs on 24 December 2026. The pin is also encoded in
[`three-pin.mjs`](../scripts/three-glb-bridge/three-pin.mjs).

| Identity | Pin |
|---|---|
| npm package | `three@0.188.0`, MIT |
| Official tarball URL | `https://registry.npmjs.org/three/-/three-0.188.0.tgz` |
| npm `dist.integrity` | `sha512-GaivmqgAanchd5Jcw3qV2BY6HwWjkJsYDIuG7MHFNAiVFqrJJjgUtZR+wfCNNIfoWb7pFGcI5nywzfeyvCamYg==` |
| npm `dist.shasum` | `879daea3c8c4236dc03ad440dc9cb06702d70b43` |
| [Git tag object](https://api.github.com/repos/mrdoob/three.js/git/ref/tags/r188) | `8fdbde6ae66652f1fe0f5017cb3bf19cf41b1c33` |
| [Git commit](https://api.github.com/repos/mrdoob/three.js/git/commits/ef8cc6431ec0caea30aa9326dcf5d55d83f77391) | `ef8cc6431ec0caea30aa9326dcf5d55d83f77391` |
| Git tree | `82d33590963df3224ce385ce28723865158a741f` |
| [Exporter Git blob](https://api.github.com/repos/mrdoob/three.js/contents/examples/jsm/exporters/GLTFExporter.js?ref=ef8cc6431ec0caea30aa9326dcf5d55d83f77391) | `0e39f51964593a4cc9e7a708b52c4a44cc02fc54`, 93,934 bytes |

The source pin and npm tarball integrity are different kinds of identifiers.
The runner first validates SHA-512 integrity and SHA-1 of the exact local
Three.js tarball, then checks the actual installed exporter Git blob and
length. It does not assume a GitHub auto-generated archive has a fixed
npm checksum. If a check fails, the run fails; it never loads a substitute
version or a synthetic replacement for Three.js output.

Tria's npm tarball must be from an actual fresh-bound packed-consumer run
and paired with that run's `web-package-report.json`, not an arbitrary
same-version archive. The runner checks the archive hash, byte count,
identity, previous packed CPU/ribbon witness presence, installed package
version and fresh WASM binding/output hashes. This receipt is not a signed
attestation; use the verified release/hosted evidence supplied by the
project. No public npm registry availability for `@tria-rs/web` is assumed.

## Import the existing verified fixture offline

The Tria landing's **Three.js GLB interchange lesson** offers three explicit
same-site downloads: the original 1,228-byte `bridge.glb`, the exact
`bridge-import.mjs` verifier and the repository MIT license. The GLB was
exported in the historical hosted run described above; it is not a
newly synthesized approximation or arbitrary uploaded model.

With an available verified local Tria tarball already installed in a fresh
Node consumer, keep all three files together and run:

```sh
node bridge-import.mjs ./bridge.glb bridge-output
```

Open `bridge-output/bridge.png` and read `bridge-output/witness.json`.
The verifier checks the exact source fixture semantics and native CPU
image/picking result. It uses no Three.js runtime, external asset or GPU
device; this is the import leg only. The site does not load or execute the
downloads. The full original exporter leg, including the official pinned
Three.js dependency, remains the separate reproducible procedure below.

The procedural fixture and verifier are distributed under the accompanying
root MIT license (copyright 2026 Tria.rs Contributors). The exporter used
the official separate MIT-licensed Three.js package; no third-party model
art or vendored Three.js library is included in the downloads.

## Run the actual bridge

Prerequisites: Node 24 (the project tests also use Node 22.18+), npm, and
an existing Playwright installation with Chromium available. There is no
Rust/TypeScript build in this bridge runner. It deliberately does not
install a browser or fetch arbitrary dependencies. If a dependency or
verified tarball is unavailable, the bridge is not run.

Only once the official dependency retrieval is approved, download the
pinned Three.js package explicitly. This is the only new package retrieval
required for the bridge (the Tria package comes from its own actual release
gate; Playwright/Chromium must already be installed by the test environment):

```sh
mkdir -p dist/bridge-input
curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' \
  https://registry.npmjs.org/three/-/three-0.188.0.tgz \
  -o dist/bridge-input/three-0.188.0.tgz
```

Use the exact freshly verified locally available Tria tarball and consumer
report, e.g. the actual outputs of `python3 scripts/npm_consumer.py --out dist/npm`.
From the repository root:

```sh
node --test scripts/test_three_glb_bridge.mjs
node scripts/three-glb-bridge.mjs \
  --three dist/bridge-input/three-0.188.0.tgz \
  --tria dist/npm/tria-rs-web-1.0.0.tgz \
  --tria-report dist/npm/web-package-report.json \
  --out dist/three-glb-bridge
```

The output directory must be empty. The runner verifies both package archives
before installation, copies their verified bytes into a new temporary
consumer and invokes `npm install --offline --ignore-scripts` with only the
local archives. It serves only the original example and the official
installed Three.js JavaScript files on `127.0.0.1`, uses Chromium with no
graphics renderer, blocks page requests outside that loopback origin (and
fails if any are attempted), disables browser background networking and
service workers, and loads the official exporter via the real package import
map. For a hosted strict egress sandbox, permit loopback only while running
this command; browser-level request routing by itself is not an OS-level
network firewall. npm cannot use the online registry in the run. No npm
publication or namespace access is performed.

The browser exports the actual ArrayBuffer, records source bounds, byte
length and SHA-256. The exact bytes are saved as `bridge.glb`, not rewritten
or reconstructed. In the same disposable consumer, the actual installed
Tria SDK imports it and writes `bridge.png` and `witness.json`; neither
a Three.js renderer nor a Tria GPU object is initialized. `report.json`
records npm identity/hashes, installed exporter provenance, browser version,
loopback requests, scripts' SHA-256, actual exported GLB receipt and CPU
witness. `offline-install.log` and `tria-import.log` retain actual evidence.
A failed stage writes `failure.json`, never a success report; the process
exits unsuccessfully. Temporary consumer resources are removed afterward.

For manual inspection the same original
[`bridge-export.html`](../scripts/three-glb-bridge/bridge-export.html) and
[`export-bridge.mjs`](../scripts/three-glb-bridge/export-bridge.mjs) can be
copied into a verified installed consumer and served on localhost. Click
Prepare then Save to obtain the same procedural GLB. Run
[`bridge-import.mjs`](../scripts/three-glb-bridge/bridge-import.mjs) in that
consumer with its path; it uses the public Tria SDK import. The hosted runner
uses the same exporter and verifier rather than inventing browser output.

## What is asserted

- Official source fixture: one indexed CCW triangle with the local positions
  `[-1,-.75,0]`, `[1,-.75,0]`, `[0,.75,0]`; the named parent and child each
  have non-identity local translations. Source and GLB assert the hierarchy,
  precise vertex bounds, 3 position/index samples, and no external images.
- GLB 2.0 JSON/BIN header lengths, actual Three.js r188 generator, embedded
  buffer and the [ratified Khronos unlit extension](https://raw.githubusercontent.com/KhronosGroup/glTF/main/extensions/2.0/Khronos/KHR_materials_unlit/README.md)
  with the blue material factor. The exporter metadata is not itself a
  signature; the pinned package, actual code and recorded GLB SHA identify
  the run.
- Tria must import without warnings, preserve parent `[.25,.25,0]`, child
  `[.5,0,0]`, bounds `[-.5,-.75,0]` to `[1.5,.75,0]`, named material,
  `unlit=true`, and the linear `[0,0,1,1]` factor.
- Fixed CPU 192×144 camera looks toward `[.5,0,0]` from `[.5,0,4]`.
  The center `(96,72)` must have the expected `[0,0,255,255]` RGBA and be a
  geometric hit on `BridgeTriangle`, triangle 0. Real changed pixels,
  GLB SHA, PNG SHA, and raw-framebuffer SHA are recorded rather than assumed.
- The negative controls use tiny invalid archives/source files to show that
  an incorrect exact package pin or installed source blob is rejected before
  Three.js execution. They require no package, browser or compiler.

No third-party model art is included, and no full Three.js/glTF support or
speed comparison follows from this narrow test. The official Three.js code
is used from its separately installed MIT-licensed npm package, not vendored.
