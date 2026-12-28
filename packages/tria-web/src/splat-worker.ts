/**
 * What the worker runs. The page has it as text, so a bundler needs no rule for another file.
 *
 * Two passes of a radix sort over 22 bits of depth, the farthest splat first, like the sorter of
 * the engine. `centers` has three numbers for each splat and stays here until another cloud comes.
 */
export const SOURCE = `
let centers, middle, half, keys, first;
const DIGIT = 11, DIGITS = 1 << DIGIT;
function take(next) {
  centers = next;
  const n = next.length / 3, low = [Infinity, Infinity, Infinity], high = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < next.length; i += 1) {
    const k = i % 3, v = next[i];
    if (v < low[k]) low[k] = v;
    if (v > high[k]) high[k] = v;
  }
  middle = low.map((v, k) => (v + high[k]) / 2);
  half = low.map((v, k) => (high[k] - v) / 2);
  keys = new Uint32Array(n);
  first = new Uint32Array(n);
}
function sort(x, y, z) {
  const n = keys.length, low = new Uint32Array(DIGITS + 1), high = new Uint32Array(DIGITS + 1);
  const reach = half[0] * Math.abs(x) + half[1] * Math.abs(y) + half[2] * Math.abs(z);
  const far = middle[0] * x + middle[1] * y + middle[2] * z + reach;
  const last = 4 ** DIGIT - 1, scale = last / Math.max(2 * reach, 1e-30);
  for (let i = 0, at = 0; i < n; i += 1, at += 3) {
    const depth = centers[at] * x + centers[at + 1] * y + centers[at + 2] * z;
    const key = Math.max(0, Math.min(last, (far - depth) * scale)) | 0;
    keys[i] = key;
    low[(key & (DIGITS - 1)) + 1] += 1;
    high[(key >> DIGIT) + 1] += 1;
  }
  for (let d = 1; d < DIGITS; d += 1) { low[d] += low[d - 1]; high[d] += high[d - 1]; }
  for (let i = 0; i < n; i += 1) first[low[keys[i] & (DIGITS - 1)]++] = i;
  const order = new Uint32Array(n);
  for (let i = 0; i < n; i += 1) { const splat = first[i]; order[high[keys[splat] >> DIGIT]++] = splat; }
  return order;
}
onmessage = ({ data }) => {
  if (data.centers) take(data.centers);
  const order = sort(...data.axis);
  postMessage({ turn: data.turn, order }, [order.buffer]);
};
`;

/** The part of a renderer that says who sorts. */
interface Sorted {
  /** True when splats are sorted outside of the renderer. */
  sort_splats_elsewhere(elsewhere: boolean): void;
}

/** Sorts splats on another thread, one order at a time. */
export class SplatWorker {
  #worker: Worker | null = null;
  #cloud = -1;
  #turn = 0;
  #answer: ((order: Uint32Array) => void) | null = null;
  readonly #failed: () => void;

  /** `failed` is called at most once, when the browser gives no worker or it breaks. */
  constructor(failed: () => void) {
    this.#failed = failed;
    try {
      const address = URL.createObjectURL(new Blob([SOURCE], { type: "text/javascript" }));
      try {
        this.#worker = new Worker(address);
      } finally {
        URL.revokeObjectURL(address);
      }
    } catch {
      return;
    }
    this.#worker.onmessage = ({ data }: MessageEvent<{ turn: number; order: Uint32Array } | null>) => {
      if (!(data?.order instanceof Uint32Array)) return this.#break();
      // The answer to a renderer that was lost in the meantime.
      if (data.turn !== this.#turn) return;
      const answer = this.#answer;
      this.#answer = null;
      answer?.(data.order);
    };
    this.#worker.onerror = (event) => {
      event.preventDefault();
      this.#break();
    };
    this.#worker.onmessageerror = () => this.#break();
  }

  #break(): void {
    if (!this.#worker) return;
    this.end();
    this.#failed();
  }

  /** Lets a renderer leave its sorting to this worker, if there is one. */
  work(renderer: Sorted): void {
    renderer.sort_splats_elsewhere(this.#worker !== null);
    this.#answer = null;
    this.#turn += 1;
  }

  /** `centers` is only called for a cloud that the worker does not have yet. */
  sort(cloud: number, axis: Float32Array, centers: () => Float32Array, answer: (order: Uint32Array) => void): void {
    if (!this.#worker) return;
    this.#answer = answer;
    this.#turn += 1;
    try {
      const moved = this.#cloud === cloud ? undefined : centers();
      this.#cloud = cloud;
      this.#worker.postMessage({ turn: this.#turn, axis: [...axis], centers: moved }, moved ? [moved.buffer] : []);
    } catch {
      this.#break();
    }
  }

  /** Stops the thread. An order that is still on its way reaches nobody. */
  end(): void {
    this.#worker?.terminate();
    this.#worker = null;
    this.#answer = null;
    this.#turn += 1;
  }
}
