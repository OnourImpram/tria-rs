# Your first local GLB preview, without a GPU

Start with a known image, then preview a small model of your own. You need
Node.js 22.18 or later, npm, a copy of this repository, and the verified local
Tria Web tarball for that checkout. No browser, Three.js runtime or physical
GPU is required for this import/CPU-render step.

## 1. Obtain the local package

Use the `tria-rs-web-1.0.0.tgz` and `web-package-report.json` pair from the
same verified Tria packed-consumer build, if you already have them. Do not
assume that a same-version package is identical or that the Tria package is
published to a public npm registry.

If you have the repository but not the package, start from a clean checkout
with its verified, committed WebAssembly build binding. The source route uses
Python 3.11+ and pinned TypeScript/npm build dependencies; these dependencies
may need network access. From the repository root:

```sh
python3 scripts/npm_consumer.py --out dist/npm
```

This runs the existing clean-source packed-consumer checks and writes the
tarball and its report in `dist/npm`. If the binding does not verify, follow
the [Web package build instructions](../packages/tria-web/README.md#building)
rather than use stale or manually marked WebAssembly bytes.

Set the following absolute paths (change the tarball/report paths if they
came from a verified build artifact). Check the archive against its paired
report before installing. This is a consistency check, not a signature or
an independent trust guarantee for an arbitrary received archive.

```sh
TRIA_SRC="$(pwd)" # repository root
TRIA_TGZ="$TRIA_SRC/dist/npm/tria-rs-web-1.0.0.tgz"
TRIA_REPORT="$TRIA_SRC/dist/npm/web-package-report.json"
node --input-type=module - "$TRIA_TGZ" "$TRIA_REPORT" <<'CHECK'
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { basename } from "node:path";
const [archive, report] = process.argv.slice(2);
const bytes = readFileSync(archive);
const r = JSON.parse(readFileSync(report, "utf8"));
assert.equal(r.name, "@tria-rs/web");
assert.equal(r.archive, basename(archive));
assert.equal(r.archiveBytes, bytes.length);
assert.equal(r.archiveSha256, createHash("sha256").update(bytes).digest("hex"));
console.log("Verified matching local archive:", r.archiveSha256);
CHECK
```

## 2. Install in an empty consumer and render the known fixture

The installation and preview use only the local package and files; no online
registry is needed. Run from a parent directory where you can create a fresh
consumer (do not reuse an old `node_modules`):

```sh
mkdir tria-local-preview && cd tria-local-preview
npm init -y
npm install --offline --ignore-scripts --no-audit --no-fund "$TRIA_TGZ"
cp "$TRIA_SRC/scripts/three-glb-bridge/bridge-import.mjs" .
cp "$TRIA_SRC/docs/evidence/three-glb-bridge/bridge.glb" .
cp "$TRIA_SRC/scripts/three-glb-bridge/preview-glb.mjs" .
node bridge-import.mjs ./bridge.glb bridge-output
```

Open `bridge-output/bridge.png` (192×144), then read
`bridge-output/witness.json`. The fixed r188 fixture is a named, nested,
unlit blue triangle; the strict verifier checks its transforms, bounds, exact
center color and native pick. See the [original Three.js bridge evidence](THREEJS_GLB_BRIDGE.md)
for provenance. This particular verifier deliberately rejects a different
model. It is not the generic preview.

## 3. Try your own model

Use the separate [local preview script](../scripts/three-glb-bridge/preview-glb.mjs)
for a small, self-contained binary glTF 2.0 file. First use the same known
fixture with this route (the frame composition differs from the strict
bridge). Then substitute your own GLB:

```sh
node preview-glb.mjs ./bridge.glb known-preview
node preview-glb.mjs your-model.glb preview-output
```

Use a new output directory each time. Open `preview-output/preview.png` and
`preview-output/witness.json`. The image is a 192×144 CPU preview with
automatic bounds framing, fixed lighting, a linear tone map and a +Z
starting view. The witness includes the original GLB and compiled WASM
hashes, world bounds, import warnings, available clips (not animation
playback), changed-pixel count, full RGBA hash and PNG hash.

The script uses `@tria-rs/web/gpu` because that entry point includes the GLB
loader and CPU renderer; it does not request a GPU. Keep files local and
use only assets you are authorized to process. It neither fetches resources
nor resolves external files. The 64 MiB input cap is a recipe limit, not a
general decoded-memory bound or completeness claim for glTF features.

| Error | What to do |
|---|---|
| `PACKAGE_SETUP` | Install the matching verified local archive in this fresh consumer. |
| `GLB_READ` | Check the path, permissions and finished export. |
| `GLB_SIZE`, `GLB_FORMAT` | Export a complete smaller binary glTF 2.0 (`.glb`) file. |
| `GLB_IMPORT` | Embed buffers and textures, inspect format and supported extensions; try a small static mesh. |
| `GLB_EMPTY`, `GLB_BLANK` | Export visible geometry; check transparency, materials and its orientation to the camera. |
| `OUTPUT_EXISTS` | Use a different, new directory. Existing files are never overwritten by the generic preview. |
| `OUTPUT_WRITE`, `GLB_RENDER` | Check the writable parent or try a simpler self-contained model. |

A successful image is evidence that this particular import and frame
rendered, not a universal glTF compatibility, Three.js pixel-parity or
hardware performance claim. For more asset workflows, see
[external asset formats](EXTERNAL_ASSET_WORKFLOW.md).
