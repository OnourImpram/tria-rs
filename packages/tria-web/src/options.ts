/** Checks of plain options objects, shared by all facades. */
import type { NumberList } from "./types.ts";
import { localTypedView } from "./views.ts";

/** Names that three.js uses for the same thing. */
const THREE_NAMES: Readonly<Record<string, string>> = {
  color: "baseColor",
  metalness: "metallic",
  map: "texture",
  normalMap: "normalTexture",
  metalnessMap: "metallicRoughnessTexture",
  roughnessMap: "metallicRoughnessTexture",
  aoMap: "occlusionTexture",
  aoMapIntensity: "occlusionStrength",
  emissiveMap: "emissiveTexture",
  emissiveIntensity: "emissiveStrength",
  matcap: "matcapTexture",
  alphaTest: "alphaCutoff",
  transparent: "blend",
  opacity: "baseColor",
  side: "doubleSided",
  sheen: "sheenColor",
  specularIntensity: "specular",
  iridescenceIOR: "iridescenceIor",
  wrapS: "wrapU",
  wrapT: "wrapV",
  distance: "range",
  angle: "outerAngle",
  penumbra: "innerAngle",
  dampingFactor: "smoothing",
  autoRotateSpeed: "autoRotate",
  minPolarAngle: "maxElevation",
  maxPolarAngle: "minElevation",
  position: "positions",
  normal: "normals",
  uv: "uvs",
  uv2: "uvs1",
  index: "indices",
  quaternion: "rotation",
};

/** Number of single letters to insert, drop or replace to get from `a` to `b`. */
function distance(a: string, b: string): number {
  let row = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i += 1) {
    const next = [i];
    for (let j = 1; j <= b.length; j += 1) {
      next[j] = Math.min(next[j - 1] + 1, row[j] + 1, row[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    }
    row = next;
  }
  return row[b.length];
}

function nearest(key: string, keys: readonly string[]): string {
  const known = Object.hasOwn(THREE_NAMES, key) ? THREE_NAMES[key] : "";
  if (keys.includes(known)) return known;
  const lower = key.toLowerCase();
  let best = keys[0];
  let least = Infinity;
  for (const name of keys) {
    // What only lacks the end, such as `bloom` of `bloomEnabled`, is nearer than any typing error.
    const start = lower.length > 2 && name.toLowerCase().startsWith(lower);
    const steps = start ? 0 : distance(lower, name.toLowerCase());
    if (steps < least) [best, least] = [name, steps];
  }
  return best;
}

/** The option names of `T`. A name that is missing or too much does not compile. */
export type Keys<T> = { readonly [K in keyof Required<T>]: true };

/** Throws for a key that is not in `keys` and names the nearest one that is. */
export function checkOptions(what: string, options: object, keys: object): void {
  if (typeof options !== "object" || options === null) {
    throw new TypeError(`${what} options are ${String(options)}, expected an object`);
  }
  for (const key of Object.keys(options)) {
    if (!Object.hasOwn(keys, key)) {
      const near = nearest(key, Object.keys(keys));
      throw new TypeError(`unknown ${what} option \`${key}\`, did you mean \`${near}\`?`);
    }
  }
}

/**
 * WebAssembly turns `undefined`, NaN and fractions into some valid looking index, so an id
 * is checked before it gets there.
 */
export function checkId(name: string, id: number): number {
  if (!Number.isInteger(id) || id < 0 || id > 0xffffffff) {
    throw new TypeError(`\`${name}\` is ${String(id)}, expected an id returned by this engine`);
  }
  return id;
}

/**
 * Validate viewport scalar types before wasm-bindgen's unsigned conversion.
 * Rust still checks zero size and the renderer's total pixel limit.
 */
export function checkViewportDimensions(width: number, height: number): void {
  if (!Number.isInteger(width) || !Number.isInteger(height) ||
      width < 0 || height < 0 || width > 0xffffffff || height > 0xffffffff) {
    throw new TypeError(`invalid ${width}x${height} viewport, expected whole numbers of pixels`);
  }
}

/** WebAssembly reads `undefined` as NaN and a text as a number, so the type is checked. */
export function checkNumber(name: string, value: number): number {
  if (typeof value !== "number") {
    throw new TypeError(`\`${name}\` is ${JSON.stringify(value) ?? String(value)}, expected a number`);
  }
  return value;
}

/** Checks a list of `length` numbers. Rust checks their range. */
export function checkTuple(name: string, value: ArrayLike<number>, length: number): ArrayLike<number> {
  if (typeof value !== "object" || value === null || value.length !== length) {
    throw new TypeError(`\`${name}\` is ${JSON.stringify(value) ?? String(value)}, expected ${length} numbers`);
  }
  for (let i = 0; i < length; i += 1) checkNumber(`${name}[${i}]`, value[i]);
  return value;
}

/** Three numbers of a longer list. */
export function vec3(values: ArrayLike<number>, at = 0): [number, number, number] {
  return [values[at], values[at + 1], values[at + 2]];
}

/** A list as WebAssembly takes it. */
export function floats(name: string, list: NumberList | undefined): Float32Array | undefined {
  if (list === undefined) return undefined;
  const direct = localTypedView(list, "Float32Array");
  if (direct) return direct;
  const source = localTypedView(list, "Uint32Array") ?? localTypedView(list, "Uint16Array") ?? list;
  if (typeof source !== "object" || source === null || typeof source.length !== "number") {
    throw new TypeError(`\`${name}\` is ${String(list)}, expected a Float32Array or a list of numbers`);
  }
  return Float32Array.from(source);
}

/** Uint32Array would turn -1 and 1.5 into other vertices. */
export function indices(name: string, list: NumberList | undefined): Uint32Array | undefined {
  if (list === undefined) return undefined;
  const direct = localTypedView(list, "Uint32Array");
  if (direct) return direct;
  const short = localTypedView(list, "Uint16Array");
  if (short) return Uint32Array.from(short);
  const source = localTypedView(list, "Float32Array") ?? list;
  const length = typeof source === "object" && source !== null ? source.length : undefined;
  if (typeof length !== "number") {
    throw new TypeError(`\`${name}\` is ${String(list)}, expected a Uint32Array or a list of numbers`);
  }
  // Snapshot each checked value before any further caller property access.
  const checked: number[] = [];
  for (let i = 0; i < length; i += 1) {
    const value = source[i];
    if (!Number.isInteger(value) || value < 0 || value > 0xffffffff) {
      throw new TypeError(`\`${name}[${i}]\` is ${String(value)}, expected the number of a vertex`);
    }
    checked.push(value);
  }
  // Copy only the private, validated array, without consulting the caller's iterator.
  const packed = new Uint32Array(checked.length);
  packed.set(checked);
  return packed;
}

/**
 * Linear color of an sRGB color as CSS and design tools write it: `0xff8800` or `"#ff8800"`.
 * Materials and lights take linear colors.
 */
export function rgb(hex: number | string): [number, number, number] {
  let value = hex;
  if (typeof value === "string") {
    const digits = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(value)?.[1];
    const full = digits?.length === 3 ? digits.replace(/./g, "$&$&") : digits;
    value = full === undefined ? NaN : parseInt(full, 16);
  }
  if (!Number.isInteger(value) || value < 0 || value > 0xffffff) {
    throw new TypeError(`color is ${JSON.stringify(hex)}, expected 0xrrggbb or "#rrggbb"`);
  }
  const linear = (shift: number): number => {
    const s = ((value >> shift) & 255) / 255;
    return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  };
  return [linear(16), linear(8), linear(0)];
}

