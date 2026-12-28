// A GLB model with one quad for each kind of PNG image, made here so that the pixels are known.
import { crc32, deflateSync } from "node:zlib";

function chunk(type, data) {
  const out = Buffer.alloc(12 + data.length);
  out.writeUInt32BE(data.length);
  out.write(type, 4, "latin1");
  data.copy(out, 8);
  out.writeUInt32BE(crc32(out.subarray(4, 8 + data.length)), 8 + data.length);
  return out;
}

/** `rows` holds the samples of the file, row after row, without filter bytes. */
export function png({ width, height, depth = 8, color, rows, extra = [] }) {
  const head = Buffer.alloc(13);
  head.writeUInt32BE(width);
  head.writeUInt32BE(height, 4);
  head.set([depth, color, 0, 0, 0], 8);
  const stride = rows.length / height, raw = Buffer.alloc(rows.length + height);
  for (let y = 0; y < height; y += 1) raw.set(rows.subarray(y * stride, (y + 1) * stride), y * (stride + 1) + 1);
  return Buffer.concat([
    Buffer.from("\x89PNG\r\n\x1a\n", "latin1"), chunk("IHDR", head),
    ...extra.map(([type, data]) => chunk(type, Buffer.from(data))),
    chunk("IDAT", deflateSync(raw)), chunk("IEND", Buffer.alloc(0)),
  ]);
}

function noise(length, seed) {
  let state = seed;
  return Buffer.from(Uint8Array.from({ length }, () => (state = (Math.imul(state, 1664525) + 1013904223) >>> 0) >>> 24));
}

const [width, height] = [300, 260], count = width * height;
/** Kinds of image. All but the last two are decoded by the browser. */
export const KINDS = {
  rgb: png({ width, height, color: 2, rows: noise(3 * count, 1) }),
  // Every alpha, also none: colors below it must not change.
  rgba: png({ width, height, color: 6, rows: noise(4 * count, 2) }),
  gray: png({ width, height, color: 0, rows: noise(count, 3) }),
  "gray and alpha": png({ width, height, color: 4, rows: noise(2 * count, 4) }),
  palette: png({ width, height, color: 3, rows: noise(count, 5), extra: [["PLTE", noise(768, 6)], ["tRNS", noise(200, 7)]] }),
  "one color is clear": png({ width, height, color: 2, rows: noise(3 * count, 8).map(v => v & 0x80), extra: [["tRNS", [0, 128, 0, 0, 0, 128]]] }),
  // A viewer may use this. A texture is numbers, and glTF says to ignore it.
  "gamma of its own": png({ width, height, color: 2, rows: noise(3 * count, 9), extra: [["gAMA", [0, 1, 134, 160]]] }),
  "sixteen bits": png({ width, height, depth: 16, color: 2, rows: noise(6 * count, 10) }),
  small: png({ width: 5, height: 3, color: 6, rows: noise(60, 11) }),
};

export function pngModel(images = Object.values(KINDS)) {
  const quad = Buffer.from(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0, 0, 1, 1, 1, 1, 0, 0, 0]).buffer);
  const index = Buffer.from(new Uint16Array([0, 1, 2, 0, 2, 3]).buffer);
  const views = [], parts = [];
  let length = 0;
  const add = (data) => {
    views.push({ buffer: 0, byteOffset: length, byteLength: data.length });
    const padded = Buffer.alloc((data.length + 3) & ~3);
    data.copy(padded);
    parts.push(padded);
    length += padded.length;
    return views.length - 1;
  };
  add(quad);
  add(index);
  const json = {
    asset: { version: "2.0" }, scene: 0, scenes: [{ nodes: images.map((_, i) => i) }],
    nodes: images.map((_, i) => ({ mesh: i, translation: [2.5 * i, 0, 0] })),
    images: images.map(data => ({ bufferView: add(data), mimeType: "image/png" })),
    textures: images.map((_, source) => ({ source })),
    materials: images.map((_, index) => ({ alphaMode: "BLEND", pbrMetallicRoughness: { baseColorTexture: { index } } })),
    meshes: images.map((_, material) => ({ primitives: [{ attributes: { POSITION: 0, TEXCOORD_0: 1 }, indices: 2, material }] })),
    accessors: [
      { bufferView: 0, componentType: 5126, count: 4, type: "VEC3", min: [-1, -1, 0], max: [1, 1, 0] },
      { bufferView: 0, byteOffset: 48, componentType: 5126, count: 4, type: "VEC2" },
      { bufferView: 1, componentType: 5123, count: 6, type: "SCALAR" },
    ],
    bufferViews: views, buffers: [{ byteLength: length }],
  };
  const text = Buffer.from(JSON.stringify(json)), padded = Buffer.alloc((text.length + 3) & ~3, 32);
  text.copy(padded);
  const head = Buffer.alloc(20), bin = Buffer.alloc(8);
  head.write("glTF", "latin1");
  head.writeUInt32LE(2, 4);
  head.writeUInt32LE(28 + padded.length + length, 8);
  head.writeUInt32LE(padded.length, 12);
  head.write("JSON", 16, "latin1");
  bin.writeUInt32LE(length);
  bin.write("BIN\0", 4, "latin1");
  return new Uint8Array(Buffer.concat([head, padded, bin, ...parts]));
}
