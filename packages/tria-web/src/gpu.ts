/**
 * `@tria-rs/web/gpu`: the same engine as `@tria-rs/web` with a WebGPU and WebGL2 renderer.
 *
 * It is a WebAssembly module of its own, so import engine and renderer both from here.
 */
import init, {
  initSync,
  GpuRenderer as RawRenderer,
  TriaEngine as RawEngine,
  tria_wasm_version,
  wasm_memory,
  type InitInput,
} from "../wasm/tria_wasm_gpu.js";

import { EngineBase, assertEngineLive } from "./engine.ts";
import { registerRendererOwner, stopRendererLoops } from "./controls.ts";
import { checkViewportDimensions } from "./options.ts";
import { Models } from "./models.ts";
import { placeLargeBuffers } from "./webgl-buffers.ts";
import { SplatWorker } from "./splat-worker.ts";
import { drawToCanvas, type CanvasTarget } from "./webgl-canvas.ts";
import type { GpuBackend, GpuRendererOptions, GpuRendererState, GpuStats } from "./types.ts";

export { FrameLoop, OrbitControls } from "./controls.ts";
export {
  Camera,
  EngineBase,
  Geometries,
  Lights,
  Materials,
  Particles,
  Physics,
  PostProcess,
  Scene,
  ShaderGraph,
  Splats,
  Textures,
} from "./engine.ts";
export { Model, Models } from "./models.ts";
export { rgb } from "./options.ts";
export type * from "./types.ts";

let initialized = false;
let initializing: Promise<void> | null = null;

/**
 * Initializes the WebAssembly module with the GPU renderer (browser or bundler).
 * Concurrent calls share the first initialization; later calls are no-ops.
 */
export function initTria(moduleOrPath?: InitInput): Promise<void> {
  if (initialized) return Promise.resolve();
  // wasm-bindgen's generated initializer is not single-flight. A second completion
  // would replace its heap and invalidate every engine created in the meantime.
  initializing ??= init(moduleOrPath === undefined ? undefined : { module_or_path: moduleOrPath })
    .then(() => { initialized = true; })
    .finally(() => { initializing = null; });
  return initializing;
}

/**
 * Initializes the module synchronously from compiled bytes or a `WebAssembly.Module`.
 * Throws if asynchronous initialization is already pending; await `initTria()` instead.
 */
export function initTriaSync(moduleBytes: BufferSource | WebAssembly.Module): void {
  if (initialized) return;
  if (initializing) throw new Error("Asynchronous Tria initialization is in progress; await initTria()");
  initSync({ module: moduleBytes });
  initialized = true;
}

/** Returns the compiled Rust `tria-wasm` crate version. */
export function version(): string {
  return tria_wasm_version();
}

const rawEngines = new WeakMap<EngineBase, RawEngine>();

/** The engine of `@tria-rs/web`, in the module that {@link GpuRenderer} can draw. */
export class TriaEngine extends EngineBase {
  /** glTF and GLB models. */
  public readonly models: Models;

  constructor(width: number, height: number) {
    checkViewportDimensions(width, height);
    const raw = new RawEngine(width, height);
    super(raw, wasm_memory);
    this.models = new Models(raw);
    rawEngines.set(this, raw);
  }
}

/**
 * An error of the GPU renderer. Branch on `code`, not on the text:
 *
 * - `not_initialized`: `initTria()` was not called.
 * - `invalid_canvas`, `invalid_options`, `invalid_size`: wrong arguments.
 * - `no_backend`: neither WebGPU nor WebGL2 could start, the message has both reasons.
 * - `adapter_unavailable`, `device_unavailable`, `canvas_unavailable`: the chosen backend
 *   could not start.
 * - `canvas_in_use`: another renderer still owns this canvas.
 * - `device_lost`: the GPU device or context is gone, see {@link GpuRenderer.restore}.
 * - `freed`: the renderer was used after `free()`.
 * - `gpu_error`: the browser reported an error while drawing.
 */
export class TriaGpuError extends Error {
  /** Stable name of the problem. */
  readonly code: string;
  constructor(code: string, message: string, options?: ErrorOptions) {
    super(message, options);
    this.name = "TriaGpuError";
    this.code = code;
  }
}

function toGpuError(error: unknown): TriaGpuError {
  if (error instanceof TriaGpuError) return error;
  const message = error instanceof Error ? error.message : String(error);
  const code = (error as { code?: unknown } | null)?.code;
  return new TriaGpuError(typeof code === "string" ? code : "gpu_error", message, { cause: error });
}

const MAX_U32 = 0xffffffff;
type GpuCanvas = HTMLCanvasElement | OffscreenCanvas;
// Claim pending and live owners. A released stale owner's cleanup must not release
// a new owner's reservation, so use an identity token rather than only a WeakSet.
const canvasOwners = new WeakMap<GpuCanvas, object>();

function releaseCanvas(canvas: GpuCanvas, claim: object): void {
  if (canvasOwners.get(canvas) === claim) canvasOwners.delete(canvas);
}

function checkSize(width: number, height: number): void {
  if (!Number.isInteger(width) || !Number.isInteger(height) || width < 0 || height < 0 || width > MAX_U32 || height > MAX_U32) {
    throw new TriaGpuError(
      "invalid_size",
      `size is ${width} x ${height}, expected whole numbers of physical pixels in [0, 4294967295]`,
    );
  }
}

/** A device that is lost this often without drawing in between is given up. */
const MAX_LOSSES = 3;
/** Frames after which a restored device counts as healthy. */
const HEALTHY_FRAMES = 60;

/**
 * Draws a {@link TriaEngine} on a canvas with WebGPU, or with WebGL2 where the browser has
 * no WebGPU.
 *
 * A canvas keeps its first context type for good: do not call `getContext` on it yourself.
 */
export class GpuRenderer {
  /** Where it draws. */
  readonly canvas: HTMLCanvasElement | OffscreenCanvas;
  /** The API in use. */
  readonly backend: GpuBackend;
  /** Why WebGPU was not used in the `"auto"` mode, or `null`. */
  readonly fallbackReason: TriaGpuError | null;

  readonly #target: CanvasTarget | null = null;
  #raw: RawRenderer | null;
  #claim: object;
  #label: string;
  #options: GpuRendererOptions;
  #state: GpuRendererState = "ready";
  #error: TriaGpuError | null = null;
  #restoring: Promise<void> | null = null;
  #size: [number, number];
  #losses = 0;
  #frames = 0;
  #splats: SplatWorker | null = null;

  private constructor(
    canvas: HTMLCanvasElement | OffscreenCanvas,
    backend: GpuBackend,
    raw: RawRenderer,
    size: [number, number],
    options: GpuRendererOptions,
    fallbackReason: TriaGpuError | null,
    claim: object,
  ) {
    this.canvas = canvas;
    this.backend = backend;
    this.fallbackReason = fallbackReason;
    this.#raw = raw;
    this.#claim = claim;
    this.#label = raw.label();
    this.#options = options;
    this.#size = size;
    if (backend === "webgl2") {
      const gl = (canvas as HTMLCanvasElement).getContext("webgl2");
      if (gl) this.#target = drawToCanvas(gl);
      canvas.addEventListener("webglcontextlost", this.#onContextLost);
      canvas.addEventListener("webglcontextrestored", this.#onContextRestored);
    }
    registerRendererOwner(this);
  }

  /**
   * Opens the GPU for `canvas` at its current `width` and `height` in physical pixels.
   * Call `initTria()` first. Without waiting for it the page starts sooner: the browser opens
   * the GPU while the module is on its way. Rejects with a {@link TriaGpuError}.
   * The canvas has one live owner; free the first renderer before reopening it.
   */
  static async create(
    canvas: HTMLCanvasElement | OffscreenCanvas,
    options: GpuRendererOptions = {},
  ): Promise<GpuRenderer> {
    if (!initialized && !initializing) {
      throw new TriaGpuError("not_initialized", "call initTria() before GpuRenderer.create()");
    }
    if (typeof (canvas as Partial<HTMLCanvasElement> | null)?.getContext !== "function") {
      throw new TriaGpuError(
        "invalid_canvas",
        "GpuRenderer.create() needs an HTMLCanvasElement or an OffscreenCanvas",
      );
    }
    const { backend = "auto" } = options;
    const { splatSorting = "frame" } = options;
    if (splatSorting !== "frame" && splatSorting !== "worker") {
      throw new TriaGpuError(
        "invalid_options",
        `unknown splatSorting \`${String(splatSorting)}\`, use frame or worker`,
      );
    }
    if (backend !== "auto" && backend !== "webgpu" && backend !== "webgl2") {
      throw new TriaGpuError(
        "invalid_options",
        `unknown backend \`${String(backend)}\`, use auto, webgpu or webgl2`,
      );
    }
    const size: [number, number] = [canvas.width, canvas.height];
    checkSize(...size);
    if (canvasOwners.has(canvas)) {
      throw new TriaGpuError("canvas_in_use", "another GpuRenderer owns this canvas");
    }
    const claim = {};
    canvasOwners.set(canvas, claim);
    try {
      // Options are fixed at creation, including across an asynchronous open or
      // fallback and later restores. Read explicitly so inherited choices work;
      // keep the caller's reusable object separate from this renderer's choices.
      const creationOptions: GpuRendererOptions = {
        backend,
        samples: options.samples,
        shadowMapSize: options.shadowMapSize,
        autoRestore: options.autoRestore,
        onLost: options.onLost,
        onRestored: options.onRestored,
        splatSorting: options.splatSorting,
        onSplatsSorted: options.onSplatsSorted,
      };
      let reason: TriaGpuError | null = null;
      if (initializing) {
        wake(canvas, backend);
        await initializing;
      }
      if (backend !== "webgl2") {
        try {
          const raw = await open(canvas, "webgpu", size, creationOptions);
          return new GpuRenderer(canvas, "webgpu", raw, size, creationOptions, null, claim);
        } catch (error) {
          reason = toGpuError(error);
          // Wrong arguments are as wrong for WebGL2.
          if (backend === "webgpu" || reason.code.startsWith("invalid_")) throw reason;
        }
      }
      try {
        const raw = await open(canvas, "webgl2", size, creationOptions);
        return new GpuRenderer(canvas, "webgl2", raw, size, creationOptions, reason, claim);
      } catch (error) {
        const second = toGpuError(error);
        if (!reason) throw second;
        throw new TriaGpuError(
          "no_backend",
          `no GPU backend could start. WebGPU: ${reason.message}. WebGL2: ${second.message}`,
          { cause: second },
        );
      }
    } catch (error) {
      releaseCanvas(canvas, claim);
      throw error;
    }
  }

  /** Backend and quality tier in words, for example `WebGPU · 4× MSAA`. */
  get label(): string {
    return this.#label;
  }

  /** `"ready"`, `"lost"`, `"restoring"` or `"freed"`. */
  get state(): GpuRendererState {
    return this.#state;
  }

  /** Why the renderer is not ready, or `null`. */
  get error(): TriaGpuError | null {
    return this.#error;
  }

  /** Canvas width in physical pixels. */
  get width(): number {
    return this.#size[0];
  }

  /** Canvas height in physical pixels. */
  get height(): number {
    return this.#size[1];
  }

  /**
   * Resizes the canvas in physical pixels, that is CSS size times `devicePixelRatio`.
   * A zero side pauses drawing, for example while the canvas is hidden.
   */
  resize(width: number, height: number): this {
    this.#checkFreed();
    checkSize(width, height);
    // While the device is away the size waits for the restore.
    if (this.#raw) {
      try {
        this.#raw.resize(width, height);
      } catch (error) {
        const known = toGpuError(error);
        if (known.code !== "device_lost") throw known;
        // Commit this accepted request before the loss callback. A resize
        // made inside onLost is newer and must not be overwritten on return.
        this.#size = [width, height];
        this.#lose(known);
        return this;
      }
    }
    this.#size = [width, height];
    return this;
  }

  /**
   * Draws the engine's scene with its camera. The engine takes the size of the canvas, so
   * the aspect ratio and `engine.pick()` fit the picture.
   *
   * Returns `null` when no frame was drawn: a zero size, a busy surface, or a lost device
   * that is being restored. Throws `device_lost` if nothing is going to restore it.
   * Rejects a disposed engine without affecting the renderer or other live engines.
   */
  render(engine: TriaEngine): GpuStats | null {
    this.#checkFreed();
    const raw = rawEngines.get(engine);
    if (!raw) {
      throw new TypeError(
        "GpuRenderer.render() needs a TriaEngine from @tria-rs/web/gpu, the one of @tria-rs/web is another module",
      );
    }
    assertEngineLive(raw);
    if (!this.#raw) return this.#skipOrThrow();
    let stats: Float64Array;
    try {
      stats = this.#draw(this.#raw, raw);
    } catch (error) {
      const known = toGpuError(error);
      if (known.code !== "device_lost") throw known;
      this.#lose(known);
      return this.#skipOrThrow();
    }
    if (stats.length === 0) return null;
    this.#sortSplats();
    this.#frames += 1;
    if (this.#frames === HEALTHY_FRAMES) this.#losses = 0;
    return {
      instances: stats[0],
      triangles: stats[1],
      drawCalls: stats[2],
      shadowDrawCalls: stats[3],
      residentMeshes: stats[4],
      residentTextures: stats[5],
    };
  }

  /** The canvas is out of the way again when this returns or throws, before any callback runs. */
  #draw(renderer: RawRenderer, engine: RawEngine): Float64Array {
    this.#target?.begin();
    try {
      return renderer.render(engine, this.#target !== null);
    } finally {
      this.#target?.end();
    }
  }

  /** Sorts for the next frames on another thread, where that was asked for. */
  #sortSplats(): void {
    const raw = this.#raw;
    if (!raw || this.#options.splatSorting !== "worker") return;
    if (!this.#splats) {
      // Without a worker, as where the page forbids it, frames sort their splats as ever.
      this.#splats = new SplatWorker(() => this.#raw?.sort_splats_elsewhere(false));
      this.#splats.work(raw);
    }
    const axis = raw.splat_sort();
    if (axis.length === 0) return;
    this.#splats.sort(raw.splat_sort_cloud(), axis, () => raw.splat_centers(), (order) => {
      // After a loss the order belongs to nothing any more.
      if (this.#raw === raw && raw.bring_splat_order(order)) this.#options.onSplatsSorted?.();
    });
  }

  /**
   * Opens the GPU again after a loss, on the same canvas and backend. The scene lives in
   * the engine, so the next `render()` uploads it. This runs by itself unless `autoRestore`
   * is false. WebGL2 can only be restored after the browser gave the context back.
   */
  restore(): Promise<void> {
    if (this.#state === "ready") return Promise.resolve();
    this.#restoring ??= this.#open().finally(() => {
      this.#restoring = null;
      if (this.backend === "webgl2" && this.#isFreed()) releaseCanvas(this.canvas, this.#claim);
    });
    return this.#restoring;
  }

  /** Releases GPU resources and immediately stops loops using this renderer.
   * The canvas stays bound to its backend. */
  free(): void {
    if (this.#isFreed()) return;
    this.canvas.removeEventListener("webglcontextlost", this.#onContextLost);
    this.canvas.removeEventListener("webglcontextrestored", this.#onContextRestored);
    this.#raw?.free();
    this.#raw = null;
    this.#state = "freed";
    this.#splats?.end();
    // WebGL2 recovery can touch the shared context before the raw open resolves. Keep
    // its claim until the canceled restoration drains. WebGPU restore is suspended,
    // so it can never configure the replacement owner's canvas (see #open).
    if (this.backend !== "webgl2" || !this.#restoring) releaseCanvas(this.canvas, this.#claim);
    stopRendererLoops(this);
  }

  async #open(): Promise<void> {
    this.#checkFreed();
    if (this.backend === "webgl2" && contextIsLost(this.canvas)) {
      throw new TriaGpuError(
        "device_lost",
        "the browser has not given the WebGL2 context back, wait for its webglcontextrestored event",
      );
    }
    this.#state = "restoring";
    const size = this.#size;
    const staged = this.backend === "webgpu";
    let raw: RawRenderer | undefined;
    try {
      // A WebGPU device request can finish after free() and a new renderer may already
      // own this canvas. Create the replacement suspended so the async open cannot
      // configure the canvas; only bind it after verifying this owner is still live.
      raw = await open(this.canvas, this.backend, staged ? [0, 0] : size, this.#options);
      if (this.#isFreed()) throw freedError();
      // A late GL2 request must also succeed before publishing this owner as ready.
      // Keep native size errors inside the restoration failure handler.
      if (staged || size !== this.#size) raw.resize(...this.#size);
    } catch (error) {
      raw?.free();
      const known = toGpuError(error);
      if (!this.#isFreed()) {
        this.#state = "lost";
        this.#error = known;
      }
      throw known;
    }
    this.#raw = raw;
    this.#splats?.work(raw);
    this.#label = raw.label();
    this.#state = "ready";
    this.#error = null;
    this.#frames = 0;
    this.#options.onRestored?.();
  }

  #lose(error: TriaGpuError): void {
    if (this.#state !== "ready") return;
    // Handles of a lost device are of no use, and freeing them is safe.
    this.#raw?.free();
    this.#raw = null;
    this.#state = "lost";
    this.#error = error;
    this.#losses += 1;
    // WebGL2 comes back with an event of its own.
    if (this.backend === "webgpu") this.#restoreUnasked();
    this.#options.onLost?.(error);
  }

  #willRestore(): boolean {
    return (this.#options.autoRestore ?? true) && this.#losses <= MAX_LOSSES;
  }

  #restoreUnasked(): void {
    // A failure stays in `error` and is thrown by the next render().
    if (this.#willRestore()) this.restore().catch(() => undefined);
  }

  #skipOrThrow(): null {
    const waiting =
      this.#state === "restoring" ||
      (this.backend === "webgl2" && this.#willRestore() && this.#error?.code === "device_lost");
    if (waiting || !this.#error) return null;
    throw this.#error;
  }

  #isFreed(): boolean {
    return this.#state === "freed";
  }

  #checkFreed(): void {
    if (this.#isFreed()) throw freedError();
  }

  #onContextLost = (event: Event): void => {
    // Without this the browser never restores the context.
    event.preventDefault();
    this.#lose(new TriaGpuError("device_lost", "the browser took the WebGL2 context"));
  };

  #onContextRestored = (): void => {
    this.#restoreUnasked();
  };
}

function freedError(): TriaGpuError {
  return new TriaGpuError("freed", "this GpuRenderer was freed");
}

function contextIsLost(canvas: HTMLCanvasElement | OffscreenCanvas): boolean {
  const gl = (canvas as HTMLCanvasElement).getContext("webgl2");
  return gl?.isContextLost() ?? false;
}

interface Gpus {
  gpu?: { requestAdapter(options: { powerPreference: string }): Promise<unknown> };
}

/** Lets the browser start the GPU, which takes it longer than all the rest. */
function wake(canvas: HTMLCanvasElement | OffscreenCanvas, backend: "auto" | GpuBackend): void {
  const gpu = (globalThis.navigator as Gpus | undefined)?.gpu;
  if (gpu && backend !== "webgl2") gpu.requestAdapter({ powerPreference: "high-performance" }).catch(() => undefined);
  // With the attributes that the engine asks for: the first call decides.
  else if (backend !== "webgpu") (canvas as HTMLCanvasElement).getContext("webgl2", { antialias: false });
}

async function open(
  canvas: HTMLCanvasElement | OffscreenCanvas,
  backend: GpuBackend,
  [width, height]: [number, number],
  { samples = 4, shadowMapSize = 0 }: GpuRendererOptions,
): Promise<RawRenderer> {
  if (!Number.isInteger(shadowMapSize) || shadowMapSize < 0 || shadowMapSize > MAX_U32) {
    throw new TriaGpuError(
      "invalid_options",
      `\`shadowMapSize\` is ${String(shadowMapSize)}, expected a whole number of texels in [0, 4294967295]`,
    );
  }
  if (samples !== 1 && samples !== 4) {
    throw new TriaGpuError("invalid_options", "`samples` must be 1 or 4");
  }
  const raw = await RawRenderer.create(canvas, backend, width, height, samples, shadowMapSize);
  // The context exists by now, so this returns the same one.
  if (backend === "webgl2") placeLargeBuffers((canvas as HTMLCanvasElement).getContext("webgl2"));
  return raw;
}
