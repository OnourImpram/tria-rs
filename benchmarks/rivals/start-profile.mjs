// node start-profile.mjs --engine tria --backend webgl2 --scene model [--count 1] [--runs 5] [--dist dir]
//   [--chromium path] [--channel chromium] [--headed] [--arg=--flag]
// Where the start of a page goes: the functions of the page with the most time of their own up to the first
// picture, by the sampling profiler of the browser. A call that waits for the graphics card shows the wait.
import { createServer } from 'node:http';
import { readFileSync } from 'node:fs';
import { dirname, extname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';
import { SCENES } from './src/scenes.mjs';

const here = dirname(fileURLToPath(import.meta.url)), args = process.argv.slice(2);
const value = (name, other) => { const at = args.indexOf('--' + name); return at < 0 ? other : args[at + 1]; };
const engine = value('engine', 'tria'), backend = value('backend', 'webgl2'), scene = value('scene', 'model');
const count = value('count', '1'), runs = Number(value('runs', '5')), dist = resolve(value('dist', resolve(here, 'dist')));
const types = { '.html': 'text/html', '.js': 'text/javascript', '.wasm': 'application/wasm' };
const server = createServer((request, response) => {
  // A browser with a window refuses to stay on a page that is not there.
  if (request.url === '/none') return response.writeHead(200, { 'Content-Type': 'text/html' }).end('<p>');
  // Names alone: nothing beside the two folders is served.
  const [, folder = '', name = 'index.html'] = /^\/(models\/)?([\w-][\w.-]*)?(?:\?.*)?$/.exec(request.url) ?? [, 'no'];
  let body;
  try { body = readFileSync(folder === 'no' ? '' : resolve(folder ? resolve(here, 'models') : dist, name)); } catch { return response.writeHead(404).end(); }
  response.writeHead(200, { 'Content-Type': types[extname(name)] ?? 'application/octet-stream', 'Cross-Origin-Opener-Policy': 'same-origin', 'Cross-Origin-Embedder-Policy': 'require-corp' }).end(body);
});
await new Promise(done => server.listen(0, '127.0.0.1', done));
const home = `http://127.0.0.1:${server.address().port}`, median = list => list.sort((a, b) => a - b)[Math.floor(list.length / 2)];
const times = new Map(), loads = [];
for (let run = 0; run < runs; run += 1) {
  const browser = await chromium.launch({
    headless: !args.includes('--headed'), args: args.filter(a => a.startsWith('--arg=')).map(a => a.slice(6)),
    ...(value('channel') ? { channel: value('channel') } : {}), ...(value('chromium') ? { executablePath: value('chromium') } : {}),
  });
  try {
    const page = await browser.newPage({ viewport: { width: 820, height: 620 } }), profiler = await page.context().newCDPSession(page);
    await page.goto(home + '/none');
    await profiler.send('Profiler.enable');
    await profiler.send('Profiler.setSamplingInterval', { interval: 200 });
    await profiler.send('Profiler.start');
    const model = SCENES[scene].model;
    await page.goto(`${home}/?${new URLSearchParams({ engine, backend, scene, count, warm: '1', frames: '1', ...(model ? { model: '/models/' + model } : {}) })}`);
    await page.waitForFunction(() => window.result, null, { timeout: 120000 });
    const { profile } = await profiler.send('Profiler.stop'), own = new Map();
    const by = new Map(profile.nodes.map(node => [node.id, node.callFrame]));
    profile.samples.forEach((id, i) => {
      const { functionName, url, lineNumber, columnNumber } = by.get(id);
      const name = `${functionName || '(no name)'} ${url.split('/').pop()}:${lineNumber}:${columnNumber}`;
      own.set(name, (own.get(name) ?? 0) + profile.timeDeltas[i] / 1000);
    });
    for (const [name, ms] of own) times.set(name, [...(times.get(name) ?? []), ms]);
    loads.push(await page.evaluate(() => window.result.load));
  } finally { await browser.close(); }
}
server.close();
console.log(engine, backend, scene, count, JSON.stringify(Object.fromEntries(Object.keys(loads[0]).map(key => [key, median(loads.map(load => load[key]))]))));
const rows = [...times].map(([name, list]) => [name, median([...list, ...Array(runs - list.length).fill(0)])]);
for (const [name, ms] of rows.sort((a, b) => b[1] - a[1]).slice(0, 25)) console.log(ms.toFixed(1).padStart(7), name);
