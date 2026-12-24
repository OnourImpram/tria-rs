/** glTF and GLB models with their animations. */
import type { TriaEngine as RawEngine } from "../wasm/tria_wasm_gpu.js";
import { NODE_KEYS, placement } from "./engine.ts";
import { fetchBytes, fetchResponse } from "./images.ts";
import { arrayBufferBytes, localTypedView } from "./views.ts";
import { checkNumber, checkOptions, type Keys } from "./options.ts";
import type {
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

function bytesOf(data: FileData): Uint8Array {
  const bytes = localTypedView(data, "Uint8Array") ?? arrayBufferBytes(data);
  if (bytes) return bytes;
  throw new TypeError("expected the bytes of the file as an ArrayBuffer or Uint8Array");
}

/**
 * A loaded model. Its nodes are part of `engine.scene`, so move it with
 * `engine.scene.setPosition(model.root, ...)`.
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
    return this.#raw.find_nodes(name, this.root)[0];
  }

  /** First still-live material with this name in the file; undefined if none remains. */
  material(name: string): MaterialId | undefined {
    const index = this.#raw.model_material_names(this.#id).indexOf(name);
    return index < 0 ? undefined : this.#raw.model_materials(this.#id)[index];
  }

  /**
   * Plays a clip by name or number, the first one by default, in place of the one that plays.
   * It moves in `engine.update(dt)`, which `engine.animate()` calls.
   * The clock is clamped or wrapped by the loop mode before posing. An
   * invalid sample leaves the preceding animation and pose unchanged.
   */
  play(clip: string | number = 0, options: PlayOptions = {}): this {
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
    this.#raw.play_clip_at(this.#id, index, loop,
      checkNumber("speed", speed), checkNumber("time", time), checkNumber("fade", fade));
    return this;
  }

  /** Stops, and returns to the pose of the file over `fade` seconds. */
  stop(fade = 0): this {
    this.#raw.stop_clips(this.#id, checkNumber("fade", fade));
    return this;
  }

  /** Clip that plays, or `null`. One that has reached its end still counts. */
  get playing(): ClipInfo | null {
    const [index] = this.#raw.clip_state(this.#id);
    return index === undefined ? null : this.clips[index];
  }

  /** Playback clock in seconds (pingpong spans two clip durations), 0 without a playing clip. */
  get time(): number {
    return this.#raw.clip_state(this.#id)[1] ?? 0;
  }

  /**
   * Jumps to a finite time, clamped or wrapped by its loop mode.
   * Throws when no clip plays or the sample is invalid; a rejection changes nothing.
   */
  set time(seconds: number) {
    this.#raw.set_clip_state(this.#id, checkNumber("time", seconds), this.speed);
  }

  /** Speed of the clip that plays. 0 pauses it. */
  get speed(): number {
    return this.#raw.clip_state(this.#id)[2] ?? 0;
  }

  /** Changes the speed. Throws when no clip plays. */
  set speed(factor: number) {
    this.#raw.set_clip_state(this.#id, this.time, checkNumber("speed", factor));
  }

  /**
   * Removes the model from the scene and frees its geometries, materials and textures, except
   * what other nodes show. A mesh moved outside the model stays, but no longer
   * deforms with skin joints owned by this model.
   */
  remove(): void {
    this.#raw.remove_node(this.root);
  }
}

/** Loads models, `engine.models`. */
export class Models {
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
    this.raw = raw;
  }

  private place(options: ModelOptions, load: (name: string, lights: boolean) => number): Model {
    checkOptions("model", options, MODEL_KEYS);
    const { parent, trs, visible } = placement(this.raw, options);
    // Reject retired parents before allocating/adopting the asset and its lights.
    if (parent !== undefined) this.raw.node_name(parent);
    const model = new Model(this.raw, load(options.name ?? "model", options.lights ?? true));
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

  /** Adds a binary glTF file to the scene. Images inside may be PNG, JPEG or WebP. */
  loadGlb(data: FileData, options: ModelOptions = {}): Model {
    return this.place(options, (name, lights) => this.raw.load_glb(bytesOf(data), name, lights));
  }

  /**
   * Adds a `.gltf` file, as text or as parsed JSON, to the scene. `resolve` gets the name of
   * every buffer and image as the file spells it. Without it only embedded data works.
   */
  async loadGltf(
    json: string | object,
    resolve: FileResolver = () => null,
    options: ModelOptions = {},
  ): Promise<Model> {
    checkOptions("model", options, MODEL_KEYS);
    const text = typeof json === "string" ? json : JSON.stringify(json);
    const document = JSON.parse(text) as {
      buffers?: readonly { uri?: unknown }[];
      images?: readonly { uri?: unknown }[];
    };
    const names = new Set<string>();
    for (const { uri } of [...(document.buffers ?? []), ...(document.images ?? [])]) {
      if (typeof uri === "string" && !uri.startsWith("data:")) names.add(uri);
    }
    const files = new Map<string, Uint8Array>();
    await Promise.all(
      [...names].map(async (uri) => {
        const data = await resolve(uri);
        if (data !== null) files.set(uri, bytesOf(data));
      }),
    );
    return this.place(options, (name, lights) => this.raw.load_gltf(text, files, name, lights));
  }

  /** Downloads a `.glb`, or a `.gltf` with files relative to its final URL after redirects. */
  async load(url: string | URL, options: ModelOptions = {}): Promise<Model> {
    checkOptions("model", options, MODEL_KEYS);
    const page = typeof document === "undefined" ? undefined : document.baseURI;
    const base = new URL(url, page);
    const response = await fetchResponse(base);
    const bytes = new Uint8Array(await response.arrayBuffer());
    // Keep the caller-visible name based on the originally requested URL.
    const named = { name: base.pathname.split("/").pop() || "model", ...options };
    if (String.fromCharCode(...bytes.subarray(0, 4)) === "glTF") return this.loadGlb(bytes, named);
    const text = new TextDecoder().decode(bytes);
    // RFC 3986 §5.1.3: after redirects the final retrieval URI is the
    // base for relative references. A synthetic Response may have no URL.
    const sidecarBase = response.url || base;
    return this.loadGltf(text, (uri) => fetchBytes(new URL(uri, sidecarBase)), named);
  }
}
