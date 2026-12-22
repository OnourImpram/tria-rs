/** Reading images and files in a browser. */
import type { ImageSource, PixelSource } from "./types.ts";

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
  return [source.width, source.height];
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
    const { width, height, data } = source;
    if (!Number.isInteger(width) || !Number.isInteger(height) || width < 1 || height < 1) {
      throw new TypeError(`image is ${width} x ${height}, expected whole numbers of pixels`);
    }
    if (!(data instanceof Uint8Array || data instanceof Uint8ClampedArray)) {
      throw new TypeError("`data` is not a Uint8Array or Uint8ClampedArray");
    }
    return { width, height, data: new Uint8Array(data.buffer, data.byteOffset, data.byteLength) };
  }
  const [width, height] = sizeOf(source);
  if (!(width > 0 && height > 0)) {
    throw new Error("the image has no pixels yet, wait until it is loaded");
  }
  const context = scratchContext();
  const { canvas } = context;
  // Setting the size also clears the canvas.
  canvas.width = width;
  canvas.height = height;
  context.drawImage(source, 0, 0);
  const { data } = context.getImageData(0, 0, width, height);
  // A picture of 4096 pixels is 64 MB, which nobody needs to keep.
  canvas.width = canvas.height = 1;
  return { width, height, data: new Uint8Array(data.buffer) };
}

/** Downloads a file. */
export async function fetchBytes(url: string | URL): Promise<Uint8Array<ArrayBuffer>> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${String(url)} answered ${response.status} ${response.statusText}`);
  return new Uint8Array(await response.arrayBuffer());
}
