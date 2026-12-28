type Gl = WebGL2RenderingContext;

/** What of a context is drawn to its canvas directly. */
export interface CanvasTarget {
  /**
   * Call before each frame, which is then to be drawn upside down: the canvas counts its rows from
   * the bottom.
   */
  begin(): void;
  /** Call after each frame, also after one that failed. Then the context does what it is told again. */
  end(): void;
}

const targets = new WeakMap<Gl, CanvasTarget>();

/**
 * Lets the last pass of a frame draw to the canvas.
 *
 * wgpu draws a frame to a texture and then copies all of it to the canvas, turned over. On a
 * slow graphics card that copy costs more than an empty scene. From the copy of the first frame
 * this learns which texture it is, and puts the canvas in its place in the frames after it. The
 * first frame is drawn upside down too and copied as it is, or a second program would be compiled.
 */
export function drawToCanvas(gl: Gl): CanvasTarget {
  const known = targets.get(gl);
  if (known) return known;
  let drawn: WebGLFramebuffer | null = null, read: WebGLFramebuffer | null = null;
  let last: WebGLTexture | null = null;
  let open = false; // A frame is being drawn. Outside of one nothing here changes a call.
  let direct = false; // The canvas is the target now.
  let done = false; // The frame is on the canvas.
  const own = {
    bindFramebuffer: gl.bindFramebuffer, framebufferTexture2D: gl.framebufferTexture2D, drawBuffers: gl.drawBuffers,
    blitFramebuffer: gl.blitFramebuffer, deleteTexture: gl.deleteTexture,
  };
  gl.bindFramebuffer = function (target, framebuffer) {
    // `null` arrives as `undefined` from WebAssembly.
    if (target !== gl.READ_FRAMEBUFFER) { drawn = framebuffer ?? null; direct = false; }
    if (target !== gl.DRAW_FRAMEBUFFER) read = framebuffer ?? null;
    own.bindFramebuffer.call(gl, target, framebuffer);
  };
  gl.framebufferTexture2D = function (target, attachment, kind, texture, level) {
    if (open && last !== null && texture === last && target === gl.DRAW_FRAMEBUFFER) {
      own.bindFramebuffer.call(gl, target, null);
      drawn = null;
      direct = done = true;
      return;
    }
    own.framebufferTexture2D.call(gl, target, attachment, kind, texture, level);
  };
  gl.drawBuffers = function (buffers) {
    own.drawBuffers.call(gl, direct ? [gl.BACK] : buffers);
  };
  gl.blitFramebuffer = function (x0, y0, x1, y1, toX0, toY0, toX1, toY1, mask, filter) {
    if (open && drawn === null && read !== null) {
      if (done) return;
      // Learned anew each time: after a loss an old texture is no longer the one of the frame.
      last = gl.getFramebufferAttachmentParameter(
        gl.READ_FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.FRAMEBUFFER_ATTACHMENT_OBJECT_NAME,
      ) as WebGLTexture | null;
      // This frame is upside down already.
      [y0, y1] = [y1, y0];
    }
    own.blitFramebuffer.call(gl, x0, y0, x1, y1, toX0, toY0, toX1, toY1, mask, filter);
  };
  gl.deleteTexture = function (texture) {
    if (texture === last) last = null;
    own.deleteTexture.call(gl, texture);
  };
  const target: CanvasTarget = {
    begin() {
      if (gl.isContextLost()) last = null;
      done = false;
      open = true;
    },
    end() { open = direct = done = false; },
  };
  targets.set(gl, target);
  return target;
}
