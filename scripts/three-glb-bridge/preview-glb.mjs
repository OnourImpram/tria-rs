// Local CPU preview of one self-contained binary glTF 2.0 file.
// Separate from the strict, fixture-specific Three.js bridge verifier.
import { createHash } from "node:crypto";
import { closeSync, fstatSync, lstatSync, mkdirSync, openSync, readFileSync, readSync, rmdirSync, statSync, unlinkSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { TextDecoder } from "node:util";

const VIEW = [192, 144];
const MAX_BYTES = 64 * 1024 * 1024;
const SHA = bytes => createHash("sha256").update(bytes).digest("hex");
const pair = bytes => ({ bytes: bytes.length, sha256: SHA(bytes) });
class PreviewError extends Error {
  constructor(code, message) { super(message); this.code = code; }
}
const fail = (code, message) => { throw new PreviewError(code, message); };
const details = err => String(err instanceof Error ? err.message : err);

function requireNewOutput(out) {
  try {
    lstatSync(out);
  } catch (err) {
    if (err.code === "ENOENT") return;
    fail("OUTPUT_WRITE", "Cannot inspect the output path. Choose a writable parent directory. " + details(err));
  }
  fail("OUTPUT_EXISTS", "The output path already exists. Choose a new directory; nothing was overwritten.");
}

// Check the regular file and size before allocating. Read only the exact-size
// snapshot plus one extra byte; a file that changes length is not accepted.
function readGlb(file) {
  let fd;
  try {
    const before = statSync(file);
    if (!before.isFile()) fail("GLB_READ", "Choose a regular local file, not a directory or stream.");
    if (before.size > MAX_BYTES) fail("GLB_SIZE", "This preview accepts up to 64 MiB. Export a smaller self-contained GLB.");
    if (before.size < 20) fail("GLB_FORMAT", "File is too short for binary glTF 2.0. Export a .glb (not JSON .gltf).");
    fd = openSync(file, "r");
    const st = fstatSync(fd);
    if (!st.isFile() || st.size !== before.size || st.mtimeMs !== before.mtimeMs) fail("GLB_READ", "File changed while opening. Finish its export, then retry.");
    const bytes = Buffer.allocUnsafe(st.size);
    let offset = 0;
    while (offset < bytes.length) {
      const n = readSync(fd, bytes, offset, bytes.length - offset, null);
      if (!n) fail("GLB_FORMAT", "The GLB was truncated while reading. Finish its export, then retry.");
      offset += n;
    }
    const extra = Buffer.alloc(1), after = fstatSync(fd);
    if (readSync(fd, extra, 0, 1, null) || after.size !== st.size || after.mtimeMs !== st.mtimeMs) fail("GLB_READ", "File changed while reading. Finish its export, then retry.");
    return bytes;
  } catch (err) {
    if (err instanceof PreviewError) throw err;
    fail("GLB_READ", "Cannot read the local GLB. Check the path and permissions. " + details(err));
  } finally {
    if (fd !== undefined) closeSync(fd);
  }
}

function validateGlb(bytes) {
  const malformed = message => fail("GLB_FORMAT", message + " Export a complete binary glTF 2.0 (.glb) and retry.");
  if (bytes.toString("ascii", 0, 4) !== "glTF" || bytes.readUInt32LE(4) !== 2 || bytes.readUInt32LE(8) !== bytes.length)
    malformed("Invalid GLB magic, version, or declared length.");
  let offset = 12, doc, bin = false;
  while (offset < bytes.length) {
    if (offset + 8 > bytes.length) malformed("Truncated GLB chunk header.");
    const length = bytes.readUInt32LE(offset), kind = bytes.readUInt32LE(offset + 4);
    if (length % 4 || offset + 8 + length > bytes.length) malformed("Invalid GLB chunk length.");
    if (offset === 12) {
      if (kind !== 0x4e4f534a || !length) malformed("The first GLB chunk must be JSON.");
      try {
        doc = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes.subarray(offset + 8, offset + 8 + length)));
      } catch { malformed("The GLB JSON chunk is not valid UTF-8 JSON."); }
    } else if (kind === 0x4e4f534a) {
      malformed("Duplicate GLB JSON chunk.");
    } else if (kind === 0x004e4942) {
      if (bin) malformed("Duplicate GLB binary chunk.");
      bin = true;
    }
    offset += 8 + length;
  }
  if (!doc || typeof doc !== "object" || Array.isArray(doc) || doc.asset?.version !== "2.0") malformed("Missing glTF 2.0 asset metadata.");
  // Embedded bufferViews and data URIs are local. Refuse sidecars or URLs
  // rather than accidentally reading external files/network.
  for (const resources of [doc.buffers, doc.images]) {
    if (resources === undefined) continue;
    if (!Array.isArray(resources)) malformed("Invalid resource table.");
    for (const entry of resources) {
      if (!entry || typeof entry !== "object") malformed("Invalid resource entry.");
      if (entry.uri !== undefined && (typeof entry.uri !== "string" || !/^data:/i.test(entry.uri)))
        fail("GLB_IMPORT", "External resources are not supported by this local preview. Re-export as a self-contained GLB with embedded buffers and textures.");
    }
  }
}

async function renderGlb(bytes) {
  let api, wasm;
  try {
    // The GPU-capable entry point includes the model loader and CPU renderer.
    // This script requests no GPU device, browser or remote fetch.
    api = await import("@tria-rs/web/gpu");
    wasm = readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm")));
    api.initTriaSync(wasm);
  } catch (err) {
    fail("PACKAGE_SETUP", "Install the verified local @tria-rs/web tarball in this consumer (see FIRST_LOCAL_GLB.md). " + details(err));
  }
  let engine;
  try {
    engine = new api.TriaEngine(...VIEW);
    engine.setClearColor([.02, .025, .03, 1]);
    engine.postProcess.set({ toneMap: "linear" });
    engine.camera.lookAt({ eye: [0, 0, 3], target: [0, 0, 0] });
    engine.lights.setSun([.5, .8, .4], [3, 3, 3]);
    engine.lights.enableStudioIbl(.6);
    const blank = Buffer.from(engine.renderCpu());
    let model;
    try { model = engine.models.loadGlb(bytes, { name: "Imported asset" }); }
    catch (err) { fail("GLB_IMPORT", "Tria could not import this GLB. Check embedded resources, format and supported extensions; re-export a small static mesh if needed. " + details(err)); }
    const bounds = engine.scene.worldBounds(model.root);
    if (!bounds || !engine.camera.fit(model.root))
      fail("GLB_EMPTY", "No usable mesh bounds to frame. Export a scene with visible geometry.");
    const rgba = Buffer.from(engine.renderCpu());
    if (rgba.length !== VIEW[0] * VIEW[1] * 4 || blank.length !== rgba.length)
      fail("GLB_RENDER", "Unexpected CPU frame dimensions.");
    let changedPixels = 0;
    for (let i = 0; i < rgba.length; i += 4)
      if (!rgba.subarray(i, i + 4).equals(blank.subarray(i, i + 4))) changedPixels++;
    if (!changedPixels) fail("GLB_BLANK", "The CPU image is unchanged from the background. Check visibility, transparency, materials and geometry orientation, then re-export.");
    const png = Buffer.from(engine.exportPng());
    if (png.length < 24 || png.toString("hex", 0, 8) !== "89504e470d0a1a0a" || png.readUInt32BE(16) !== VIEW[0] || png.readUInt32BE(20) !== VIEW[1])
      fail("GLB_RENDER", "The CPU renderer did not return the expected PNG.");
    const witness = {
      schema: "tria-local-glb-preview-v1", backend: "cpu",
      triaVersion: api.version(), wasmSha256: SHA(wasm),
      viewport: VIEW, input: pair(bytes), bounds, warnings: model.warnings, clips: model.clips,
      changedPixels, rgbaSha256: SHA(rgba), pngSha256: SHA(png)
    };
    return { png, witness };
  } catch (err) {
    if (err instanceof PreviewError) throw err;
    fail("GLB_RENDER", "Unable to frame or render this model. Try a small self-contained static mesh. " + details(err));
  } finally { if (engine) engine.dispose(); }
}

// Commit only after validating and rendering the complete image and receipt.
// mkdir is exclusive; each file uses exclusive create. On a local write error,
// remove only files created by this invocation, never a pre-existing directory.
function saveNewOutput(out, png, witness) {
  let owned = false;
  const created = [];
  const json = JSON.stringify(witness, null, 2) + "\n";
  try {
    mkdirSync(out);
    owned = true;
    for (const [name, data] of [["preview.png", png], ["witness.json", json]]) {
      const path = join(out, name);
      const fd = openSync(path, "wx");
      created.push(path);
      try { writeFileSync(fd, data); }
      finally { closeSync(fd); }
    }
  } catch (err) {
    if (!owned && err.code === "EEXIST") fail("OUTPUT_EXISTS", "The output path already exists. Choose a new directory; nothing was overwritten.");
    for (const path of created.reverse()) { try { unlinkSync(path); } catch { /* Preserve unrelated entries. */ } }
    if (owned) { try { rmdirSync(out); } catch { /* Never recursively delete a shared path. */ } }
    fail("OUTPUT_WRITE", "Cannot save the new preview directory. Choose an existing writable parent. " + details(err));
  }
  return json;
}

try {
  const args = process.argv.slice(2);
  if (args.length !== 2 || !args[0] || !args[1])
    fail("USAGE", "node preview-glb.mjs MODEL.glb NEW_OUTPUT_DIRECTORY");
  const [file, output] = args.map(p => resolve(p));
  requireNewOutput(output);
  const glb = readGlb(file);
  validateGlb(glb);
  const { png, witness } = await renderGlb(glb);
  process.stdout.write(saveNewOutput(output, png, witness));
} catch (err) {
  console.error((err instanceof PreviewError ? err.code : "PREVIEW_ERROR") + ": " + details(err));
  process.exitCode = 1;
}
