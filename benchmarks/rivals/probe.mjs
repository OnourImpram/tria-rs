// node probe.mjs [name ...]: which adapter a page gets for WebGL2 and WebGPU with each set of browser flags.
import { chromium } from 'playwright';
import http from 'node:http';

const vulkan = ['--use-gl=angle', '--use-angle=vulkan', '--enable-features=Vulkan'], common = ['--no-sandbox', '--ignore-gpu-blocklist', '--enable-unsafe-webgpu'];
const sets = {
  vulkan,
  gl: ['--use-gl=angle', '--use-angle=gl-egl'],
  'vulkan-high': [...vulkan, '--use-webgpu-power-preference=force-high-performance'],
  'vulkan-default-adapter': [...vulkan, '--use-webgpu-adapter=default', '--disable-software-rasterizer'],
  'vulkan-nosurface': [...vulkan, '--disable-vulkan-surface'],
  'vulkan-toggles': [...vulkan, '--enable-dawn-features=allow_unsafe_apis', '--disable-dawn-features=disallow_unsafe_apis', '--enable-webgpu-developer-features'],
  'gl-webgpu-vulkan': ['--use-gl=angle', '--use-angle=gl-egl', '--enable-features=Vulkan,DefaultANGLEVulkan,VulkanFromANGLE'],
  'gles-adapter': ['--use-gl=angle', '--use-angle=gl-egl', '--use-webgpu-adapter=opengles'],
  'vulkan-headed': [...vulkan, 'HEADED'],
  'vulkan-headed-x11': [...vulkan, '--ozone-platform=x11', '--disable-vulkan-surface', 'HEADED'],
};
const server = http.createServer((q, r) => r.end('<p>probe'));
await new Promise(done => server.listen(0, '127.0.0.1', done));
const wanted = process.argv.slice(2);
for (const [name, flags] of Object.entries(sets)) {
  if (wanted.length && !wanted.includes(name)) continue;
  const headed = flags.includes('HEADED');
  try {
    const browser = await chromium.launch({ channel: 'chromium', headless: !headed, args: [...common, ...flags.filter(f => f !== 'HEADED')], timeout: 60000 });
    const page = await browser.newPage();
    await page.goto(`http://127.0.0.1:${server.address().port}`);
    const found = await page.evaluate(async () => {
      const gl = document.createElement('canvas').getContext('webgl2'), info = gl?.getExtension('WEBGL_debug_renderer_info'), adapters = {};
      for (const [k, o] of Object.entries({ plain: {}, high: { powerPreference: 'high-performance' }, compat: { featureLevel: 'compatibility' } })) {
        try { const a = await navigator.gpu?.requestAdapter(o); adapters[k] = a ? [a.info.vendor, a.info.architecture, a.info.description, a.isFallbackAdapter ?? a.info.isFallbackAdapter].join(' ') : 'none'; } catch (e) { adapters[k] = String(e).slice(0, 100); }
      }
      return { webgl2: gl ? gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER) : null, webgpu: adapters };
    });
    console.log(name, browser.version(), JSON.stringify(found));
    await page.goto('chrome://gpu').catch(() => {});
    await page.waitForTimeout(1500);
    const text = await page.evaluate(() => { const all = n => [...n.childNodes].map(c => c.nodeType === 3 ? c.textContent : (c.shadowRoot ? all(c.shadowRoot) : '') + all(c) + (/^(TR|LI|DIV|H\d|P)$/.test(c.tagName) ? '\n' : ' ')).join(''); return all(document.body); }).catch(() => '');
    console.log(text.split('\n').filter(l => /webgpu|dawn|adapter|vulkan/i.test(l) && l.length < 300).slice(0, 25).map(l => '    ' + l.trim().replace(/\s+/g, ' ')).join('\n'));
    await browser.close();
  } catch (e) { console.log(name, 'failed', String(e).slice(0, 300)); }
}
server.close();
