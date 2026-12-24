// Inspect the exact local/installed WASM assets; no rendering or network.
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { gzipSync } from "node:zlib";

function measure(name) {
  const file = `${name}_bg.wasm`;
  const bytes = readFileSync(new URL(import.meta.resolve(`@tria-rs/web/wasm/${file}`)));
  return {
    file, bytes: bytes.length, gzipBytes: gzipSync(bytes, { level: 9 }).length,
    sha256: createHash("sha256").update(bytes).digest("hex"),
  };
}
console.log(JSON.stringify({
  compression: "Node zlib gzip level 9 (reference, not an HTTP transfer measurement)",
  zlib: process.versions.zlib,
  cpu: measure("tria_wasm"), gpu: measure("tria_wasm_gpu"),
}, null, 2));
