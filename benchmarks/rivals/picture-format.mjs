// node picture-format.mjs [--frames 300] [--size 1920x1080] [--channel name] [--chromium path] [--arg=--flag]
// What the format of the picture behind the canvas costs a WebGL2 frame, with no engine at all. A frame
// covers the picture twice, resolves its samples and copies it to the canvas with a last pass, which
// `canvas` leaves out: there the browser smooths the edges, as in three.js. Each frame waits for one
// pixel, so its time is that of the card.
import { chromium } from 'playwright';
import http from 'node:http';

const args = process.argv.slice(2);
const value = (n, fallback) => { const i = args.indexOf('--' + n); return i < 0 ? fallback : args[i + 1]; };
const size = value('size', '1920x1080').split('x').map(Number), frames = +value('frames', 300);

async function page([width, height], frames, kind) {
  const canvas = Object.assign(document.body.appendChild(document.createElement('canvas')), { width, height });
  const gl = canvas.getContext('webgl2', { antialias: kind === 'canvas', alpha: false, depth: kind === 'canvas', powerPreference: 'high-performance' });
  gl.getExtension('EXT_color_buffer_float');
  const [name, samples] = [kind.split(' ')[0], kind.endsWith('x1') ? 1 : 4], format = gl[name];
  const program = fragment => {
    const p = gl.createProgram();
    for (const [type, text] of [[gl.VERTEX_SHADER, 'void main() { gl_Position = vec4(gl_VertexID % 2 * 4 - 1, gl_VertexID / 2 * 4 - 1, 0, 1); }'], [gl.FRAGMENT_SHADER, fragment]]) {
      const s = gl.createShader(type); gl.shaderSource(s, '#version 300 es\nprecision highp float;' + text); gl.compileShader(s); gl.attachShader(p, s);
    }
    gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    return p;
  };
  const paint = program('out vec4 c; uniform float t; void main() { c = vec4(fract(gl_FragCoord.xy * 0.001 + t), 0.5, 1); }');
  const copy = program('out vec4 c; uniform sampler2D s; void main() { c = sqrt(texelFetch(s, ivec2(gl_FragCoord.xy), 0)); }');
  const t = gl.getUniformLocation(paint, 't');
  let picture = null, resolved = null;
  if (kind !== 'canvas') {
    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture()); gl.texStorage2D(gl.TEXTURE_2D, 1, format, width, height);
    for (const k of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, k, gl.NEAREST);
    const texture = gl.getParameter(gl.TEXTURE_BINDING_2D), target = attach => {
      const f = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, f); attach();
      if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) throw new Error('no picture of ' + kind);
      return f;
    };
    const buffer = (where, format) => {
      gl.bindRenderbuffer(gl.RENDERBUFFER, gl.createRenderbuffer());
      gl.renderbufferStorageMultisample(gl.RENDERBUFFER, samples > 1 ? samples : 0, format, width, height);
      gl.framebufferRenderbuffer(gl.FRAMEBUFFER, where, gl.RENDERBUFFER, gl.getParameter(gl.RENDERBUFFER_BINDING));
    };
    const show = () => gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, texture, 0);
    if (samples > 1) resolved = target(show);
    picture = target(() => { if (samples > 1) buffer(gl.COLOR_ATTACHMENT0, format); else show(); buffer(gl.DEPTH_ATTACHMENT, gl.DEPTH_COMPONENT24); });
  }
  gl.viewport(0, 0, width, height); gl.depthFunc(gl.LEQUAL);
  const pixel = new Uint8Array(4), gaps = [];
  for (let i = 0; i < frames + 20; i++) {
    const from = performance.now();
    gl.bindFramebuffer(gl.FRAMEBUFFER, picture); gl.enable(gl.DEPTH_TEST); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.useProgram(paint);
    for (const k of [0, 1]) { gl.uniform1f(t, i * 0.01 + k); gl.drawArrays(gl.TRIANGLES, 0, 3); }
    if (resolved) {
      gl.bindFramebuffer(gl.READ_FRAMEBUFFER, picture); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, resolved);
      gl.blitFramebuffer(0, 0, width, height, 0, 0, width, height, gl.COLOR_BUFFER_BIT, gl.NEAREST);
      gl.invalidateFramebuffer(gl.READ_FRAMEBUFFER, [gl.COLOR_ATTACHMENT0, gl.DEPTH_ATTACHMENT]);
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    if (picture) { gl.disable(gl.DEPTH_TEST); gl.useProgram(copy); gl.drawArrays(gl.TRIANGLES, 0, 3); }
    gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel);
    if (i >= 20) gaps.push(performance.now() - from);
    if (i % 20 === 0) await new Promise(requestAnimationFrame);
  }
  if (gl.getError()) throw new Error('OpenGL error');
  return { frame: +gaps.sort((a, b) => a - b)[frames >> 1].toFixed(2), best: +gaps[frames / 20 | 0].toFixed(2) };
}

const server = http.createServer((_, r) => r.end('<!doctype html><body>')).listen(0);
await new Promise(r => server.once('listening', r));
const browser = await chromium.launch({ headless: !process.env.DISPLAY, channel: value('channel', undefined), executablePath: value('chromium', undefined), args: args.filter(a => a.startsWith('--arg=')).map(a => a.slice(6)) });
for (let round = 0; round < 3; round++) for (const kind of ['canvas', 'RGBA16F x4', 'SRGB8_ALPHA8 x4', 'RGBA16F x1', 'SRGB8_ALPHA8 x1']) {
  const tab = await browser.newPage(); await tab.goto(`http://127.0.0.1:${server.address().port}`);
  console.log(JSON.stringify({ round, kind, ...await tab.evaluate(`(${page})(${JSON.stringify(size)}, ${frames}, ${JSON.stringify(kind)})`) }));
  await tab.close();
}
await browser.close(); server.close();
