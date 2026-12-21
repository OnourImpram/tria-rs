// Run with Playwright installed locally or resolvable through NODE_PATH.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
const { resolve } = require('node:path');
const { readFileSync, writeFileSync, mkdirSync } = require('node:fs');

const target = pathToFileURL(resolve('dist/Tria-Studio.html')).href;
const output = resolve(process.argv[2] || 'dist/test');
mkdirSync(output, { recursive: true });

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_BIN || undefined,
    args: [
      '--enable-unsafe-webgpu',
      '--enable-unsafe-swiftshader',
      '--use-angle=vulkan',
      '--enable-features=Vulkan',
      '--use-vulkan=swiftshader',
      '--disable-vulkan-surface',
    ],
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 1360, height: 840 },
      reducedMotion: 'reduce',
    });
    page.setDefaultTimeout(60000);
    const errors = [];
    const external = [];
    page.on('pageerror', e => { errors.push(e.message); console.error(e); });
    page.on('console', m => {
      if (m.type() === 'error') errors.push(m.text());
      console.error(m.text().slice(0, 500));
    });
    page.on('request', r => { if (/^https?:/.test(r.url())) external.push(r.url()); });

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

    await page.goto(target);
    try {
      await wait('instances', '16');
    } catch (e) {
      console.error('Boot notice:', await read('notice'));
      throw e;
    }

    const gallery = await counts();
    console.log('Scene 01 (glTF PBR Gallery):', gallery);
    assert.match(gallery[0], /WebGPU|CPU/);
    await snap('studio-01-gallery');

    // Raycast pick in viewport + check hierarchy tree sync
    const rect = await page.locator('#viewport').boundingBox();
    await page.mouse.click(rect.x + rect.width / 2, rect.y + rect.height / 2);
    const hit = await read('picked');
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
    const pixelTest = await page.evaluate(async data => {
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

    // Exercise ALL 10 Rust-rendered showcase scenes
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
    for (let i = 1; i < expectedNames.length; i++) {
      await page.locator('#choices button').nth(i).click();
      await wait('name', expectedNames[i]);
      if (i === 5) {
        await page.click('#drop-sphere');
        await page.click('#drop-box');
        await wait('phys-count', 'bodies');
      } else if (i === 7) {
        await page.selectOption('#shader-preset', '6'); // displaced_waves
        await wait('shader-stage', 'VERT + FRAG');
        const wgsl = await read('wgsl-code');
        assert(wgsl.includes('@vertex') && wgsl.includes('fn fs_main'));
      } else if (i === 8) {
        await page.selectOption('#part-preset', '2'); // galaxy
      } else if (i === 9) {
        await page.selectOption('#lod-mode', '3'); // Force LOD2
        await page.selectOption('#lod-mode', '0'); // Auto Octree + QEM
      }
      if (i === 3 || i === 5 || i === 6 || i === 7 || i === 9) {
        await snap(`studio-${String(i + 1).padStart(2, '0')}`);
      }
    }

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
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await snap('studio-mobile');

    assert.deepEqual(errors, []);
    assert.deepEqual(external, []);

    const sha256 = require('node:crypto')
      .createHash('sha256')
      .update(readFileSync(resolve('dist/Tria-Studio.html')))
      .digest('hex');
    const report = {
      version: '1.0.0',
      sha256,
      chromium: browser.version(),
      pixelTest,
      gallery,
      hit,
      scenesVerified: expectedNames.length,
      errors,
      external,
    };
    writeFileSync(resolve(output, 'browser.json'), JSON.stringify(report, null, 2) + '\n');
    console.log(report);
  } finally {
    await browser.close();
  }
})().catch(e => {
  console.error(e);
  process.exitCode = 1;
});
