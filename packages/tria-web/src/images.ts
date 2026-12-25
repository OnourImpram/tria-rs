/** Reading images and files in a browser. */
import type { ImageSource, PixelSource } from "./types.ts";
import { localTypedView } from "./views.ts";

/** Pixels as WebAssembly takes them. */
interface RgbaBytes extends PixelSource {
  /** Four bytes for each pixel. */
  data: Uint8Array;
}

type Drawable = Exclude<ImageSource, PixelSource>;

function isPixels(source: ImageSource): source is PixelSource {
  return "data" in source;
}

/** Size of the picture itself, not of the element that shows it. */
function sizeOf(source: Drawable): [number, number] {
  if ("videoWidth" in source) return [source.videoWidth, source.videoHeight];
  if ("naturalWidth" in source) return [source.naturalWidth, source.naturalHeight];
  if ("width" in source) return [source.width, source.height];
  // VideoFrame's intrinsic displayed extent can differ from its coded extent.
  // Use WebIDL accessors, not instanceof (which excludes foreign-realm frames)
  // or a structural displayWidth/displayHeight pair on an arbitrary object.
  if (typeof VideoFrame !== "undefined") {
    const width = Object.getOwnPropertyDescriptor(VideoFrame.prototype, "displayWidth")?.get;
    const height = Object.getOwnPropertyDescriptor(VideoFrame.prototype, "displayHeight")?.get;
    if (width && height) {
      try {
        return [width.call(source), height.call(source)];
      } catch {
        // Not a genuine VideoFrame; retain the no-pixels error.
      }
    }
  }
  return [0, 0];
}

/** The same maximum as the native RGBA texture constructor, in pixels. */
const MAX_TEXTURE_PIXELS = 64 * 1024 * 1024;

function checkImageDimensions(width: number, height: number): number {
  if (!Number.isInteger(width) || !Number.isInteger(height) ||
      width < 1 || height < 1 || width > 0xffffffff || height > 0xffffffff) {
    throw new TypeError(`image is ${width} x ${height}, expected positive whole numbers of pixels`);
  }
  const pixels = width * height;
  if (pixels > MAX_TEXTURE_PIXELS) {
    throw new RangeError(`a texture of ${width} x ${height} pixels is not possible, use 1 to ${MAX_TEXTURE_PIXELS} pixels`);
  }
  return pixels;
}

let scratch: OffscreenCanvasRenderingContext2D | CanvasRenderingContext2D | null = null;

function scratchContext(): OffscreenCanvasRenderingContext2D | CanvasRenderingContext2D {
  if (scratch) return scratch;
  // Pixels are read back every time, so the picture stays out of the GPU.
  const settings: CanvasRenderingContext2DSettings = { willReadFrequently: true };
  if (typeof OffscreenCanvas !== "undefined") {
    scratch = new OffscreenCanvas(1, 1).getContext("2d", settings);
  } else if (typeof document !== "undefined") {
    scratch = document.createElement("canvas").getContext("2d", settings);
  }
  if (!scratch) {
    throw new Error("only a browser can read this image, pass { width, height, data } with RGBA bytes");
  }
  return scratch;
}

/**
 * RGBA bytes of an image. A canvas holds premultiplied colors, so pixels with little opacity
 * lose some precision, and those without any their color.
 */
export function readPixels(source: ImageSource): RgbaBytes {
  if (typeof source !== "object" || source === null) {
    throw new TypeError(`image is ${String(source)}, expected { width, height, data } or an image element`);
  }
  if (isPixels(source)) {
    const { width, height, data: input } = source;
    const pixels = checkImageDimensions(width, height);
    const data = localTypedView(input, "Uint8Array") ?? localTypedView(input, "Uint8ClampedArray");
    if (!data) {
      throw new TypeError("`data` is not a Uint8Array or Uint8ClampedArray");
    }
    // Reject a malformed byte layout before wasm-bindgen copies the buffer.
    const expected = pixels * 4;
    if (data.byteLength !== expected) {
      throw new TypeError(`\`data\` has ${data.byteLength} bytes, expected ${expected}, which is RGBA for ${width} x ${height} pixels`);
    }
    return { width, height, data: new Uint8Array(data.buffer, data.byteOffset, data.byteLength) };
  }
  const [width, height] = sizeOf(source);
  if (!(width > 0 && height > 0)) {
    throw new Error("the image has no pixels yet, wait until it is loaded");
  }
  checkImageDimensions(width, height);
  const context = scratchContext();
  const { canvas } = context;
  let readFailed = false;
  try {
    // Setting the size also clears the canvas.
    canvas.width = width;
    canvas.height = height;
    context.drawImage(source, 0, 0);
    const { data } = context.getImageData(0, 0, width, height);
    return { width, height, data: new Uint8Array(data.buffer) };
  } catch (error) {
    readFailed = true;
    throw error;
  } finally {
    // Release the scratch backing even when drawing or reading throws
    // (for example, getImageData on a cross-origin, tainted canvas).
    try {
      canvas.width = canvas.height = 1;
    } catch (error) {
      // A failed reset must not hide the original image error. Discard
      // this scratch context so that a later read starts with a fresh one.
      // If reading succeeded, keep the reset failure visible as before.
      if (scratch === context) scratch = null;
      if (!readFailed) throw error;
    }
  }
}

/** Fetches a successful response, preserving its final retrieval URL. */
export async function fetchResponse(url: string | URL, signal?: AbortSignal): Promise<Response> {
  const response = signal ? await fetch(url, { signal }) : await fetch(url);
  if (!response.ok) {
    if (signal && response.body && !response.body.locked) {
      try { void response.body.cancel().catch(() => undefined); } catch { /* retain HTTP error */ }
    }
    throw new Error(`${String(url)} answered ${response.status} ${response.statusText}`);
  }
  return response;
}

/** Downloads a file. */
export async function fetchBytes(url: string | URL): Promise<Uint8Array<ArrayBuffer>> {
  const response = await fetchResponse(url);
  return new Uint8Array(await response.arrayBuffer());
}
