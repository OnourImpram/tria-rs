// PNG images that few files have: turned, animated, cut off, with wrong sums or numbers. The value beside
// each says whether the file is a picture at all, and how many images of it the browser may decode: 0 is for
// those that readers do not agree about.
import { crc32, deflateSync } from 'node:zlib';

const [W, H] = [300, 260], N = W * H;
const noise = (l, seed) => { let s = seed; return Buffer.from(Uint8Array.from({ length: l }, () => (s = (Math.imul(s, 1664525) + 1013904223) >>> 0) >>> 24)); };
const chunk = (t, d, bad = 0) => { d = Buffer.from(d); const o = Buffer.alloc(12 + d.length); o.writeUInt32BE(d.length); o.write(t, 4, 'latin1'); d.copy(o, 8); o.writeUInt32BE((crc32(o.subarray(4, 8 + d.length)) ^ bad) >>> 0, 8 + d.length); return o; };
const SIG = Buffer.from('\x89PNG\r\n\x1a\n', 'latin1');
const ihdr = (c, i = 0, w = W, h = H) => { const b = Buffer.alloc(13); b.writeUInt32BE(w); b.writeUInt32BE(h, 4); b.set([8, c, 0, 0, i], 8); return chunk('IHDR', b); };
const rows = (data, stride) => { const h = data.length / stride, r = Buffer.alloc(data.length + h); for (let y = 0; y < h; y++) data.copy(r, y * (stride + 1) + 1, y * stride, (y + 1) * stride); return r; };
const rgb = noise(3 * N, 21), raw = rows(rgb, 3 * W), z = deflateSync(raw), end = chunk('IEND', []);
const adam = () => { const parts = []; for (const [x0, y0, dx, dy] of [[0,0,8,8],[4,0,8,8],[0,4,4,8],[2,0,4,4],[0,2,2,4],[1,0,2,2],[0,1,1,2]]) for (let y = y0; y < H; y += dy) { parts.push(Buffer.from([0])); for (let x = x0; x < W; x += dx) parts.push(rgb.subarray(3 * (y * W + x), 3 * (y * W + x) + 3)); } return Buffer.concat(parts); };
const exif = Buffer.concat([Buffer.from('MM\0*\0\0\0\x08\0\x01\x01\x12\0\x03\0\0\0\x01\0\x06\0\0\0\0\0\0', 'latin1')]);
const fctl = (seq) => { const b = Buffer.alloc(26); b.writeUInt32BE(seq); b.writeUInt32BE(W, 4); b.writeUInt32BE(H, 8); b.writeUInt16BE(10, 20); b.writeUInt16BE(100, 22); return chunk('fcTL', b); };
const other = deflateSync(rows(noise(3 * N, 33), 3 * W));
const actl = chunk('acTL', [0, 0, 0, 1, 0, 0, 0, 0]);
const chrm = Buffer.alloc(32); [31270, 32900, 70800, 29200, 17000, 79700, 13100, 4600].forEach((v, i) => chrm.writeUInt32BE(v, 4 * i));
const I = (...c) => Buffer.concat([SIG, ...c]);
const odd = {
  clean: I(ihdr(2), chunk('IDAT', z), end),
  'many idat': I(ihdr(2), chunk('IDAT', z.subarray(0, 1000)), chunk('IDAT', z.subarray(1000)), end),
  adam7: I(ihdr(2, 1), chunk('IDAT', deflateSync(adam())), end),
  'apng, default apart': I(ihdr(2), actl, chunk('IDAT', z), fctl(0), chunk('fdAT', Buffer.concat([Buffer.from([0, 0, 0, 1]), other])), end),
  'apng, default first': I(ihdr(2), actl, fctl(0), chunk('IDAT', z), end),
  exif: I(ihdr(2), chunk('eXIf', exif), chunk('IDAT', z), end),
  srgb: I(ihdr(2), chunk('sRGB', [0]), chunk('gAMA', [0, 0, 177, 143]), chunk('IDAT', z), end),
  chrm: I(ihdr(2), chunk('gAMA', [0, 0, 177, 143]), chunk('cHRM', chrm), chunk('IDAT', z), end),
  iccp: I(ihdr(2), chunk('iCCP', Buffer.concat([Buffer.from('x\0\0', 'latin1'), deflateSync(noise(200, 3))])), chunk('IDAT', z), end),
  cicp: I(ihdr(2), chunk('cICP', [9, 16, 0, 1]), chunk('IDAT', z), end),
  phys: I(ihdr(2), chunk('pHYs', [0, 0, 1, 0, 0, 0, 2, 0, 0]), chunk('IDAT', z), end),
  text: I(ihdr(2), chunk('tEXt', Buffer.from('a\0b')), chunk('tIME', [7, 230, 1, 1, 1, 1, 1]), chunk('IDAT', z), end),
  sbit: I(ihdr(2), chunk('sBIT', [5, 6, 5]), chunk('bKGD', [0, 1, 0, 2, 0, 3]), chunk('IDAT', z), end),
  trailing: I(ihdr(2), chunk('IDAT', z), end, Buffer.from('more')),
  'no end': I(ihdr(2), chunk('IDAT', z)),
  'cut file': I(ihdr(2), chunk('IDAT', z).subarray(0, z.length >> 1)),
  'short data': I(ihdr(2), chunk('IDAT', deflateSync(raw.subarray(0, raw.length >> 1))), end),
  'cut data': I(ihdr(2), chunk('IDAT', z.subarray(0, z.length >> 1)), end),
  'too much data': I(ihdr(2), chunk('IDAT', deflateSync(Buffer.concat([raw, raw]))), end),
  'wrong adler': I(ihdr(2), chunk('IDAT', Buffer.concat([z.subarray(0, z.length - 4), Buffer.from([1, 2, 3, 4])])), end),
  'wrong crc': I(ihdr(2), chunk('IDAT', z, 5), end),
  'wrong crc beside': I(ihdr(2), chunk('tEXt', Buffer.from('a\0b'), 7), chunk('IDAT', z), end),
  'wrong end crc': I(ihdr(2), chunk('IDAT', z), chunk('IEND', [], 9)),
  'unknown critical': I(ihdr(2), chunk('ABCD', [1]), chunk('IDAT', z), end),
  'unknown beside': I(ihdr(2), chunk('abCd', [1]), chunk('IDAT', z), end),
  'bad filter': I(ihdr(2), chunk('IDAT', deflateSync(Buffer.from(raw.map((v, i) => i === 901 * 9 ? 9 : v)))), end),
  'short palette': I(ihdr(3), chunk('PLTE', noise(30, 4)), chunk('IDAT', deflateSync(rows(noise(N, 5), W))), end),
  'long trns': I(ihdr(3), chunk('PLTE', noise(30, 4)), chunk('tRNS', noise(20, 4)), chunk('IDAT', deflateSync(rows(noise(N, 5).map(v => v % 10), W))), end),
  'gray and clear': I(ihdr(0), chunk('tRNS', [0, 7]), chunk('IDAT', deflateSync(rows(noise(N, 5).map(v => v % 10), W))), end),
  'palette in rgb': I(ihdr(2), chunk('PLTE', noise(30, 4)), chunk('IDAT', z), end),
};
const engineOnly = new Set(['apng, default apart', 'apng, default first', 'cut file', 'exif', 'long trns', 'no end', 'short palette', 'unknown beside', 'unknown critical']);
const refused = new Set(['bad filter', 'cut data', 'cut file', 'no end', 'short data', 'unknown critical', 'wrong crc']);
export const ODD = Object.fromEntries(Object.entries(odd).map(([name, image]) => [name, { image, opens: !refused.has(name), browser: engineOnly.has(name) ? 0 : 1 }]));
