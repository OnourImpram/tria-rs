/** Realm-independent, plain views at the JavaScript/WASM boundary. */

const constructors = {
  Float32Array, Float64Array, Uint32Array, Uint16Array, Uint8Array, Uint8ClampedArray,
} as const;
type ViewKind = "Float32Array" | "Float64Array" | "Uint32Array" | "Uint16Array" | "Uint8Array" | "Uint8ClampedArray";
type LocalView<K extends ViewKind> =
  K extends "Float32Array" ? Float32Array :
  K extends "Float64Array" ? Float64Array :
  K extends "Uint32Array" ? Uint32Array :
  K extends "Uint16Array" ? Uint16Array :
  K extends "Uint8Array" ? Uint8Array : Uint8ClampedArray;

const typedArrayPrototype = Object.getPrototypeOf(Uint8Array.prototype);
const typedArrayName = Object.getOwnPropertyDescriptor(typedArrayPrototype, Symbol.toStringTag)!.get!;
const typedArrayLength = Object.getOwnPropertyDescriptor(typedArrayPrototype, "length")!.get!;
const typedArrayBuffer = Object.getOwnPropertyDescriptor(typedArrayPrototype, "buffer")!.get!;
const typedArrayByteOffset = Object.getOwnPropertyDescriptor(typedArrayPrototype, "byteOffset")!.get!;
const arrayBufferByteLength = Object.getOwnPropertyDescriptor(ArrayBuffer.prototype, "byteLength")!.get!;
const arrayBufferResizable = Object.getOwnPropertyDescriptor(ArrayBuffer.prototype, "resizable")?.get;

/**
 * Return a plain local view of the same intrinsic bytes, without copying.
 * The internal brand is independent of realms, prototypes and custom tags.
 * wasm-bindgen reads .length and then copies the typed-array contents, so
 * an own metadata property must not disagree with the real view layout.
 */
export function localTypedView<K extends ViewKind>(value: unknown, kind: K): LocalView<K> | null {
  if (!ArrayBuffer.isView(value) || typedArrayName.call(value) !== kind) return null;
  const Constructor = constructors[kind];
  return new Constructor(
    typedArrayBuffer.call(value), typedArrayByteOffset.call(value), typedArrayLength.call(value),
  ) as LocalView<K>;
}

/**
 * Require a genuine typed-array view with ordinary backing storage and return
 * a local view plus its intrinsic item count. Neither the caller's metadata
 * nor mutable typed-array prototype accessors are needed by the input copier.
 * Zero-length views are left to the caller's admission policy.
 */
export function ordinaryTypedView<K extends ViewKind>(
  value: unknown, kind: K,
): {
  /** The plain local view of the admitted backing bytes. */
  view: LocalView<K>;
  /** Intrinsic item count, without reading a mutable view accessor. */
  length: number;
} | null {
  if (typedArrayName.call(value) !== kind) return null;
  const buffer = typedArrayBuffer.call(value);
  if (!isOrdinaryArrayBuffer(buffer)) return null;
  const length = typedArrayLength.call(value);
  const view = new constructors[kind](buffer, typedArrayByteOffset.call(value), length) as LocalView<K>;
  return { view, length };
}

/**
 * Require a genuine typed-array view with attached, fixed-length ordinary
 * backing storage. Reject shared, detached and resizable buffers, including
 * out-of-bounds resizable views whose intrinsic item count is zero.
 * Metadata and constructor are read through the captured intrinsics.
 */
export function fixedOrdinaryTypedView<K extends ViewKind>(
  value: unknown, kind: K,
): {
  /** The plain local view of the admitted fixed backing bytes. */
  view: LocalView<K>;
  /** Intrinsic item count. */
  length: number;
} | null {
  try {
    if (typedArrayName.call(value) !== kind) return null;
    const buffer = typedArrayBuffer.call(value);
    if (!isOrdinaryArrayBuffer(buffer) || arrayBufferResizable?.call(buffer) === true) return null;
    const length = typedArrayLength.call(value);
    // Constructing even an empty view rejects a detached ArrayBuffer.
    const view = new constructors[kind](buffer, typedArrayByteOffset.call(value), length) as LocalView<K>;
    return { view, length };
  } catch {
    return null;
  }
}

/**
 * Require a local view of exactly this intrinsic length and an ordinary
 * backing buffer. Do not invoke shadowable typed-array metadata.
 */
export function exactOrdinaryTypedView<K extends ViewKind>(
  value: unknown, kind: K, length: number,
): LocalView<K> | null {
  if (typedArrayName.call(value) !== kind || typedArrayLength.call(value) !== length) return null;
  const buffer = typedArrayBuffer.call(value);
  if (!isOrdinaryArrayBuffer(buffer)) return null;
  return new constructors[kind](buffer, typedArrayByteOffset.call(value), length) as LocalView<K>;
}

/** Requires a genuine view of exactly the documented typed-array kind. */
export function requiredTypedView<K extends ViewKind>(name: string, value: unknown, kind: K): LocalView<K> {
  const view = localTypedView(value, kind);
  if (!view) throw new TypeError(`\`${name}\` must be a ${kind}`);
  return view;
}

/** Internal ordinary backing-buffer brand check, without constructing a view. */
export function isOrdinaryArrayBuffer(value: unknown): boolean {
  try {
    arrayBufferByteLength.call(value);
    return true;
  } catch {
    return false;
  }
}

/** Exact attached, fixed ordinary ArrayBuffer bytes, without invoking caller metadata. */
export function fixedOrdinaryArrayBufferBytes(value: unknown): {
  /** Plain local Uint8Array spanning the entire admitted fixed ordinary ArrayBuffer, without copying. */
  view: Uint8Array;
  /** Intrinsic byte length of that backing ArrayBuffer. */
  length: number
} | null {
  try {
    const length = arrayBufferByteLength.call(value);
    if (arrayBufferResizable?.call(value) === true) return null;
    const view = new constructors.Uint8Array(value as ArrayBuffer);
    return { view, length };
  } catch { return null; }
}

/** A true ArrayBuffer, including an ArrayBuffer created in a different realm. */
export function arrayBufferBytes(value: unknown): Uint8Array | null {
  try {
    // The intrinsic accessor checks the internal ArrayBuffer slot, not the
    // caller's prototype or tag. A bare SharedArrayBuffer is not FileData.
    arrayBufferByteLength.call(value);
  } catch {
    return null;
  }
  return new Uint8Array(value as ArrayBuffer);
}
