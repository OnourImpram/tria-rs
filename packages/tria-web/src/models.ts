/** glTF/GLB models with their animations and caller-owned static Wavefront models. */
import type { TriaEngine as RawEngine } from "../wasm/tria_wasm_gpu.js";
import { NODE_KEYS, assertEngineLive, placement } from "./engine.ts";
import { AssetTransfer, fileBytes, sourceFileBytes } from "./asset-transport.ts";
import { checkId, checkNumber, checkOptions, type Keys } from "./options.ts";
import { arrayBufferBytes, localTypedView } from "./views.ts";
import type {
  AssetTransportOptions,
  AuthoredCameraBinding,
  AuthoredCameraDefinition,
  AuthoredCameraSnapshot,
  ClipInfo,
  FileData,
  FileResolver,
  MaterialId,
  ModelAnimationAction,
  ModelOptions,
  NodeId,
  ObjModelOptions,
  PlayOptions,
} from "./types.ts";

const AUTHORED_CAMERA_QUERY_BYTES = 2 << 20;
const AUTHORED_CAMERA_RECORDS = 16_384;
const AUTHORED_CAMERA_NAME_BYTES = 1 << 20;

// Decode exactly the bounded version-1 native packet from its intrinsic
// nonshared byte view. No raw or caller-supplied object properties are read.
function authoredCameras(value: unknown, maxBytes: number): AuthoredCameraSnapshot {
  const bytes = localTypedView(value, "Uint8Array");
  const invalid = (): never => { throw new Error("invalid authored camera snapshot packet"); };
  if (!bytes || !arrayBufferBytes(bytes.buffer) || bytes.length < 16 || bytes.length > maxBytes) return invalid();
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const u = (at: number): number => view.getUint32(at, true);
  const f = (at: number): number => view.getFloat32(at, true);
  const definitionCount = u(4), bindingCount = u(8), nameBytes = u(12);
  if (u(0) !== 1 || definitionCount + bindingCount > AUTHORED_CAMERA_RECORDS ||
      nameBytes > AUTHORED_CAMERA_NAME_BYTES) return invalid();
  const bindingOffset = 16 + definitionCount * 32;
  const namesOffset = bindingOffset + bindingCount * 16;
  if (namesOffset + nameBytes !== bytes.length) return invalid();

  const definitions: AuthoredCameraDefinition[] = [];
  const bindings: AuthoredCameraBinding[] = [];
  const decoder = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });
  let consumedNames = 0;
  for (let index = 0; index < definitionCount; index++) {
    const at = 16 + index * 32;
    const kind = u(at), flags = u(at + 4), offset = u(at + 8), length = u(at + 12);
    if ((kind !== 0 && kind !== 1) || (flags & ~7) !== 0 ||
        (kind === 1 && (flags & 6) !== 0) || offset !== consumedNames ||
        length > nameBytes - offset || ((flags & 1) === 0 && length !== 0)) return invalid();
    const name = (flags & 1) !== 0
      ? decoder.decode(bytes.subarray(namesOffset + offset, namesOffset + offset + length))
      : null;
    consumedNames += length;
    const a = f(at + 16), b = f(at + 20), c = f(at + 24), d = f(at + 28);
    if (![a, b, c, d].every(Number.isFinite)) return invalid();
    let projection: AuthoredCameraDefinition["projection"];
    if (kind === 0) {
      const hasAspect = (flags & 2) !== 0, hasFar = (flags & 4) !== 0;
      if (a <= 0 || b <= 0 || (hasAspect ? c <= 0 : u(at + 24) !== 0) ||
          (hasFar ? d <= b : u(at + 28) !== 0)) return invalid();
      projection = { kind: "perspective", yfov: a, znear: b,
        aspectRatio: hasAspect ? c : null, zfar: hasFar ? d : null };
    } else {
      if (a === 0 || b === 0 || c < 0 || d <= c) return invalid();
      projection = { kind: "orthographic", xmag: a, ymag: b, znear: c, zfar: d };
    }
    definitions.push({ index, name, projection });
  }
  if (consumedNames !== nameBytes) return invalid();
  let previousSource = -1;
  const live = new Set<number>();
  for (let index = 0; index < bindingCount; index++) {
    const at = bindingOffset + index * 16;
    const sourceNode = u(at), cameraIndex = u(at + 4), present = u(at + 8), number = u(at + 12);
    if (sourceNode <= previousSource || cameraIndex >= definitionCount ||
        (present !== 0 && present !== 1) || (present === 0 && number !== 0) ||
        (present === 1 && live.has(number))) return invalid();
    previousSource = sourceNode;
    if (present === 1) live.add(number);
    bindings.push({ sourceNode, cameraIndex, nodeId: present === 1 ? number : null });
  }
  return { definitions, bindings };
}

const MODEL_ACTION_CAP = 4096;
const MODEL_ACTION_WORDS = 10;

// Decode only the native represented packet, not caller-owned clip metadata.
// The intrinsic local view strips hostile own metadata and accepts a valid
// foreign-realm offset; a SharedArrayBuffer is not a native result.
function modelAnimationActions(value: unknown, maxActions: number): readonly ModelAnimationAction[] {
  const packet = localTypedView(value, "Float64Array");
  const invalid = (): never => { throw new Error("invalid model animation action snapshot packet"); };
  if (!packet || !arrayBufferBytes(packet.buffer) || packet.length % MODEL_ACTION_WORDS !== 0 ||
      packet.length > maxActions * MODEL_ACTION_WORDS) return invalid();

  const loops = ["once", "repeat", "pingpong"] as const;
  const seen = new Set<number>(), actions: ModelAnimationAction[] = [];
  const represented = (v: number): boolean => Number.isFinite(v) && Math.fround(v) === v;
  for (let i = 0; i < packet.length; i += MODEL_ACTION_WORDS) {
    const clipIndex = packet[i], time = packet[i + 1], sampleTime = packet[i + 2];
    const duration = packet[i + 3], speed = packet[i + 4], mode = packet[i + 5];
    const weight = packet[i + 6], targetWeight = packet[i + 7];
    const moving = packet[i + 8], primary = packet[i + 9];
    if (!Number.isInteger(clipIndex) || clipIndex < 0 || clipIndex > 0xffffffff ||
        seen.has(clipIndex) || !represented(duration) || duration < 0 ||
        (mode !== 0 && mode !== 1 && mode !== 2) ||
        !Number.isFinite(time) || time < 0 || time > duration * (mode === 2 ? 2 : 1) ||
        !represented(sampleTime) || sampleTime < 0 || sampleTime > duration ||
        !represented(speed) || !represented(weight) || weight < 0 || weight > 1 ||
        (targetWeight !== 0 && targetWeight !== 1) ||
        (moving !== 0 && moving !== 1) || (primary !== 0 && primary !== 1) ||
        (primary === 1) !== (targetWeight === 1) ||
        (primary === 1 && i + MODEL_ACTION_WORDS !== packet.length)) return invalid();

    // These relations use the same represented clocks as the stored native
    // action. They add no time wrapping, weight normalization or pose sampling.
    const folded = mode === 2 ? duration - Math.abs(time - duration) : time;
    const ended = mode === 0 && (speed < 0 ? time <= 0 : time >= duration);
    const motion = weight !== targetWeight || (speed !== 0 && duration > 0 && !ended);
    if (sampleTime !== Math.fround(Math.max(0, Math.min(duration, folded))) ||
        (moving === 1) !== motion) return invalid();

    seen.add(clipIndex);
    actions.push({ clipIndex, time, sampleTime, duration, speed, loop: loops[mode],
      weight, targetWeight, moving: moving === 1, primary: primary === 1 });
  }
  return actions;
}

const MODEL_KEYS: Keys<ModelOptions> = { ...NODE_KEYS, name: true, lights: true, materialVariant: true, sceneOrdinal: true };
const OBJ_KEYS: Keys<ObjModelOptions> = { ...NODE_KEYS, name: true };
const OBJ_SOURCE_BYTES = 16 * 1024 * 1024;
const OBJ_SIDECAR_BYTES = 32 * 1024 * 1024;
const OBJ_KEY_BYTES = 64 * 1024;
const OBJ_MAX_KEYS = 256;
const OBJ_MAX_KEY_BYTES = 4096;
const objMapSize = Object.getOwnPropertyDescriptor(Map.prototype, "size")!.get!;
const objMapForEach = Map.prototype.forEach;

function objNumber(name: string, value: number): number {
  if (typeof value !== "number" || !Number.isFinite(Math.fround(value))) {
    throw new TypeError(`${name} must be a finite Float32 number`);
  }
  return value;
}

// Snapshot all caller-controlled tuple elements before invoking any raw
// placement operation, including euler_rotation. Do not read iterators.
function objTuple<T extends readonly number[]>(name: string, source: T | undefined, length: number): T | undefined {
  if (source === undefined) return undefined;
  if (source === null || typeof source !== "object" || source.length !== length) {
    throw new TypeError(`${name} must contain ${length} numbers`);
  }
  const values: number[] = [];
  for (let i = 0; i < length; i++) values.push(objNumber(`${name}[${i}]`, source[i]));
  return values as unknown as T;
}

function objPlacement(options: ObjModelOptions): ObjModelOptions {
  checkOptions("OBJ model", options, OBJ_KEYS);
  if ("lights" in options || "materialVariant" in options) throw new TypeError("OBJ has no glTF light or variant options");
  if ("sceneOrdinal" in options) throw new TypeError("OBJ has no glTF sceneOrdinal option");
  const { name, parent, position, rotation, euler, scale, visible } = options;
  if (name !== undefined && typeof name !== "string") throw new TypeError("name must be a string");
  if (visible !== undefined && typeof visible !== "boolean") throw new TypeError("visible must be a boolean");
  if (rotation !== undefined && euler !== undefined) throw new TypeError("pass rotation or euler, not both");
  const q = objTuple("rotation", rotation, 4);
  if (q !== undefined && q.every(v => Math.fround(v) === 0)) throw new TypeError("rotation must not be zero");
  return {
    name, parent,
    position: objTuple("position", position, 3),
    rotation: q,
    euler: objTuple("euler", euler, 3),
    scale: typeof scale === "number" ? objNumber("scale", scale) : objTuple("scale", scale, 3),
    visible,
  };
}

// Genuine cross-realm Map only. Intrinsic size and traversal ignore caller
// get/iterator/forEach overrides. Validate every supplied byte range before
// allocating the combined payload, then copy exactly the local views.
function packedObjSidecars(files: ReadonlyMap<string, FileData>): [Uint8Array, Uint32Array, Uint8Array, Uint32Array] {
  let count: number;
  try { count = objMapSize.call(files); } catch { throw new TypeError("OBJ sidecars must be a Map"); }
  if (count > OBJ_MAX_KEYS) throw new RangeError("OBJ sidecar count limit exceeded");
  const encoder = new TextEncoder();
  const decoder = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });
  const entries: [Uint8Array, Uint8Array][] = [];
  let nameBytes = 0, dataBytes = 0;
  objMapForEach.call(files, (value: unknown, name: unknown) => {
    if (typeof name !== "string" || name.length === 0 || name.includes("\0")) {
      throw new TypeError("OBJ sidecar names must be nonempty NUL-free strings");
    }
    // UTF-8 cannot occupy fewer bytes than the source UTF-16 code units.
    // Bound before encoding, and reject lossy lone-surrogate replacement.
    if (name.length > OBJ_MAX_KEY_BYTES) throw new RangeError("OBJ sidecar name byte limit exceeded");
    const key = encoder.encode(name);
    if (key.length > OBJ_MAX_KEY_BYTES) throw new RangeError("OBJ sidecar name byte limit exceeded");
    if (decoder.decode(key) !== name) throw new TypeError("OBJ sidecar name must be valid Unicode");
    const bytes = fileBytes(value as FileData);
    nameBytes += key.length;
    dataBytes += bytes.length;
    if (nameBytes > OBJ_KEY_BYTES || dataBytes > OBJ_SIDECAR_BYTES) {
      throw new RangeError("OBJ sidecar aggregate byte limit exceeded");
    }
    entries.push([key, bytes]);
  });
  const names = new Uint8Array(nameBytes), payload = new Uint8Array(dataBytes);
  const nameOffsets = new Uint32Array(count + 1), dataOffsets = new Uint32Array(count + 1);
  let n = 0, d = 0;
  entries.forEach(([key, bytes], i) => {
    names.set(key, n);
    payload.set(bytes, d);
    n += key.length;
    d += bytes.length;
    nameOffsets[i + 1] = n;
    dataOffsets[i + 1] = d;
  });
  return [names, nameOffsets, payload, dataOffsets];
}

const PLAY_KEYS: Keys<PlayOptions> = { loop: true, speed: true, time: true, fade: true };

// WebAssembly would otherwise coerce invalid numbers to valid-looking ordinals.
function variantOrdinal(value: number | undefined): number | undefined {
  if (value === undefined) return undefined;
  if (!Number.isInteger(value) || value < 0 || value > 0xffffffff) {
    throw new TypeError("`materialVariant` must be an integer from 0 to 4294967295");
  }
  return value;
}

// Capture the explicit selector once before asynchronous source or sidecar
// transport. Omitted scene selection must not move the legacy variant read.
function authoredSceneOrdinal(options: ModelOptions, check: () => void): number | undefined {
  const value = options.sceneOrdinal;
  check();
  if (value === undefined) return undefined;
  if (typeof value !== "number" || !Number.isInteger(value) || value < 0 || value > 0xffffffff) {
    throw new TypeError("`sceneOrdinal` must be an integer from 0 to 4294967295");
  }
  const variant = options.materialVariant;
  check();
  if (variant !== undefined) throw new TypeError("sceneOrdinal cannot be combined with materialVariant");
  return value;
}

/** Ambient API base for a model URL, without inventing a base in Node. */
function modelUrlBase(): string | undefined {
  if (typeof document !== "undefined") return document.baseURI;
  // The SDK's DOM-only TS library omits WorkerGlobalScope. Its actual browser
  // constructor still identifies worker realms (including module workers).
  const scope = (globalThis as typeof globalThis & {
    WorkerGlobalScope?: abstract new (...args: never[]) => object;
  }).WorkerGlobalScope;
  // Let URL itself reject relative references against opaque worker URLs.
  return typeof scope === "function" && globalThis instanceof scope
    ? globalThis.location.href : undefined;
}

/**
 * A loaded model. Its nodes are part of `engine.scene`, so move it with
 * `engine.scene.setPosition(model.root, ...)`.
 * Once the engine is disposed, methods and playback accessors throw before
 * accessing WASM. The cached root, clips and warnings remain readable.
 */
export class Model {
  /** Node that everything of the file is below. */
  readonly root: NodeId;
  /** Animations in the order of the file. */
  readonly clips: readonly ClipInfo[];
  /** What the file asks for and the engine leaves out. */
  readonly warnings: readonly string[];
  readonly #raw: RawEngine;
  readonly #id: number;

  constructor(raw: RawEngine, id: number) {
    this.#raw = raw;
    this.#id = id;
    this.root = raw.model_root(id);
    const durations = raw.model_durations(id);
    this.clips = raw.model_clips(id).map((name, i) => ({ name, duration: durations[i] }));
    this.warnings = raw.model_warnings(id);
  }

  /** First node of the model with this name. */
  find(name: string): NodeId | undefined {
    assertEngineLive(this.#raw);
    const root = this.root;
    assertEngineLive(this.#raw);
    return this.#raw.find_nodes(name, root)[0];
  }

  /** First still-live material with this name in the file; undefined if none remains. */
  material(name: string): MaterialId | undefined {
    assertEngineLive(this.#raw);
    const index = this.#raw.model_material_names(this.#id).indexOf(name);
    assertEngineLive(this.#raw);
    return index < 0 ? undefined : this.#raw.model_materials(this.#id)[index];
  }

  /**
   * Owned authored glTF camera metadata and live source-node associations.
   * Does not activate a camera, resolve resources, render, or change export.
   * Byte cap is a primitive integer in [0, 2 MiB], default 2 MiB. A model whose
   * camera records exceed the independent retention budget reports an error;
   * ordinary models without authored cameras return two empty arrays.
   */
  getAuthoredCameras(maxBytes = AUTHORED_CAMERA_QUERY_BYTES): AuthoredCameraSnapshot {
    assertEngineLive(this.#raw);
    if (typeof maxBytes !== "number" || !Number.isInteger(maxBytes) ||
        maxBytes < 0 || maxBytes > AUTHORED_CAMERA_QUERY_BYTES) {
      throw new TypeError("authored camera snapshot byte cap must be an integer from 0 to 2097152");
    }
    const packet = this.#raw.model_authored_camera_snapshot(this.#id, maxBytes);
    assertEngineLive(this.#raw);
    return authoredCameras(packet, maxBytes);
  }

  /**
   * An owned snapshot of a live imported morph node's current weights in
   * authored target order. Also available for skinned nodes or during playback.
   */
  getMorphWeights(nodeId: NodeId): Float32Array {
    assertEngineLive(this.#raw);
    return this.#raw.model_morph_weights(this.#id, checkId("nodeId", nodeId));
  }

  /**
   * Manually edits the selected imported unskinned position-only morph node.
   * Supply one finite weight in [0, 1] per target, with no active or fading
   * model action. All validation precedes the write; no rendering, shared
   * geometry change, authored-rest change or clip rewrite takes place.
   */
  setMorphWeights(nodeId: NodeId, weights: Float32Array | readonly number[]): this {
    assertEngineLive(this.#raw);
    const node = checkId("nodeId", nodeId);
    const source = localTypedView(weights, "Float32Array") ??
      (Array.isArray(weights) ? weights : null);
    if (source === null) {
      throw new TypeError("`weights` must be a Float32Array or an array of numbers");
    }
    const count = source.length;
    // An authored target array cannot exceed the existing 500,000 glTF
    // JSON-entry import budget. Bound even a hostile array before allocation.
    if (!Number.isSafeInteger(count) || count < 0 || count > 500_000) {
      throw new TypeError("invalid morph weight array length");
    }
    const snapshot = new Float32Array(count);
    for (let i = 0; i < count; i++) {
      const value = source[i];
      if (typeof value !== "number" || !Number.isFinite(value) || value < 0 || value > 1) {
        throw new TypeError(`weights[${i}] must be a finite number in [0, 1]`);
      }
      snapshot[i] = value;
    }
    // Caller getters can dispose the engine. Do not invoke WASM afterward.
    assertEngineLive(this.#raw);
    this.#raw.set_model_morph_weights(this.#id, node, snapshot);
    return this;
  }

  /**
   * Plays a clip by name or number, the first one by default, in place of the one that plays.
   * It moves in `engine.update(dt)`, which `engine.animate()` calls.
   * The clock is clamped or wrapped by the loop mode before posing. An
   * invalid sample leaves the preceding animation and pose unchanged.
   */
  play(clip: string | number = 0, options: PlayOptions = {}): this {
    assertEngineLive(this.#raw);
    checkOptions("play", options, PLAY_KEYS);
    const { loop = "repeat", speed = 1, time = 0, fade = 0 } = options;
    const index = typeof clip === "number" ? clip : this.clips.findIndex(({ name }) => name === clip);
    if (!Number.isInteger(index) || index < 0 || index >= this.clips.length) {
      const names = this.clips.map(({ name }) => JSON.stringify(name)).join(", ");
      throw new RangeError(`clip ${JSON.stringify(clip)} is not in the model, it has ${names || "none"}`);
    }
    if (typeof loop !== "string") {
      throw new TypeError("`loop` must be repeat, once or pingpong");
    }
    const rate = checkNumber("speed", speed), at = checkNumber("time", time), transition = checkNumber("fade", fade);
    assertEngineLive(this.#raw);
    this.#raw.play_clip_at(this.#id, index, loop, rate, at, transition);
    return this;
  }

  /** Stops, and returns to the pose of the file over `fade` seconds. */
  stop(fade = 0): this {
    assertEngineLive(this.#raw);
    const duration = checkNumber("fade", fade);
    assertEngineLive(this.#raw);
    this.#raw.stop_clips(this.#id, duration);
    return this;
  }

  /**
   * Owned retained animation actions in native list order, including zero-weight
   * incoming and still-fading outgoing actions. Pass an explicit primitive
   * integer cap in [0, 4096]; a shorter cap is rejected, never truncated.
   * This snapshot is read-only and does not render, advance clocks or normalize
   * weights. The existing playing, time and speed accessors are unchanged.
   */
  getAnimationActions(maxActions: number): readonly ModelAnimationAction[] {
    assertEngineLive(this.#raw);
    if (typeof maxActions !== "number" || !Number.isInteger(maxActions) ||
        maxActions < 0 || maxActions > MODEL_ACTION_CAP) {
      throw new TypeError("model animation action cap must be an integer from 0 to 4096");
    }
    const packet = this.#raw.model_action_snapshot(this.#id, maxActions);
    assertEngineLive(this.#raw);
    return modelAnimationActions(packet, maxActions);
  }

  /** Clip that plays, or `null`. One that has reached its end still counts. */
  get playing(): ClipInfo | null {
    assertEngineLive(this.#raw);
    const [index] = this.#raw.clip_state(this.#id);
    return index === undefined ? null : this.clips[index];
  }

  /** Playback clock in seconds (pingpong spans two clip durations), 0 without a playing clip. */
  get time(): number {
    assertEngineLive(this.#raw);
    return this.#raw.clip_state(this.#id)[1] ?? 0;
  }

  /**
   * Jumps to a finite time, clamped or wrapped by its loop mode.
   * Throws when no clip plays or the sample is invalid; a rejection changes nothing.
   */
  set time(seconds: number) {
    assertEngineLive(this.#raw);
    const time = checkNumber("time", seconds), speed = this.speed;
    assertEngineLive(this.#raw);
    this.#raw.set_clip_state(this.#id, time, speed);
  }

  /** Speed of the clip that plays. 0 pauses it. */
  get speed(): number {
    assertEngineLive(this.#raw);
    return this.#raw.clip_state(this.#id)[2] ?? 0;
  }

  /** Changes the speed. Throws when no clip plays. */
  set speed(factor: number) {
    assertEngineLive(this.#raw);
    const time = this.time, speed = checkNumber("speed", factor);
    assertEngineLive(this.#raw);
    this.#raw.set_clip_state(this.#id, time, speed);
  }

  /**
   * Removes the model from the scene and frees its geometries, materials and textures, except
   * what other nodes show. A mesh moved outside the model stays, but no longer
   * deforms with skin joints owned by this model.
   */
  remove(): void {
    assertEngineLive(this.#raw);
    const root = this.root;
    assertEngineLive(this.#raw);
    this.#raw.remove_node(root);
  }
}

/** Loads models, `engine.models`. */
export class Models {
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
    this.raw = raw;
  }

  private place(
    options: ModelOptions,
    load: (name: string, lights: boolean, ordinal?: number, scene?: number) => number,
    check: () => void = () => assertEngineLive(this.raw),
    readVariant = false,
  ): Model {
    check();
    checkOptions("model", options, MODEL_KEYS);
    // The synchronous path captures its selector here, before placement and
    // parent validation. Async paths have already captured it at preflight.
    const scene = readVariant ? authoredSceneOrdinal(options, check) : undefined;
    const selected = readVariant && scene === undefined ? options.materialVariant : undefined;
    check();
    const ordinal = variantOrdinal(selected);
    const { parent, trs, visible } = placement(this.raw, options);
    const name = options.name ?? "model", lights = options.lights ?? true;
    check();
    // Reject retired parents before allocating/adopting the asset and its lights.
    if (parent !== undefined) this.raw.node_name(parent);
    // No await or progress callback between the final owner/abort check and adoption.
    check();
    const model = new Model(this.raw, load(name, lights, ordinal, scene));
    const { root } = model;
    try {
      this.raw.set_node_parent(root, parent, false);
      const [x, y, z, qx, qy, qz, qw, sx, sy, sz] = trs;
      this.raw.set_node_transform(root, x, y, z, qx, qy, qz, qw, sx, sy, sz);
      this.raw.set_node_visible(root, visible);
    } catch (error) {
      model.remove();
      throw error;
    }
    return model;
  }

  /**
   * Reads ordered authored material variant names from JSON glTF or GLB bytes.
   * Duplicate and empty names are preserved; ordinary assets return an empty
   * list. This validates metadata only, without resolving dependencies or
   * creating a model (not a full resource/accessor validation).
   */
  inspectMaterialVariants(data: FileData): readonly string[] {
    assertEngineLive(this.raw);
    const bytes = sourceFileBytes(data);
    assertEngineLive(this.raw);
    return this.raw.gltf_material_variant_names(bytes);
  }

  /**
   * Synchronously adopts a static UTF-8 OBJ from local bytes and a genuine
   * caller-owned Map of exact MTL/image names to bytes. No fetch/path lookup.
   * Caps: 16 MiB source, 32 MiB all supplied sidecars, 256 keys, 64 KiB total
   * key UTF-8 bytes and 4 KiB per key; native decoded-view limits also apply.
   * The caller may reuse all bytes after return. The model owns its resources.
   */
  loadObj(data: FileData, sidecars: ReadonlyMap<string, FileData> = new Map(), options: ObjModelOptions = {}): Model {
    assertEngineLive(this.raw);
    const placed = objPlacement(options);
    assertEngineLive(this.raw);
    const source = new Uint8Array(sourceFileBytes(data, OBJ_SOURCE_BYTES));
    const packed = packedObjSidecars(sidecars);
    assertEngineLive(this.raw);
    return this.place({ ...placed, lights: false }, name => {
      assertEngineLive(this.raw);
      return this.raw.load_obj(source, ...packed, name);
    });
  }

  /** Adds a standalone binary glTF file to the scene. Images inside may be PNG, JPEG or WebP. */
  loadGlb(data: FileData, options: ModelOptions = {}): Model {
    return this.place(options, (name, lights, ordinal, scene) => {
      const bytes = sourceFileBytes(data);
      assertEngineLive(this.raw);
      if (scene !== undefined) return this.raw.load_glb_scene(bytes, new Map(), name, lights, scene);
      return ordinal === undefined ? this.raw.load_glb(bytes, name, lights)
        : this.raw.load_glb_variant(bytes, new Map(), name, lights, ordinal);
    }, undefined, true);
  }

  private async loadJson(
    text: string,
    options: ModelOptions,
    transfer: AssetTransfer,
    read: (uri: string) => Promise<Uint8Array | null>,
    ordinal: number | undefined,
    scene: number | undefined,
  ): Promise<Model> {
    transfer.check();
    let names: string[];
    try {
      // Shared native manifest validation, not a separate JavaScript schema or
      // extension allowlist. Do not start sidecars for rejected documents.
      names = scene !== undefined ? this.raw.gltf_scene_dependency_names(text, scene)
        : ordinal === undefined ? this.raw.gltf_dependency_names(text)
        : this.raw.gltf_variant_dependency_names(text, ordinal);
    } catch (error) {
      // The native AssetError::Decode display category is only reached after
      // its metadata budget check. Preserve the old SyntaxError for malformed
      // JSON; never reparse a Limit, Unsupported or Invalid failure in JS.
      if (error instanceof Error && error.message.startsWith("decoding failed: ")) JSON.parse(text);
      throw error;
    }
    const files = await transfer.dependencies(names, read);
    transfer.beforeImport();
    return this.place(options, (name, lights) => scene !== undefined
      ? this.raw.load_gltf_scene(text, files, name, lights, scene)
      : ordinal === undefined ? this.raw.load_gltf(text, files, name, lights)
      : this.raw.load_gltf_variant(text, files, name, lights, ordinal), () => transfer.check());
  }

  /**
   * Adds a `.gltf` file, as text or as parsed JSON, to the scene. `resolve` gets each unique
   * external URI as the file spells it. Without it only embedded data works. Transport limits
   * apply to source and returned bytes; a custom resolver owns its own I/O and cancellation.
   */
  async loadGltf(
    json: string | object,
    resolve: FileResolver = () => null,
    options: ModelOptions = {},
    transport: AssetTransportOptions = {},
  ): Promise<Model> {
    checkOptions("model", options, MODEL_KEYS);
    const transfer = new AssetTransfer(transport, () => assertEngineLive(this.raw));
    return transfer.run(async () => {
      const scene = authoredSceneOrdinal(options, () => transfer.check());
      const text = typeof json === "string" ? json : JSON.stringify(json);
      transfer.sourceText(text);
      transfer.check();
      const selected = scene === undefined ? options.materialVariant : undefined;
      transfer.check();
      const ordinal = variantOrdinal(selected);
      return this.loadJson(text, options, transfer, uri => transfer.resolveDependency(uri, resolve), ordinal, scene);
    });
  }

  /**
   * Downloads a `.glb` or `.gltf`, with bounded external reads relative to its final URL
   * after redirects. A relative initial URL uses the document base or worker script URL;
   * in other environments, pass an absolute URL. Optional cancellation applies before adoption.
   */
  async load(url: string | URL, options: ModelOptions = {}, transport: AssetTransportOptions = {}): Promise<Model> {
    checkOptions("model", options, MODEL_KEYS);
    const transfer = new AssetTransfer(transport, () => assertEngineLive(this.raw));
    return transfer.run(async () => {
      const scene = authoredSceneOrdinal(options, () => transfer.check());
      const base = new URL(url, modelUrlBase());
      const { response, bytes } = await transfer.fetchSource(base);
      // Keep the caller-visible name based on the originally requested URL.
      // Read the known options at the same point after fetching, including
      // structurally typed getters that a spread would silently omit.
      checkOptions("model", options, MODEL_KEYS);
      const { name, parent, position, rotation, euler, scale, visible, lights } = options;
      const materialVariant = scene === undefined ? options.materialVariant : undefined;
      transfer.check();
      const ordinal = variantOrdinal(materialVariant);
      const named: ModelOptions = {
        name: name ?? (base.pathname.split("/").pop() || "model"),
        parent, position, rotation, euler, scale, visible, lights,
      };
      // RFC 3986 §5.1.3: after redirects the final retrieval URI is the
      // base for relative references. A synthetic Response may have no URL.
      const sidecarBase = response.url || base;
      const read = (uri: string) => transfer.fetchDependency(new URL(uri, sidecarBase), uri);
      if (String.fromCharCode(...bytes.subarray(0, 4)) === "glTF") {
        transfer.check();
        const names = scene !== undefined ? this.raw.glb_scene_dependency_names(bytes, scene)
          : ordinal === undefined ? this.raw.glb_dependency_names(bytes)
          : this.raw.glb_variant_dependency_names(bytes, ordinal);
        // Keep the standalone GLB progress sequence and synchronous import path.
        if (names.length === 0) {
          transfer.beforeImport();
          return this.place(named, (name, lights) => scene !== undefined
            ? this.raw.load_glb_scene(bytes, new Map(), name, lights, scene)
            : ordinal === undefined ? this.raw.load_glb(bytes, name, lights)
            : this.raw.load_glb_variant(bytes, new Map(), name, lights, ordinal), () => transfer.check());
        }
        const files = await transfer.dependencies(names, read);
        transfer.beforeImport();
        return this.place(named, (name, lights) => scene !== undefined
          ? this.raw.load_glb_scene(bytes, files, name, lights, scene)
          : ordinal === undefined ? this.raw.load_glb_with(bytes, files, name, lights)
          : this.raw.load_glb_variant(bytes, files, name, lights, ordinal), () => transfer.check());
      }
      const text = transfer.decodeSourceJson(bytes);
      return this.loadJson(text, named, transfer, read, ordinal, scene);
    });
  }
}
