/** Internal bounded asset transport. Native parser/import and image decode budgets remain independent. */
import { fetchResponse } from "./images.ts";
import { checkOptions, type Keys } from "./options.ts";
import { arrayBufferBytes, localTypedView } from "./views.ts";
import type { AssetTransferProgress, AssetTransportOptions, FileData, FileResolver } from "./types.ts";

const SOURCE_LIMIT = 64 * 1024 * 1024;
const DEPENDENCY_LIMIT = 128 * 1024 * 1024;
const RESOURCE_LIMIT = 500_000;
const TRANSPORT_KEYS: Keys<AssetTransportOptions> = {
  signal: true, onProgress: true, maxSourceBytes: true, maxDependencyBytes: true,
  maxResourceBytes: true, maxResources: true, concurrency: true,
};
function integer(name: string, value: number | undefined, fallback: number, max: number, min = 0): number {
  if (value === undefined) return fallback;
  if (!Number.isInteger(value) || value < min || value > max) {
    throw new RangeError(`${name} must be an integer between ${min} and ${max}`);
  }
  return value;
}

/** Exact TextEncoder byte length, stopping at the source limit without a second full UTF-8 buffer. */
export function sourceUtf8Bytes(text: string, limit: number): number {
  if (typeof text !== "string") throw new TypeError("expected glTF JSON text");
  let count = 0;
  for (let i = 0; i < text.length; i++) {
    const c = text.charCodeAt(i);
    if (c < 0x80) count++;
    else if (c < 0x800) count += 2;
    else if (c >= 0xd800 && c <= 0xdbff && i + 1 < text.length &&
      text.charCodeAt(i + 1) >= 0xdc00 && text.charCodeAt(i + 1) <= 0xdfff) {
      count += 4;
      i++;
    } else count += 3; // TextEncoder replaces any lone surrogate with U+FFFD.
    if (count > limit) throw new RangeError("asset source byte limit exceeded");
  }
  return count;
}

/** A plain local view of the exact file bytes, including a caller's subview offset and length. */
export function fileBytes(data: FileData): Uint8Array {
  const bytes = localTypedView(data, "Uint8Array") ?? arrayBufferBytes(data);
  if (bytes) return bytes;
  throw new TypeError("expected the bytes of the file as an ArrayBuffer or Uint8Array");
}

/** Normalize actual GLB bytes and enforce the native source cap before raw copying. */
export function sourceFileBytes(data: FileData, limit = SOURCE_LIMIT): Uint8Array {
  const bytes = fileBytes(data);
  if (bytes.byteLength > limit) throw new RangeError("asset source byte limit exceeded");
  return bytes;
}

function aborted(signal: AbortSignal): boolean {
  // A genuine cross-realm AbortSignal is valid, unlike instanceof checks.
  const get = Object.getOwnPropertyDescriptor(AbortSignal.prototype, "aborted")!.get!;
  return get.call(signal);
}

/** A single async asset load owns its own cancellation and transport-byte accounting. */
export class AssetTransfer {
  readonly #controller = new AbortController();
  readonly #maxSource: number;
  readonly #maxDependencies: number;
  readonly #maxResource: number;
  readonly #maxResources: number;
  readonly #concurrency: number;
  #caller: AbortSignal | undefined;
  #callerObserver: AbortSignal | undefined;
  #progress: AssetTransportOptions["onProgress"];
  #owner: (() => void) | undefined;
  #failed = false;
  #failure: unknown;
  #sourceBytes = 0;
  #dependencyBytes = 0;
  #completed = 0;
  #total = 0;

  constructor(options: AssetTransportOptions = {}, checkOwner?: () => void) {
    checkOptions("asset transport", options, TRANSPORT_KEYS);
    this.#maxSource = integer("maxSourceBytes", options.maxSourceBytes, SOURCE_LIMIT, SOURCE_LIMIT);
    this.#maxDependencies = integer("maxDependencyBytes", options.maxDependencyBytes, DEPENDENCY_LIMIT, DEPENDENCY_LIMIT);
    this.#maxResource = integer("maxResourceBytes", options.maxResourceBytes, this.#maxDependencies, DEPENDENCY_LIMIT);
    this.#maxResources = integer("maxResources", options.maxResources, RESOURCE_LIMIT, RESOURCE_LIMIT);
    this.#concurrency = integer("concurrency", options.concurrency, 4, 32, 1);
    if (options.onProgress !== undefined && typeof options.onProgress !== "function") {
      throw new TypeError("onProgress must be a function");
    }
    this.#progress = options.onProgress;
    this.#owner = checkOwner;
    const caller = options.signal;
    if (caller !== undefined) {
      try { aborted(caller); } catch { throw new TypeError("signal must be an AbortSignal"); }
      this.#caller = caller;
      // Native dependent signals follow actual abort state independently of
      // other application listeners that may stop propagation on the caller.
      // Retain ordinary event handling for runtimes without AbortSignal.any.
      const observer = typeof AbortSignal.any === "function" ? AbortSignal.any([caller]) : caller;
      this.#callerObserver = observer;
      EventTarget.prototype.addEventListener.call(observer, "abort", this.#callerAbort, { once: true });
      this.#callerAbort();
    }
  }

  /** Internal cancellation signal, aborted on caller cancellation or the first transfer failure. */
  get signal(): AbortSignal { return this.#controller.signal; }

  readonly #callerAbort = (): void => {
    if (!this.#failed && this.#caller && aborted(this.#caller)) {
      this.fail(new DOMException("asset transport aborted", "AbortError"));
    }
  };

  private fail(error: unknown): void {
    if (this.#failed) return;
    this.#failed = true;
    this.#failure = error;
    this.#controller.abort(error);
  }

  /** Throws the first transfer failure or a disposed-owner error before further work. */
  check(): void {
    // Also inspect the genuine caller state at every checkpoint. On older
    // runtimes a suppressed event cannot permit later native adoption.
    this.#callerAbort();
    if (this.#failed) throw this.#failure;
    this.#owner?.();
  }

  private emit(phase: AssetTransferProgress["phase"], uri?: string): void {
    this.check();
    this.#progress?.({ phase, sourceBytes: this.#sourceBytes, dependencyBytes: this.#dependencyBytes,
      resourcesCompleted: this.#completed, resourcesTotal: this.#total, ...(uri === undefined ? {} : { uri }) });
    // A synchronous callback can abort or dispose the owner before adoption.
    this.check();
  }

  /** Race caller-owned promises against cancellation; consume late settlement without adopting it. */
  private wait<T>(work: T | PromiseLike<T>): Promise<T> {
    const promise = new Promise<T>(resolve => resolve(work)), signal = this.signal;
    return new Promise((resolve, reject) => {
      let done = false;
      const finish = (action: () => void) => {
        if (done) return;
        done = true;
        signal.removeEventListener("abort", onAbort);
        action();
      };
      const onAbort = () => finish(() => reject(this.#failure));
      signal.addEventListener("abort", onAbort, { once: true });
      promise.then(value => finish(() => resolve(value)), error => finish(() => reject(error)));
      if (signal.aborted) onAbort();
    });
  }

  /** Runs the operation, aborting reads on failure and releasing caller listeners and callbacks on settlement. */
  async run<T>(operation: () => T | Promise<T>): Promise<T> {
    try {
      this.check();
      return await operation();
    } catch (error) {
      this.fail(error);
      throw this.#failure;
    } finally {
      if (this.#callerObserver) {
        EventTarget.prototype.removeEventListener.call(this.#callerObserver, "abort", this.#callerAbort);
      }
      this.#callerObserver = undefined;
      this.#caller = undefined;
      // A non-cooperating caller resolver may settle later. Its pending
      // promise must not keep progress callbacks or the SDK owner alive.
      this.#progress = undefined;
      this.#owner = undefined;
    }
  }

  /** Charges supplied JSON as UTF-8 source bytes and reports source progress before native copying. */
  sourceText(text: string): void {
    this.check();
    this.#sourceBytes = sourceUtf8Bytes(text, this.#maxSource);
    this.emit("source");
  }

  /** Decodes downloaded JSON and bounds its UTF-8 re-encoding without altering transport byte progress. */
  decodeSourceJson(bytes: Uint8Array): string {
    this.check();
    const text = new TextDecoder().decode(bytes);
    // Malformed source bytes can expand to UTF-8 replacement characters
    // when wasm-bindgen encodes the string again. Check before that copy,
    // without changing the already reported actual transport byte count.
    sourceUtf8Bytes(text, this.#maxSource);
    return text;
  }

  private async response(url: string | URL): Promise<Response> {
    this.check();
    const signal = this.signal;
    const cancelBody = (response: Response) => {
      const body = response.body;
      if (body && !body.locked) {
        try { void body.cancel(signal.reason).catch(() => undefined); } catch { /* best effort */ }
      }
    };
    const pending = fetchResponse(url, signal);
    // A fetch wrapper may ignore its signal and resolve after our abort race.
    void pending.then(response => { if (signal.aborted) cancelBody(response); }, () => undefined);
    const response = await this.wait(pending);
    try { this.check(); } catch (error) { cancelBody(response); throw error; }
    return response;
  }

  /** Fetches the source with bounded stream reads, retaining the final retrieval URL for sidecars. */
  async fetchSource(url: string | URL): Promise<{
    /** Successful response, with its final URL after redirects. */
    response: Response;
    /** Admitted source body bytes, after any transport decompression. */
    bytes: Uint8Array<ArrayBuffer>
  }> {
    const response = await this.response(url);
    return { response, bytes: await this.readSource(response) };
  }

  /** Reads an available response body under the actual source byte budget. */
  readSource(response: Response): Promise<Uint8Array<ArrayBuffer>> { return this.readBody(response, "source"); }

  /** Decodes one admitted source into a bitmap and closes it after synchronous use or cancellation. */
  async withImageBitmap<T>(bytes: Uint8Array<ArrayBuffer>, consume: (image: ImageBitmap) => T): Promise<T> {
    this.check();
    let acquired: ImageBitmap | undefined;
    let released = false;
    const release = (image: ImageBitmap): void => {
      if (released) return;
      released = true;
      // Cleanup must not replace the original abort, decode or upload error.
      try { image.close(); } catch { /* best effort */ }
    };
    // Bitmap decoding has no AbortSignal. Track acquisition separately from
    // the cancellable wait: abort may win after fulfillment but before the
    // awaiting consumer receives its bitmap.
    const tracked = createImageBitmap(new Blob([bytes]), {
      premultiplyAlpha: "none",
      colorSpaceConversion: "none",
    }).then(image => {
      acquired = image;
      return image;
    });
    try {
      const image = await this.wait(tracked);
      this.check();
      return consume(image);
    } finally {
      if (acquired) release(acquired);
      else void tracked.then(release, () => undefined);
    }
  }

  private chargeDependency(resourceBytes: number, additional: number): void {
    if (resourceBytes > this.#maxResource) throw new RangeError("asset dependency resource byte limit exceeded");
    if (additional > this.#maxDependencies - this.#dependencyBytes) throw new RangeError("asset dependency byte limit exceeded");
    this.#dependencyBytes += additional;
  }

  /** Read real decoded stream bytes; Content-Length is not an admission proof. */
  private async readBody(response: Response, phase: "source" | "dependencies", uri?: string): Promise<Uint8Array<ArrayBuffer>> {
    try { this.check(); } catch (error) {
      if (response.body && !response.body.locked) {
        try { void response.body.cancel(error).catch(() => undefined); } catch { /* best effort */ }
      }
      throw error;
    }
    if (!response.body) { this.emit(phase, uri); return new Uint8Array(0); }
    const reader = response.body.getReader();
    const limit = phase === "source" ? this.#maxSource : Math.min(this.#maxResource, this.#maxDependencies);
    let complete = false, cancelled = false, used = 0, buffer: Uint8Array<ArrayBuffer> = new Uint8Array(0);
    const cancelReader = () => {
      if (complete || cancelled) return;
      cancelled = true;
      // Do not wait for an uncooperative underlying stream's cancel promise.
      try { void reader.cancel(this.signal.reason).catch(() => undefined); } catch { /* retain original error */ }
    };
    this.signal.addEventListener("abort", cancelReader, { once: true });
    try {
      while (true) {
        this.check();
        const result = await this.wait(reader.read());
        this.check();
        if (result.done) { complete = true; break; }
        const part = localTypedView(result.value, "Uint8Array");
        if (!part) throw new TypeError("asset response stream must return byte chunks");
        const n = part.byteLength;
        if (!n) continue;
        if (phase === "source") {
          if (n > this.#maxSource - this.#sourceBytes) throw new RangeError("asset source byte limit exceeded");
          this.#sourceBytes += n;
        } else this.chargeDependency(used + n, n);
        // Grow with actual admitted bytes, not a declared Content-Length.
        // A contiguous buffer also avoids an unbounded array of tiny chunks.
        const next = used + n;
        if (next > buffer.length) {
          const grown = new Uint8Array(Math.min(limit, Math.max(next, buffer.length * 2)));
          grown.set(buffer.subarray(0, used));
          buffer = grown;
        }
        buffer.set(part, used);
        used = next;
        this.emit(phase, uri);
      }
      return buffer.subarray(0, used);
    } catch (error) {
      this.fail(error);
      throw this.#failure;
    } finally {
      this.signal.removeEventListener("abort", cancelReader);
      if (!complete) cancelReader();
      try { reader.releaseLock(); } catch (error) { if (complete && !this.#failed) throw error; }
    }
  }

  /** Fetches one external resource under the shared and per-resource budgets, reporting its literal URI. */
  async fetchDependency(url: string | URL, uri: string): Promise<Uint8Array> {
    try {
      const response = await this.response(url);
      return await this.readBody(response, "dependencies", uri);
    } catch (error) { this.fail(error); throw this.#failure; }
  }

  /** Calls the supplied resolver once with the literal URI, charging returned bytes or preserving an omitted entry. */
  async resolveDependency(uri: string, resolver: FileResolver): Promise<Uint8Array | null> {
    try {
      this.check();
      const data = await this.wait(resolver(uri)); // preserve the exact one-argument callback
      this.check();
      // Keep the previous omitted-entry contract. A required buffer fails in
      // the native importer; an unused external image can remain unresolved.
      if (data === null) return null;
      const bytes = fileBytes(data);
      // A caller-owned resolver controls its own read/cancellation. Admit the
      // actual view before copying it; later progress/resolver calls may reuse
      // the caller's scratch storage while the native import is still pending.
      this.chargeDependency(bytes.byteLength, bytes.byteLength);
      const snapshot = new Uint8Array(bytes);
      this.emit("dependencies", uri);
      return snapshot;
    } catch (error) { this.fail(error); throw this.#failure; }
  }

  /** Reads the admitted unique names with bounded concurrency, retaining only non-null bytes for native import. */
  async dependencies(names: readonly string[], read: (uri: string) => Promise<Uint8Array | null>): Promise<Map<string, Uint8Array>> {
    this.check();
    if (names.length > this.#maxResources) throw new RangeError("asset external resource count limit exceeded");
    this.#total = names.length;
    this.emit("dependencies");
    const files = new Map<string, Uint8Array>();
    let next = 0;
    const worker = async () => {
      try {
        while (true) {
          this.check();
          if (next >= names.length) return;
          const uri = names[next++];
          const bytes = await read(uri);
          this.check();
          if (bytes !== null) files.set(uri, bytes);
          this.#completed++;
          this.emit("dependencies", uri);
        }
      } catch (error) { this.fail(error); throw this.#failure; }
    };
    await Promise.all(Array.from({ length: Math.min(this.#concurrency, names.length) }, worker));
    this.check();
    return files;
  }

  /** Last progress notification and cancellation/owner gate, before synchronous native adoption. */
  beforeImport(): void { this.emit("import"); }
}
