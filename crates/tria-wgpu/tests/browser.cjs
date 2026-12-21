// Optional local integration test. Build web/pkg, then run with Playwright
// installed in the Node environment. Only the four demo files are served.
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const { createServer } = require('node:http')
const { readFileSync } = require('node:fs')
const { join } = require('node:path')

const allowed = new Map([
  ['/', ['index.html', 'text/html; charset=utf-8']],
  ['/viewer.js', ['viewer.js', 'text/javascript']],
  ['/pkg/tria_wgpu.js', ['pkg/tria_wgpu.js', 'text/javascript']],
  ['/pkg/tria_wgpu_bg.wasm', ['pkg/tria_wgpu_bg.wasm', 'application/wasm']],
])
const server = createServer((req, res) => {
  const item = allowed.get(req.url)
  if (!item) { res.writeHead(404).end(); return }
  try {
    const data = readFileSync(join(__dirname, '..', 'web', item[0]))
    res.writeHead(200, { 'Content-Type': item[1] })
    res.end(data)
  } catch (error) {
    res.writeHead(500).end(String(error))
  }
})
async function main() {
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve))
  const browser = await chromium.launch({
    executablePath: process.env.TRIA_CHROMIUM || undefined,
    args: ['--enable-unsafe-webgpu', '--enable-unsafe-swiftshader', '--use-angle=vulkan', '--enable-features=Vulkan', '--use-vulkan=swiftshader', '--disable-vulkan-surface'],
  })
  try {
    const page = await browser.newPage({ viewport: {width: 960, height: 640}, reducedMotion: 'reduce' })
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    page.on('console', message => {
      if (message.type() === 'error') errors.push(message.text())
    })
    console.log('Testing Chromium ' + browser.version())
    await page.goto('http://127.0.0.1:' + server.address().port + '/')
    const raf = () => page.evaluate(() => new Promise(resolve => {
      requestAnimationFrame(() => requestAnimationFrame(() => resolve()))
    }))
    await page.waitForFunction(() => document.querySelector('#status').hasAttribute('data-live')
      || document.querySelector('#message').textContent.length > 0)
    assert.equal(await page.locator('#message').textContent(), '')
    assert.match(await page.locator('#stats').textContent(), /81 instances.*5 color draws.*66,096 triangles/)
    const canvas = page.locator('canvas')
    await raf()
    const before = await canvas.screenshot()
    assert.ok(before.length > 12000, 'canvas should contain more than a clear color')
    const corner = await page.evaluate(async png => {
      const bitmap = await createImageBitmap(new Blob([Uint8Array.from(atob(png), c => c.charCodeAt(0))], { type: 'image/png' }))
      const pixel = document.createElement('canvas').getContext('2d')
      pixel.drawImage(bitmap, 5, 200, 1, 1, 0, 0, 1, 1)
      return [...pixel.getImageData(0, 0, 1, 1).data]
    }, before.toString('base64'))
    assert.ok([18,30,43,255].every((v,i) => Math.abs(v - corner[i]) <= 2), 'sRGB output mismatch ' + corner)
    await page.locator('#in').click()
    await raf()
    const zoomed = await canvas.screenshot()
    assert.ok(!before.equals(zoomed), 'zoom control did not redraw the canvas')
    await page.locator('#reset').click()
    await raf()
    const reset = await canvas.screenshot()
    assert.ok(before.equals(reset), 'paused reset should restore the initial camera')
    await page.locator('#play').click()
    await raf()
    assert.equal(await page.locator('#play').textContent(), 'Pause')
    await page.locator('#play').click()
    await raf()
    const advanced = await canvas.screenshot()
    assert.ok(!advanced.equals(reset), 'animation did not advance')
    await page.setViewportSize({width: 390, height: 740})
    await raf()
    assert.ok(await canvas.evaluate(c => c.width === c.clientWidth && c.height === c.clientHeight))
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    assert.equal(await page.locator('#message').textContent(), '')
    const destroyed = await canvas.evaluate(async c => {
      const device = c.getContext('webgpu').getConfiguration?.()?.device
      if (!device) return false
      device.destroy()
      await device.lost
      return true
    })
    if (destroyed) {
      await raf()
      await page.locator('#in').click()
      await page.waitForFunction(() => document.querySelector('#message').textContent.length > 0)
      assert.match(await page.locator('#message').textContent(), /graphics device lost/)
      console.log('Device loss surfaced to the application')
    }
    assert.deepEqual(errors, [])
    console.log('WebGPU presentation, sRGB transfer, reset, zoom, time advance and portrait resize passed')
  } finally {
    await browser.close()
  }
}
main().catch(error => { console.error(error); process.exitCode = 1 }).finally(() => server.close())
