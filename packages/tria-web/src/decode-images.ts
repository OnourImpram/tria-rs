/** Images of a model, decoded beside the main thread. */
import type { OpenGltf } from "../wasm/tria_wasm_gpu.js";

/** The part of WebCodecs that this needs. Not every TypeScript library knows it. */
interface Decoder {
  decode(): Promise<{ image: VideoFrame; complete: boolean }>;
  close(): void;
}
type DecoderClass = new (init: {
  data: Uint8Array<ArrayBuffer>;
  type: string;
  premultiplyAlpha: "none";
  colorSpaceConversion: "none";
}) => Decoder;

const FORMATS = new Set<string | null>(["RGBA", "RGBX", "BGRA", "BGRX"]);
/** Each image is held once more until the engine has it. */
const AT_ONCE = 4;
/** Four pixels each, three of the first nearly or quite clear, those of the second opaque. */
const PROBES = [
  "iVBORw0KGgoAAAANSUhEUgAAAAQAAAABCAYAAAD5PA/NAAAAGUlEQVR4nGP4xZzIaFNqsJfnhC8DIxPzfwAuSgUk9mZ7nAAAAABJRU5ErkJggg==",
  "iVBORw0KGgoAAAANSUhEUgAAAAQAAAABCAIAAAB2XpiaAAAAFUlEQVR4nGP4xZxoU2rAc8KXkYkZABwyA2fOPixbAAAAAElFTkSuQmCC",
];
const PROBE_PIXELS = [
  [250, 3, 97, 1, 60, 117, 48, 189, 12, 200, 77, 0, 1, 2, 3, 255],
  [250, 3, 97, 255, 60, 117, 48, 255, 12, 200, 77, 255, 1, 2, 3, 255],
];

/** `bgra` says that blue comes first. The engine turns that around faster than a script. */
interface Pixels { data: Uint8Array<ArrayBuffer>; bgra: boolean }

function decoderClass(): DecoderClass | undefined {
  return (globalThis as { ImageDecoder?: DecoderClass }).ImageDecoder;
}

/** Straight pixels of an image, or null where the browser has no such pixels. */
async function decode(
  ImageDecoder: DecoderClass,
  data: Uint8Array<ArrayBuffer>,
  [width, height]: readonly [number, number],
  jpeg = false,
): Promise<Pixels | null> {
  let decoder: Decoder | undefined, image: VideoFrame | undefined;
  try {
    decoder = new ImageDecoder({ data, type: jpeg ? "image/jpeg" : "image/png", premultiplyAlpha: "none", colorSpaceConversion: "none" });
    const result = await decoder.decode();
    image = result.image;
    const { format } = image;
    // A size that the file does not name would be paid for before anyone looks.
    if (!result.complete || !(jpeg || FORMATS.has(format)) || image.displayWidth !== width || image.displayHeight !== height) return null;
    const pixels = new Uint8Array(4 * width * height);
    const layout = [{ offset: 0, stride: 4 * width }];
    const opaque = jpeg || format!.endsWith("X");
    // A browser that cannot convert colors throws here. Others in the format of the frame: to change it, browsers go through premultiplied colors.
    await image.copyTo(pixels, (opaque ? { layout, format: "RGBA" } : { layout }) as VideoFrameCopyToOptions);
    return { data: pixels, bgra: !opaque && format === "BGRA" };
  } catch {
    return null;
  } finally {
    image?.close();
    decoder?.close();
  }
}

let exact: { by: DecoderClass; answer: Promise<boolean> } | undefined;

/** Whether the decoder of this browser gives the numbers in the file. Asked once. */
function isExact(ImageDecoder: DecoderClass): Promise<boolean> {
  if (exact?.by !== ImageDecoder) {
    const right = async (probe: string, at: number): Promise<boolean> => {
      const found = await decode(ImageDecoder, Uint8Array.from(atob(probe), c => c.charCodeAt(0)), [4, 1]);
      const at4 = (i: number): number => (found!.bgra && i % 4 !== 3 ? i + 2 - 2 * (i % 4) : i);
      return found !== null && PROBE_PIXELS[at]!.every((value, i) => found.data[at4(i)] === value);
    };
    const answer = Promise.all(PROBES.map(right)).then(all => all.every(Boolean));
    exact = { by: ImageDecoder, answer };
  }
  return exact.answer;
}

/** Whether this browser has a decoder that works beside the main thread. */
export function canDecodeImages(): boolean {
  return decoderClass() !== undefined;
}

/**
 * Hands the pixels of images to `file`, those that `images_elsewhere()` names. The pixels of PNG
 * images are the ones the engine would decode. An image that the browser refuses is left to the engine,
 * which then also says what is wrong with it. When `signal` aborts this ends at once: what the
 * browser still decodes is closed when it comes, and nobody touches `file` any more.
 */
export async function decodeImages(file: OpenGltf, check: () => void, signal?: AbortSignal): Promise<void> {
  const ImageDecoder = decoderClass(), list = file.images_elsewhere();
  if (!ImageDecoder || !list.length) return;
  let waiting = Array.from({ length: list.length / 4 }, (_, i) => list.subarray(4 * i, 4 * i + 4));
  let stopped = false;
  const work = async (): Promise<void> => {
    for (let next = waiting.shift(); next; next = waiting.shift()) {
      const [index, width, height, jpeg] = next as unknown as [number, number, number, number];
      const pixels = await decode(ImageDecoder, file.image_bytes(index) as Uint8Array<ArrayBuffer>, [width, height], jpeg === 1);
      if (stopped) return;
      check();
      if (pixels) file.set_pixels(index, width, height, pixels.data, pixels.bgra);
    }
  };
  const all = async (): Promise<void> => {
    if (waiting.some(image => !image[3]) && !await isExact(ImageDecoder)) waiting = waiting.filter(image => image[3]);
    if (stopped) return;
    check();
    await Promise.all(Array.from({ length: AT_ONCE }, work));
  };
  let abort: (() => void) | undefined;
  const aborted = new Promise<void>((done) => {
    abort = () => done();
    if (signal?.aborted) done();
    else signal?.addEventListener("abort", abort, { once: true });
  });
  try {
    await Promise.race([all(), aborted]);
    check();
  } finally {
    stopped = true;
    if (abort) signal?.removeEventListener("abort", abort);
  }
}
