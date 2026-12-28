import assert from "node:assert/strict";
import { test } from "node:test";
import { placeLargeBuffers } from "../src/webgl-buffers.ts";

test("indices and large buffers get the hint for memory of the graphics card", () => {
  const calls = [];
  const gl = {
    ARRAY_BUFFER: 1, ELEMENT_ARRAY_BUFFER: 2, DYNAMIC_DRAW: 10, STATIC_DRAW: 11, STREAM_READ: 12,
    bufferData(...args) { calls.push([this === gl, ...args]); },
  };
  const { ARRAY_BUFFER: VERTICES, ELEMENT_ARRAY_BUFFER: INDICES, DYNAMIC_DRAW: DYNAMIC, STATIC_DRAW: STATIC, STREAM_READ } = gl;
  placeLargeBuffers(gl);
  placeLargeBuffers(gl);
  const vertices = new Uint8Array(70_000), uniforms = new Uint8Array(256);
  gl.bufferData(VERTICES, 1_000_000, DYNAMIC);
  gl.bufferData(INDICES, 12, DYNAMIC);
  gl.bufferData(VERTICES, vertices, DYNAMIC, 4, 8);
  gl.bufferData(VERTICES, uniforms, DYNAMIC);
  gl.bufferData(VERTICES, 65_536, DYNAMIC);
  gl.bufferData(VERTICES, 1_000_000, STREAM_READ);
  gl.bufferData(VERTICES, null, DYNAMIC);
  assert.deepEqual(calls, [
    [true, VERTICES, 1_000_000, STATIC],
    [true, INDICES, 12, STATIC],
    [true, VERTICES, vertices, STATIC, 4, 8],
    [true, VERTICES, uniforms, DYNAMIC],
    [true, VERTICES, 65_536, DYNAMIC],
    [true, VERTICES, 1_000_000, STREAM_READ],
    [true, VERTICES, null, DYNAMIC],
  ]);
  placeLargeBuffers(null);
});
