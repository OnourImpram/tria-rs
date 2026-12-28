// Some headless browsers have WebGPU but cannot present a canvas with it. This stand-in gives
// every engine the same offscreen texture instead of the canvas one. Only used with --offscreen.
(() => {
  if (!globalThis.GPUCanvasContext) return;
  const state = new WeakMap(), proto = GPUCanvasContext.prototype;
  proto.configure = function (config) { state.set(this, { ...config, texture: null }); };
  proto.unconfigure = function () { state.delete(this); };
  proto.getConfiguration = function () { return state.get(this) ?? null; };
  proto.getCurrentTexture = function () {
    const s = state.get(this), { width, height } = this.canvas;
    if (!s.texture || s.texture.width !== width || s.texture.height !== height) {
      s.texture = s.device.createTexture({ size: [width, height], format: s.format, usage: (s.usage ?? 16) | 1, viewFormats: s.viewFormats ?? [] });
    }
    this.canvas.__s = s;
    return s.texture;
  };
  globalThis.__grab = async canvas => {
    const { device, texture } = canvas.__s, { width, height } = texture, row = Math.ceil((width * 4) / 256) * 256;
    const buffer = device.createBuffer({ size: row * height, usage: 9 }), encoder = device.createCommandEncoder();
    encoder.copyTextureToBuffer({ texture }, { buffer, bytesPerRow: row }, [width, height]);
    device.queue.submit([encoder.finish()]);
    await buffer.mapAsync(1);
    const from = new Uint8Array(buffer.getMappedRange()), image = new ImageData(width, height), bgra = texture.format.startsWith('bgra');
    for (let y = 0; y < height; y += 1) for (let x = 0; x < width; x += 1) {
      const a = y * row + x * 4, b = (y * width + x) * 4;
      image.data[b] = from[a + (bgra ? 2 : 0)]; image.data[b + 1] = from[a + 1]; image.data[b + 2] = from[a + (bgra ? 0 : 2)]; image.data[b + 3] = 255;
    }
    const flat = document.createElement('canvas');
    flat.width = width; flat.height = height;
    flat.getContext('2d').putImageData(image, 0, 0);
    return flat.toDataURL('image/png');
  };
})();
