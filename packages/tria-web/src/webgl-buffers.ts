/** Smaller buffers hold uniforms and instance numbers, which change every frame. */
const LARGE = 65_537;

const placed = new WeakSet<WebGL2RenderingContext>();

/**
 * Keeps vertices and indices in the memory of the graphics card.
 *
 * wgpu asks for every buffer with the hint `DYNAMIC_DRAW`. Browsers may take that as a reason
 * to leave the buffer in the memory of the CPU, and then each frame reads all of it again over
 * the bus: one million points took 9 ms a frame on an NVIDIA L4, with an idle CPU. Index
 * buffers and large buffers here are mostly written once and read every frame, so they get the
 * hint `STATIC_DRAW`. A few, such as the order of a splat cloud, are also written while the
 * camera turns. A hint changes speed only: every buffer can still be written at any time.
 */
export function placeLargeBuffers(gl: WebGL2RenderingContext | null): void {
  if (!gl || placed.has(gl)) return;
  placed.add(gl);
  const allocate = gl.bufferData;
  gl.bufferData = function (this: WebGL2RenderingContext, target: number, data: unknown, usage: number, ...rest: unknown[]) {
    const bytes = typeof data === "number" ? data : (data as ArrayBufferView | null)?.byteLength ?? 0;
    const read = usage === gl.DYNAMIC_DRAW && (target === gl.ELEMENT_ARRAY_BUFFER || bytes >= LARGE);
    return Reflect.apply(allocate, gl, [target, data, read ? gl.STATIC_DRAW : usage, ...rest]) as void;
  } as typeof gl.bufferData;
}
