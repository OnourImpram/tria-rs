/** Pointer events for the orbit controls in Rust, and the frame loop. */
import type { TriaEngine as RawEngine } from "../wasm/tria_wasm.js";
import { checkNumber, checkOptions, type Keys } from "./options.ts";
import type { OrbitOptions } from "./types.ts";

const ORBIT_KEYS: Keys<OrbitOptions> = {
  smoothing: true,
  autoRotate: true,
  pan: true,
  zoom: true,
  rotate: true,
  minDistance: true,
  maxDistance: true,
  minElevation: true,
  maxElevation: true,
};

/** Pixels of one line of a wheel that counts in lines. */
const LINE = 16;
/** Zoom of one wheel step of 100 pixels is about 5 %. */
const WHEEL_SPEED = 0.0005;

// The native engine has one pointer controller. Keep its DOM owner private so
// replacing a controller cannot let a stale wrapper stop the new native one.
const orbitOwners = new WeakMap<RawEngine, OrbitControls>();

/** Mouse, pen and touch control of a camera. Made by `engine.camera.orbit(element)`. */
export class OrbitControls implements Disposable {
  /** Element that takes the events. */
  readonly element: HTMLElement;
  /** False ignores all input, while a dialog is open for example. */
  enabled = true;
  readonly #raw: RawEngine;
  readonly #options: OrbitOptions;
  readonly #pointers = new Map<number, { x: number; y: number; slide: boolean }>();
  readonly #touchAction: string;
  #disposed = false;

  constructor(raw: RawEngine, element: HTMLElement, options: OrbitOptions) {
    checkOptions("orbit", options, ORBIT_KEYS);
    if (typeof element?.addEventListener !== "function" || typeof element.removeEventListener !== "function" ||
        !element.style) {
      throw new TypeError("`element` is not an element of the page");
    }
    // Validate ordinary JS callers too, before changing either DOM ownership
    // or native controls. Keep event flags on the same admitted snapshot.
    const { pan, zoom, rotate } = options;
    if (pan !== undefined && pan !== false && pan !== "screen" && pan !== "ground") {
      throw new TypeError("'pan' must be screen, ground or false");
    }
    if (zoom !== undefined && typeof zoom !== "boolean") {
      throw new TypeError("'zoom' must be a boolean");
    }
    if (rotate !== undefined && typeof rotate !== "boolean") {
      throw new TypeError("'rotate' must be a boolean");
    }
    const number = (name: keyof OrbitOptions, fallback: number): number =>
      checkNumber(name, (options[name] as number | undefined) ?? fallback);
    const settings = [
      number("smoothing", 0.08),
      number("autoRotate", 0),
      pan === "ground",
      number("minDistance", 0.001),
      number("maxDistance", Infinity),
      number("minElevation", -Math.PI / 2),
      number("maxElevation", Math.PI / 2),
    ] as const;
    this.#raw = raw;
    this.#options = { pan, zoom, rotate };
    this.element = element;
    const previous = orbitOwners.get(raw);
    const shownTouchAction = element.style.touchAction;
    // When reusing the same element, inherit its pre-orbit style rather than
    // remembering the old controller's temporary "none".
    this.#touchAction = previous && previous.element === element ? previous.#touchAction : shownTouchAction;
    try {
      // Otherwise a finger scrolls the page and the browser takes the pointer away.
      element.style.touchAction = "none";
      this.#listen();
      // Native start validates before replacing its current pointer state.
      // Leave the earlier DOM owner in place until this has succeeded, too.
      raw.start_controls(...settings);
    } catch (error) {
      this.#unlisten();
      element.style.touchAction = shownTouchAction;
      throw error;
    }
    if (previous) previous.#detach(previous.element !== element);
    orbitOwners.set(raw, this);
  }

  #listen(): void {
    const { element } = this;
    element.addEventListener("pointerdown", this.#down);
    element.addEventListener("pointermove", this.#move);
    element.addEventListener("pointerup", this.#up);
    element.addEventListener("pointercancel", this.#up);
    element.addEventListener("lostpointercapture", this.#up);
    element.addEventListener("wheel", this.#wheel, { passive: false });
    element.addEventListener("contextmenu", this.#menu);
  }

  #unlisten(): void {
    const { element } = this;
    element.removeEventListener("pointerdown", this.#down);
    element.removeEventListener("pointermove", this.#move);
    element.removeEventListener("pointerup", this.#up);
    element.removeEventListener("pointercancel", this.#up);
    element.removeEventListener("lostpointercapture", this.#up);
    element.removeEventListener("wheel", this.#wheel);
    element.removeEventListener("contextmenu", this.#menu);
  }

  #detach(restoreStyle: boolean): void {
    if (this.#disposed) return;
    this.#disposed = true;
    this.#unlisten();
    // Let go of an active drag too, not only its event handlers. A pointer
    // that ended or transferred its capture no longer belongs to this element.
    for (const id of this.#pointers.keys()) {
      try {
        if (this.element.hasPointerCapture(id)) this.element.releasePointerCapture(id);
      } catch {
        // Best effort: an ended pointer or release failure must not prevent
        // the remaining capture, style and native-control cleanup.
      }
    }
    this.#pointers.clear();
    if (restoreStyle) this.element.style.touchAction = this.#touchAction;
  }

  /** Lets go of the element. The camera stays where it is. */
  dispose(): void {
    if (this.#disposed) return;
    this.#detach(true);
    if (orbitOwners.get(this.#raw) === this) {
      orbitOwners.delete(this.#raw);
      this.#raw.stop_controls();
    }
  }

  /** Same as {@link dispose}, for `using`. */
  [Symbol.dispose](): void {
    this.dispose();
  }

  /** Height of the element, so that a movement fits what is seen. */
  get #height(): number {
    return Math.max(this.element.clientHeight, 1);
  }

  readonly #down = (event: PointerEvent): void => {
    if (!this.enabled) return;
    const slide = event.button === 2 || event.button === 1 || event.shiftKey || event.ctrlKey || event.metaKey;
    this.#pointers.set(event.pointerId, { x: event.clientX, y: event.clientY, slide });
    try {
      // Follow the pointer outside the element as well.
      this.element.setPointerCapture(event.pointerId);
    } catch {
      // The pointer is gone already, or the event was made by a script.
    }
  };

  readonly #move = (event: PointerEvent): void => {
    const last = this.#pointers.get(event.pointerId);
    if (!last) return;
    const [dx, dy] = [event.clientX - last.x, event.clientY - last.y];
    const others = [...this.#pointers].filter(([id]) => id !== event.pointerId).map(([, p]) => p);
    const [x, y] = [last.x, last.y];
    [last.x, last.y] = [event.clientX, event.clientY];
    if (!this.enabled) return;
    if (others.length === 0) {
      if (last.slide) this.#pan(dx, dy);
      else if (this.#options.rotate !== false) this.#raw.rotate_controls(dx, dy, this.#height);
      return;
    }
    if (others.length > 1) return;
    // Two fingers: their middle slides the view and their distance zooms it.
    const [other] = others;
    this.#pan(dx / 2, dy / 2);
    const before = Math.hypot(x - other.x, y - other.y);
    const after = Math.hypot(last.x - other.x, last.y - other.y);
    if (before > 0 && after > 0) {
      this.#zoom(before / after, (last.x + other.x) / 2, (last.y + other.y) / 2);
    }
  };

  readonly #up = (event: PointerEvent): void => {
    this.#pointers.delete(event.pointerId);
  };

  readonly #wheel = (event: WheelEvent): void => {
    if (!this.enabled || this.#options.zoom === false) return;
    event.preventDefault();
    const unit = event.deltaMode === 1 ? LINE : event.deltaMode === 2 ? this.#height : 1;
    // A pinch on a touchpad comes as a wheel with Ctrl and in much smaller steps.
    const speed = WHEEL_SPEED * (event.ctrlKey ? 10 : 1);
    this.#zoom(Math.exp(event.deltaY * unit * speed), event.clientX, event.clientY);
  };

  readonly #menu = (event: Event): void => {
    // The right button slides the view.
    if (this.enabled && this.#options.pan !== false) event.preventDefault();
  };

  #pan(dx: number, dy: number): void {
    if (this.#options.pan !== false) this.#raw.pan_controls(dx, dy, this.#height);
  }

  #zoom(factor: number, clientX: number, clientY: number): void {
    if (this.#options.zoom === false) return;
    const box = this.element.getBoundingClientRect();
    const x = ((clientX - box.left) / Math.max(box.width, 1)) * 2 - 1;
    const y = 1 - ((clientY - box.top) / Math.max(box.height, 1)) * 2;
    // One event of a fast wheel must not go through the target.
    this.#raw.zoom_controls(Math.min(Math.max(factor, 0.2), 5), x, y);
  }
}

// Only SDK-owned renderers register here. Structural custom renderers keep
// their existing state polling; they cannot notify us when freed. A null
// weak-key tombstone remembers a freed owner without retaining it or its loops.
const rendererLoops = new WeakMap<object, Set<FrameLoop> | null>();

/** @internal Registers a live SDK renderer for immediate loop cleanup. */
export function registerRendererOwner(renderer: object): void {
  rendererLoops.set(renderer, new Set());
}

/** @internal Associates a loop with a registered renderer, if any. */
export function trackRendererLoop(renderer: object | undefined, loop: FrameLoop): void {
  if (!renderer) return;
  const loops = rendererLoops.get(renderer);
  // A caller may animate with an SDK renderer that was freed earlier. Return
  // its loop already stopped, with no retained listener or pending frame.
  if (loops === null) loop.stop();
  else loops?.add(loop);
}

/** @internal Removes a stopped loop from its registered renderer. */
export function untrackRendererLoop(renderer: object | undefined, loop: FrameLoop): void {
  if (renderer) rendererLoops.get(renderer)?.delete(loop);
}

/** @internal Immediately ends all loops of a renderer that has been freed. */
export function stopRendererLoops(renderer: object): void {
  const loops = rendererLoops.get(renderer);
  if (!loops) return;
  // Mark the owner freed first: stop() unregisters the loop and can run from
  // inside a callback. No stale renderer can affect a replacement owner.
  rendererLoops.set(renderer, null);
  for (const loop of loops) loop.stop();
  loops.clear();
}

/** Longest step in seconds, so that nothing jumps after a pause. */
const LONGEST_STEP = 0.1;

/** A running animation. Made by `engine.animate()`. */
export class FrameLoop implements Disposable {
  readonly #step: (dt: number, time: number) => void;
  readonly #alive: () => boolean;
  readonly #ended: () => void;
  #running = true;
  #request: number | null = null;
  #last: number | null = null;
  #time = 0;

  constructor(step: (dt: number, time: number) => void, alive: () => boolean, ended: () => void) {
    if (typeof requestAnimationFrame !== "function") {
      throw new Error("animate() needs requestAnimationFrame, call update() yourself outside a browser");
    }
    this.#step = step;
    this.#alive = alive;
    this.#ended = ended;
    if (typeof document !== "undefined") document.addEventListener("visibilitychange", this.#visibility);
    this.#visibility();
  }

  /** False after `stop()` or when the engine or SDK GPU renderer is freed.
   * A custom renderer's state is polled before the next frame. */
  get running(): boolean {
    return this.#running;
  }

  /** Ends the loop for good. */
  stop(): void {
    if (!this.#running) return;
    this.#running = false;
    this.#rest();
    if (typeof document !== "undefined") document.removeEventListener("visibilitychange", this.#visibility);
    this.#ended();
  }

  /** Same as {@link stop}, for `using`. */
  [Symbol.dispose](): void {
    this.stop();
  }

  #rest(): void {
    if (this.#request !== null) cancelAnimationFrame(this.#request);
    this.#request = null;
    this.#last = null;
  }

  readonly #visibility = (): void => {
    if (typeof document !== "undefined" && document.hidden) this.#rest();
    else if (this.#running && this.#request === null) this.#request = requestAnimationFrame(this.#frame);
  };

  readonly #frame = (now: number): void => {
    this.#request = null;
    if (!this.#alive()) {
      this.stop();
      return;
    }
    const dt = this.#last === null ? 0 : Math.min((now - this.#last) / 1000, LONGEST_STEP);
    this.#last = now;
    this.#time += dt;
    try {
      this.#step(dt, this.#time);
    } catch (error) {
      this.stop();
      throw error;
    }
    this.#visibility();
  };
}
