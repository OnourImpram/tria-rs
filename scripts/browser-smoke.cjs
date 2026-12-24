// Run with Playwright installed locally or resolvable through NODE_PATH.
// Supports TRIA_BROWSER=chromium|firefox|webkit (default chromium), TRIA_MOBILE=1, TRIA_HTTP=1.
// TRIA_PAGE=web tests packages/tria-web/examples/gpu.html, with the package built by tsc, not the Studio.
const playwright = require('playwright');
const assert = require('node:assert/strict');
const http = require('node:http');
const { pathToFileURL } = require('node:url');
const { extname, resolve, sep } = require('node:path');
const { readFileSync, writeFileSync, mkdirSync } = require('node:fs');
const os = require('node:os');
const {inspectCanvas, inspectStudioCanvas, assertBackend, assertWidth} = require('./browser-evidence.cjs');
const {installStudioGpuFence} = require('./studio-gpu-fence.cjs');
const chromeProfile = process.env.TRIA_CHROMIUM_PROFILE || 'default';
if (!['default','software-vulkan'].includes(chromeProfile)) throw new Error('Unknown Chromium profile: '+chromeProfile);

const browserName = (process.env.TRIA_BROWSER || 'chromium').toLowerCase();
const mobileMode = process.env.TRIA_MOBILE === '1';
const urlHash = process.env.TRIA_HASH || (mobileMode ? '#cpu' : '');
const expectBackend = process.env.TRIA_EXPECT_BACKEND ? new RegExp(process.env.TRIA_EXPECT_BACKEND) : /WebGPU|WebGL2|CPU/;
const webPackage = process.env.TRIA_PAGE === 'web';
const useHttp = process.env.TRIA_HTTP === '1' || browserName !== 'chromium';
const htmlPath = resolve('dist/Tria-Studio.html');
const output = resolve(process.argv[2] || 'dist/test');
mkdirSync(output, { recursive: true });

if (!['chromium', 'firefox', 'webkit'].includes(browserName)) {
  throw new Error(`Unsupported TRIA_BROWSER=${browserName}`);
}

const expectedNames = [
  'glTF PBR Gallery',
  'Physical PBR Matrix',
  '4-Cascade CSM Shadows',
  'Clustered Forward+ (64 Lights)',
  'GPU Skinning, Morph & IK',
  '6-DOF Physics Sandbox',
  '3D Gaussian Splatting',
  'Live Shader Graph',
  'Deterministic Particles',
  'SDF/fBm Terrain + QEM LOD + Octree',
];

function startLocalServer(htmlBytes) {
  return new Promise((res, rej) => {
    const server = http.createServer((req, resp) => {
      resp.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
      resp.end(htmlBytes);
    });
    server.on('error', rej);
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address();
      res({ server, url: `http://127.0.0.1:${addr.port}/Tria-Studio.html` });
    });
  });
}

function startPackageServer() {
  const root = resolve('packages/tria-web');
  const types = { '.html': 'text/html', '.js': 'text/javascript', '.wasm': 'application/wasm' };
  return new Promise((res, rej) => {
    const server = http.createServer((req, resp) => {
      const path = resolve(root, '.' + new URL(req.url, 'http://localhost').pathname);
      try {
        assert(path.startsWith(root + sep));
        const data = readFileSync(path);
        resp.writeHead(200, { 'Content-Type': types[extname(path)] || 'application/octet-stream' });
        resp.end(data);
      } catch {
        resp.writeHead(path.endsWith('favicon.ico') ? 204 : 404).end();
      }
    });
    server.on('error', rej);
    server.listen(0, '127.0.0.1', () => {
      res({ server, url: `http://127.0.0.1:${server.address().port}/examples/gpu.html` });
    });
  });
}

/** Draws the example of `@tria-rs/web/gpu` and counts the colors of what the screen shows. */
async function smokeWebPackage(page, url) {
  const backend = process.env.TRIA_WEB_BACKEND || 'auto';
  await page.goto(`${url}?backend=${backend}`);
  await page.waitForFunction(() => /triangles|Failed|Stopped/.test(document.getElementById('status').textContent));
  const status = await page.locator('#status').innerText();
  console.log(`[${browserName}] @tria-rs/web/gpu, backend=${backend}: ${status}`);
  assert.match(status, /triangles/);
  assert.match(status, expectBackend);
  const canvas = page.locator('#view');
  // Negative control: keep the genuine backend, telemetry and HUD; remove only the drawn image.
  if (process.env.TRIA_FLAT_CONTROL==='1') await canvas.evaluate(el=>{ el.style.opacity='0'; });
  const pixels=await inspectCanvas(page,canvas,resolve(output,'web-gpu.png'),'web');
  console.log('Canvas evidence:',pixels);
  return {backend:status,requestedBackend:backend,pixels};
}

(async () => {
  const htmlBytes = webPackage ? Buffer.alloc(0) : readFileSync(htmlPath);
  const sha256 = require('node:crypto').createHash('sha256').update(htmlBytes).digest('hex');
  const local = webPackage ? await startPackageServer() : useHttp ? await startLocalServer(htmlBytes) : null;
  const target = local ? local.url : pathToFileURL(htmlPath).href;

  const launchOpts = {
    executablePath: browserName === 'chromium' ? (process.env.CHROME_BIN || undefined) : undefined,
  };
  if (browserName === 'chromium') {
    if (process.platform === 'win32') {
      launchOpts.channel = 'chromium';
      launchOpts.args = [
        '--enable-unsafe-webgpu',
        '--enable-unsafe-swiftshader',
        '--ignore-gpu-blocklist',
        '--use-gl=angle',
        '--use-angle=swiftshader',
      ];
    } else {
      launchOpts.args = [
        '--enable-unsafe-webgpu',
        '--enable-unsafe-swiftshader',
        '--use-angle=vulkan',
        '--enable-features=Vulkan',
        '--use-vulkan=swiftshader',
        '--disable-vulkan-surface',
      ];
    }
  } else if (browserName === 'firefox') {
    launchOpts.firefoxUserPrefs = {
      'webgl.force-enabled': true,
    };
  }

  if (chromeProfile === 'software-vulkan') {
    assert(browserName === 'chromium' && process.platform === 'linux', 'software-vulkan needs Linux Chromium');
    const icd=process.env.TRIA_VULKAN_ICD || process.env.VK_ICD_FILENAMES;
    assert(icd, 'Set TRIA_VULKAN_ICD to the software Vulkan ICD JSON file');
    assert(require('node:fs').statSync(icd).isFile(), 'Vulkan ICD file does not exist');
    launchOpts.env={...process.env,VK_ICD_FILENAMES:icd,VK_DRIVER_FILES:icd};
    launchOpts.args=['--enable-unsafe-webgpu','--enable-unsafe-swiftshader','--use-angle=vulkan',
      '--enable-features=Vulkan','--use-vulkan=swiftshader','--disable-vulkan-surface'];
  }
  const browser = await playwright[browserName].launch(launchOpts);
  try {
    const contextOpts = {
      viewport: mobileMode ? { width: 390, height: 844 } : { width: 1360, height: 840 },
      reducedMotion: 'reduce',
    };
    if (mobileMode && browserName !== 'firefox') {
      contextOpts.isMobile = true;
      contextOpts.hasTouch = true;
    }
    const context = await browser.newContext(contextOpts);
    const page = await context.newPage();
    page.setDefaultTimeout(60000);
    const errors = [];
    const external = [];
    page.on('pageerror', e => {
      errors.push(e.message);
      console.error(e);
    });
    page.on('console', m => {
      if (m.type() === 'error') errors.push(m.text());
      console.error(m.text().slice(0, 500));
    });
    page.on('request', r => {
      const url = r.url();
      if (/^https?:/.test(url) && !url.startsWith('http://127.0.0.1:')) {
        external.push(url);
      }
    });

    if (webPackage) {
      const result=await smokeWebPackage(page, target);
      assert.deepEqual(errors, []);
      assert.deepEqual(external, []);
      writeFileSync(resolve(output,'smoke-report.json'),JSON.stringify({...result,browser:browserName,
        browserVersion:browser.version(),profile:chromeProfile,platform:os.platform(),errors,external},null,2)+'\n');
      return;
    }

    const read = id => page.locator('#' + id).innerText();
    const wait = (id, text) =>
      page.waitForFunction(
        ([elId, value]) => document.getElementById(elId)?.textContent?.includes(value),
        [id, text],
        { timeout: 60000 }
      );
    const snap = async name => {
      await page.waitForTimeout(250);
      await page.screenshot({ path: resolve(output, name + '.png'), fullPage: true });
    };
    const counts = async () => Promise.all(['backend', 'instances', 'draw', 'tri'].map(read));

    await installStudioGpuFence(page);
    await page.goto(target + urlHash);
    try {
      await wait('instances', '16');
    } catch (e) {
      console.error('Boot notice:', await read('notice'));
      throw e;
    }

    const gallery = await counts();
    const noticeText = (await read('notice')).trim();
    console.log(`[${browserName}${mobileMode ? ':mobile' : ''}${urlHash}] Scene 01 (glTF PBR Gallery):`, gallery, noticeText ? `notice=${noticeText}` : '');
    const scenes=[];
    const verifyWidth=async (scene)=>{
      // innerWidth can itself expand to the overflowing content on mobile. Compare to the
      // emulated viewport we actually requested, not to another measurement of that overflow.
      const expected=page.viewportSize().width;
      const dimensions=await page.evaluate(()=>({document:document.documentElement.scrollWidth,
        viewport:document.getElementById('viewport').getBoundingClientRect().width}));
      assertWidth(dimensions,expected,scene);
      return {expected,...dimensions};
    };
    const verifyScene=async (i)=>{
      await page.waitForFunction(index=>['cpu','gpu'].some(id=>{
        const c=document.getElementById(id);
        return c && !c.hidden && c.dataset.renderedScene===String(index);
      }),i);
      const label=await read('backend');
      assertBackend(label,expectBackend,gallery[0],i);
      const id=label.includes('CPU') ? 'cpu' : 'gpu';
      const canvas=page.locator('#'+id);
      if(i===0 && process.env.TRIA_FLAT_CONTROL==='1') await canvas.evaluate(el=>{el.style.opacity='0';});
      const pixels=await inspectStudioCanvas(page,canvas,resolve(output,'canvas-'+String(i+1).padStart(2,'0')+'.png'),i,label,
        scenes.map(entry=>entry.pixels.sha256));
      assert(!scenes.some(entry=>entry.pixels.sha256===pixels.sha256),'Identical canvas across distinct scenes: '+i);
      assertBackend(await read('backend'),expectBackend,gallery[0],i);
      const layout=mobileMode ? await verifyWidth(expectedNames[i]) : undefined;
      scenes.push({index:i,name:expectedNames[i],backend:label,pixels,layout});
    };
    await verifyScene(0);
    await snap('studio-01-gallery');

    let hit = 'skipped';
    let pixelTest = null;
    if (!mobileMode && browserName === 'chromium') {
      // Raycast pick in viewport + check hierarchy tree sync
      const rect = await page.locator('#viewport').boundingBox();
      await page.mouse.click(rect.x + rect.width / 2, rect.y + rect.height / 2);
      hit = await read('picked');
      assert.notEqual(hit, '—');

      // Orbit, wheel zoom, reset
      await page.mouse.down();
      await page.mouse.move(rect.x + rect.width * 0.62, rect.y + rect.height * 0.48, { steps: 4 });
      await page.mouse.up();
      await page.mouse.wheel(0, 80);
      await page.click('#reset');

      // Real PNG export & pixel verification
      const savePng = page.waitForEvent('download');
      await page.click('#shot');
      const png = await savePng;
      await png.saveAs(resolve(output, 'export.png'));
      pixelTest = await page.evaluate(async data => {
        const img = new Image();
        img.src = 'data:image/png;base64,' + data;
        await img.decode();
        const c = document.createElement('canvas');
        c.width = img.width;
        c.height = img.height;
        const ctx = c.getContext('2d');
        ctx.drawImage(img, 0, 0);
        const pixels = ctx.getImageData(0, 0, c.width, c.height).data;
        const bg = Array.from(pixels.slice(0, 3));
        let covered = 0;
        for (let i = 0; i < pixels.length; i += 4) {
          if (
            Math.abs(pixels[i] - bg[0]) > 8 ||
            Math.abs(pixels[i + 1] - bg[1]) > 8 ||
            Math.abs(pixels[i + 2] - bg[2]) > 8
          ) {
            covered++;
          }
        }
        return { width: img.width, height: img.height, bg, covered };
      }, readFileSync(resolve(output, 'export.png')).toString('base64'));
      console.log('Export PNG pixels:', pixelTest);
      assert(pixelTest.width > 200 && pixelTest.height > 200);
      assert(pixelTest.covered > 5000);

      // Real Scene JSON export via tria::serialize
      const saveJson = page.waitForEvent('download');
      await page.click('#export-json');
      const jsonDl = await saveJson;
      await jsonDl.saveAs(resolve(output, 'export-scene.json'));
      const parsedScene = JSON.parse(readFileSync(resolve(output, 'export-scene.json'), 'utf8'));
      assert.equal(parsedScene.version, '1.0.0');
      assert(Array.isArray(parsedScene.nodes) && parsedScene.nodes.length > 0);
    }

    // Exercise ALL 10 Rust-rendered showcase scenes
    for (let i = 1; i < expectedNames.length; i++) {
      const btn = page.locator('#choices button').nth(i);
      await btn.scrollIntoViewIfNeeded();
      await btn.click();
      await wait('name', expectedNames[i]);
      if (i === 5) {
        await page.locator('#drop-sphere').scrollIntoViewIfNeeded();
        await page.click('#drop-sphere');
        await page.click('#drop-box');
        await wait('phys-count', 'bodies');
      } else if (i === 7) {
        await page.locator('#shader-preset').scrollIntoViewIfNeeded();
        await page.selectOption('#shader-preset', '6'); // displaced_waves
        await wait('shader-stage', 'VERT + FRAG');
        const wgsl = await read('wgsl-code');
        assert(wgsl.includes('@vertex') && wgsl.includes('fn fs_main'));
      } else if (i === 8) {
        await page.locator('#part-preset').scrollIntoViewIfNeeded();
        await page.selectOption('#part-preset', '2'); // galaxy
      } else if (i === 9) {
        await page.locator('#lod-mode').scrollIntoViewIfNeeded();
        await page.selectOption('#lod-mode', '3'); // Force LOD2
        await page.selectOption('#lod-mode', '0'); // Auto Octree + QEM
      }
      await verifyScene(i);
      if (!mobileMode && (i === 3 || i === 5 || i === 6 || i === 7 || i === 9)) {
        await snap(`studio-${String(i + 1).padStart(2, '0')}`);
      }
    }

    if (!mobileMode && browserName === 'chromium') {
      // Switch to real Rust/WASM CPU fallback and verify Inspector + local asset loading
      await page.selectOption('#engine', 'cpu');
      await wait('backend', 'CPU');
      await snap('studio-cpu');

      await page.setInputFiles('#file', {
        name: 'test.obj',
        mimeType: 'text/plain',
        buffer: Buffer.from('v -1 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n'),
      });
      await wait('name', 'test.obj');
      await wait('tri', '1');

      // Invalid GLB recovery preserves current scene
      await page.setInputFiles('#file', {
        name: 'bad.glb',
        mimeType: 'application/octet-stream',
        buffer: Buffer.from('glTF'),
      });
      await wait('notice', 'Could not load asset');
      assert.equal(await read('name'), 'test.obj');

      // Local 3DGS PLY load
      const asciiPly =
        'ply\nformat ascii 1.0\nelement vertex 2\n' +
        'property float x\nproperty float y\nproperty float z\n' +
        'property float f_dc_0\nproperty float f_dc_1\nproperty float f_dc_2\n' +
        'property float opacity\nproperty float scale_0\nproperty float scale_1\nproperty float scale_2\n' +
        'property float rot_0\nproperty float rot_1\nproperty float rot_2\nproperty float rot_3\n' +
        'end_header\n' +
        '0 0 0 1.0 0.5 0.0 2.0 -1.5 -1.5 -1.5 1 0 0 0\n' +
        '0.5 0.2 0 0.0 1.0 0.5 2.0 -1.5 -1.5 -1.5 1 0 0 0\n';
      await page.setInputFiles('#file', {
        name: 'sample.ply',
        mimeType: 'application/octet-stream',
        buffer: Buffer.from(asciiPly),
      });
      await wait('name', 'sample.ply');
      await wait('splat-badge', '2 splats');

      // Mobile responsive width check (390px, CPU-only boot)
      await page.setViewportSize({ width: 390, height: 844 });
      await page.goto(target + '#cpu');
      await page.reload();
      await wait('backend', 'CPU');
      await wait('instances', '16');
      await verifyWidth('responsive layout');
      await snap('studio-mobile');
    } else if (mobileMode) {
      await verifyWidth('responsive layout');
      await snap('studio-mobile');
    }

    assert.deepEqual(errors, []);
    assert.deepEqual(external, []);

    const report = {
      version: '1.0.0',
      browser: browserName,
      browserVersion: browser.version(),
      mobile: mobileMode,
      deviceEvidence: mobileMode ? 'desktop-browser mobile viewport emulation; not physical iOS/Android' : 'desktop browser',
      browserProfile: chromeProfile, sceneEvidence:scenes,
      platform: `${os.platform()}-${os.arch()}`,
      backend: gallery[0],
      sha256,
      pixelTest,
      gallery,
      hit,
      scenesPassed: scenes.length,
      scenesVerified: scenes.length,
      errors,
      external_requests: external,
      external,
    };
    writeFileSync(resolve(output, 'smoke-report.json'), JSON.stringify(report, null, 2) + '\n');
    if (browserName === 'chromium' && !mobileMode) {
      writeFileSync(resolve(output, 'browser.json'), JSON.stringify(report, null, 2) + '\n');
    }
    console.log(report);
  } finally {
    await browser.close();
    if (local) {
      local.server.close();
    }
  }
})().catch(e => {
  console.error(e);
  process.exitCode = 1;
});
