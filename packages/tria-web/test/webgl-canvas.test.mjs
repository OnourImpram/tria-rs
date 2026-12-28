import assert from "node:assert/strict";
import { test } from "node:test";
import { drawToCanvas } from "../src/webgl-canvas.ts";

const HALF = "half float picture", SURFACE = "texture of the surface", SCENE = "framebuffer of passes", COPY = "framebuffer of the copy";

function context() {
  const calls = [];
  let read = null;
  const attached = new Map([[COPY, SURFACE]]);
  const gl = {
    FRAMEBUFFER: 1, DRAW_FRAMEBUFFER: 2, READ_FRAMEBUFFER: 3, COLOR_ATTACHMENT0: 10, FRAMEBUFFER_ATTACHMENT_OBJECT_NAME: 20, BACK: 30, lost: false,
    isContextLost: () => gl.lost,
    getFramebufferAttachmentParameter: () => attached.get(read),
    bindFramebuffer(target, framebuffer) { if (target !== 2) read = framebuffer; calls.push(["bind", target, framebuffer ?? null]); },
    framebufferTexture2D(target, attachment, kind, texture) { calls.push(["attach", texture ?? null]); },
    drawBuffers(buffers) { calls.push(["buffers", ...buffers]); },
    blitFramebuffer(...a) { calls.push(["blit", a[1], a[3]]); },
    deleteTexture(texture) { calls.push(["delete", texture]); },
  };
  // What wgpu sends for one frame: a pass to a picture, the last pass to the surface, the copy.
  const frame = (surface = SURFACE) => {
    calls.length = 0;
    attached.set(COPY, surface);
    for (const picture of [HALF, surface]) {
      gl.bindFramebuffer(2, SCENE);
      gl.framebufferTexture2D(2, 10, 0, undefined, 0);
      gl.framebufferTexture2D(2, 10, 0, picture, 0);
      gl.drawBuffers([10]);
    }
    gl.bindFramebuffer(3, COPY);
    gl.bindFramebuffer(2, undefined);
    gl.blitFramebuffer(0, 600, 800, 0, 0, 0, 800, 600, 1, 2);
    return calls.filter(([name, ...rest]) => name !== "attach" || rest[0] !== null).map(call => call.join(" "));
  };
  // What other code on the same context may do.
  const blit = picture => {
    attached.set(picture, picture);
    gl.bindFramebuffer(3, picture);
    gl.bindFramebuffer(2, null);
    gl.blitFramebuffer(0, 0, 40, 40, 0, 0, 40, 40, 1, 2);
    return gl.last();
  };
  gl.last = () => calls.at(-1).join(" ");
  return { gl, frame, blit };
}

const copied = ["bind 2 " + SCENE, "attach " + HALF, "buffers 10", "bind 2 " + SCENE, "attach " + SURFACE, "buffers 10", "bind 3 " + COPY, "bind 2 ", "blit 0 600"];
const direct = ["bind 2 " + SCENE, "attach " + HALF, "buffers 10", "bind 2 " + SCENE, "bind 2 ", "buffers 30", "bind 3 " + COPY, "bind 2 "];

test("after the first frame the last pass draws to the canvas and nothing is copied", () => {
  const { gl, frame } = context();
  const target = drawToCanvas(gl);
  assert.equal(drawToCanvas(gl), target);
  target.begin();
  // Every frame is drawn upside down, so the first one is copied without a turn.
  assert.deepEqual(frame(), copied);
  for (let i = 0; i < 2; i += 1) {
    target.begin();
    assert.deepEqual(frame(), direct);
  }
});

test("a new surface and a lost context start again with a copy", () => {
  const { gl, frame } = context();
  const target = drawToCanvas(gl);
  target.begin();
  frame();
  gl.deleteTexture(SURFACE);
  target.begin();
  assert.deepEqual(frame("larger"), copied.map(call => call.replace(SURFACE, "larger")));
  gl.lost = true;
  target.begin();
  gl.lost = false;
  assert.deepEqual(frame("larger"), copied.map(call => call.replace(SURFACE, "larger")));
});

test("a texture that came in place of the known one without a word is learned", () => {
  const { gl, frame } = context();
  const target = drawToCanvas(gl);
  for (const surface of [SURFACE, "after the loss"]) {
    target.begin();
    assert.deepEqual(frame(surface), copied.map(call => call.replace(SURFACE, surface)));
    target.begin();
    assert.deepEqual(frame(surface), direct);
  }
});

test("a frame that missed the canvas is copied as it is", () => {
  const { gl, frame } = context();
  const target = drawToCanvas(gl);
  target.begin();
  frame();
  target.begin();
  assert.equal(frame("other").at(-1), "blit 0 600");
});

test("a copy to the canvas that is not from a frame is left as it is", () => {
  const { gl, frame, blit } = context();
  const target = drawToCanvas(gl);
  // Before the first frame it does not teach a wrong texture.
  assert.equal(blit("of someone else"), "blit 0 40");
  target.begin();
  frame();
  target.end();
  // After a copied frame, after a direct one and after one that was begun and never drawn.
  for (const draw of [() => {}, frame, () => {}]) {
    assert.equal(blit("of someone else"), "blit 0 40");
    target.begin();
    draw();
    target.end();
    assert.equal(blit("of someone else"), "blit 0 40");
    gl.drawBuffers([10]);
    assert.equal(gl.last(), "buffers 10");
  }
});
