/** glTF and GLB models with their animations. */
import type { TriaEngine as RawEngine } from "../wasm/tria_wasm_gpu.js";
import { NODE_KEYS, assertEngineLive, placement } from "./engine.ts";
import { AssetTransfer, sourceFileBytes } from "./asset-transport.ts";
import { checkNumber, checkOptions, type Keys } from "./options.ts";
import type {
  AssetTransportOptions,
  ClipInfo,
  FileData,
  FileResolver,
  MaterialId,
  ModelOptions,
  NodeId,
  PlayOptions,
} from "./types.ts";

const MODEL_KEYS: Keys<ModelOptions> = { ...NODE_KEYS, name: true, lights: true };
const PLAY_KEYS: Keys<PlayOptions> = { loop: true, speed: true, time: true, fade: true };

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
    load: (name: string, lights: boolean) => number,
    check: () => void = () => assertEngineLive(this.raw),
  ): Model {
    check();
    checkOptions("model", options, MODEL_KEYS);
    const { parent, trs, visible } = placement(this.raw, options);
    const name = options.name ?? "model", lights = options.lights ?? true;
    check();
    // Reject retired parents before allocating/adopting the asset and its lights.
    if (parent !== undefined) this.raw.node_name(parent);
    // No await or progress callback between the final owner/abort check and adoption.
    check();
    const model = new Model(this.raw, load(name, lights));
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

  /** Adds a standalone binary glTF file to the scene. Images inside may be PNG, JPEG or WebP. */
  loadGlb(data: FileData, options: ModelOptions = {}): Model {
    return this.place(options, (name, lights) => this.raw.load_glb(sourceFileBytes(data), name, lights));
  }

  private async loadJson(
    text: string,
    options: ModelOptions,
    transfer: AssetTransfer,
    read: (uri: string) => Promise<Uint8Array | null>,
  ): Promise<Model> {
    transfer.check();
    let names: string[];
    try {
      // Shared native manifest validation, not a separate JavaScript schema or
      // extension allowlist. Do not start sidecars for rejected documents.
      names = this.raw.gltf_dependency_names(text);
    } catch (error) {
      // The native AssetError::Decode display category is only reached after
      // its metadata budget check. Preserve the old SyntaxError for malformed
      // JSON; never reparse a Limit, Unsupported or Invalid failure in JS.
      if (error instanceof Error && error.message.startsWith("decoding failed: ")) JSON.parse(text);
      throw error;
    }
    const files = await transfer.dependencies(names, read);
    transfer.beforeImport();
    return this.place(options, (name, lights) => this.raw.load_gltf(text, files, name, lights), () => transfer.check());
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
      const text = typeof json === "string" ? json : JSON.stringify(json);
      transfer.sourceText(text);
      return this.loadJson(text, options, transfer, uri => transfer.resolveDependency(uri, resolve));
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
      const base = new URL(url, modelUrlBase());
      const { response, bytes } = await transfer.fetchSource(base);
      // Keep the caller-visible name based on the originally requested URL.
      // Read the known options at the same point after fetching, including
      // structurally typed getters that a spread would silently omit.
      checkOptions("model", options, MODEL_KEYS);
      const { name, parent, position, rotation, euler, scale, visible, lights } = options;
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
        const names = this.raw.glb_dependency_names(bytes);
        // Keep the standalone GLB progress sequence and synchronous import path.
        if (names.length === 0) {
          transfer.beforeImport();
          return this.place(named, (name, lights) => this.raw.load_glb(bytes, name, lights), () => transfer.check());
        }
        const files = await transfer.dependencies(names, read);
        transfer.beforeImport();
        return this.place(named, (name, lights) => this.raw.load_glb_with(bytes, files, name, lights), () => transfer.check());
      }
      const text = transfer.decodeSourceJson(bytes);
      return this.loadJson(text, named, transfer, read);
    });
  }
}
