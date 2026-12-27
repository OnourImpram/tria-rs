// node start-compare.mjs --dists name=dir,name=dir --backend webgl2 --scenes empty,model [--runs 10] [--net 0,250]
//   [--engines tria,three] [--chromium path] [--channel chromium] [--headed] [--arg=--flag]
// Start times of builds beside each other, each in a browser of its own and in turns, so that a machine
// that gets slower meets all of them. `--net` is the time in which the module arrives, in milliseconds. The
// engines other than Tria.rs are taken from the first folder.
import { createServer } from 'node:http';
import { readFileSync } from 'node:fs';
import { dirname, extname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';
import { SCENES } from './src/scenes.mjs';

const here = dirname(fileURLToPath(import.meta.url)), args = process.argv.slice(2);
const value = (name, other) => { const at = args.indexOf('--' + name); return at < 0 ? other : args[at + 1]; };
const dists = value('dists', 'dist=' + resolve(here, 'dist')).split(',').map(pair => [pair.split('=')[0], resolve(pair.slice(pair.indexOf('=') + 1))]);
const backend = value('backend', 'webgl2'), runs = Number(value('runs', '10')), scenes = value('scenes', 'empty').split(',');
const nets = value('net', '0').split(',').map(Number), engines = value('engines', 'tria').split(',');
const ways = engines.flatMap(engine => (engine === 'tria' ? dists : dists.slice(0, 1)).map(([name, dir]) => ({ name: engine === 'tria' ? name : engine, engine, dir })));
const types = { '.html': 'text/html', '.js': 'text/javascript', '.wasm': 'application/wasm' }, PARTS = 24;
let dist = '', net = 0;
const server = createServer((request, response) => {
  if (request.url === '/none') return response.writeHead(200, { 'Content-Type': 'text/html' }).end('<p>');
  const [, folder = '', name = 'index.html'] = /^\/(models\/)?([\w-][\w.-]*)?(?:\?.*)?$/.exec(request.url) ?? [, 'no'];
  let body;
  try { body = readFileSync(folder === 'no' ? '' : resolve(folder ? resolve(here, 'models') : dist, name)); } catch { return response.writeHead(404).end(); }
  response.writeHead(200, { 'Content-Type': types[extname(name)] ?? 'application/octet-stream', 'Cross-Origin-Opener-Policy': 'same-origin', 'Cross-Origin-Embedder-Policy': 'require-corp' });
  if (!net || extname(name) !== '.wasm') return response.end(body);
  const part = Math.ceil(body.length / PARTS);
  for (let i = 0; i < PARTS; i += 1) {
    setTimeout(() => { response.write(body.subarray(i * part, (i + 1) * part)); if (i === PARTS - 1) response.end(); }, net * (i + 1) / PARTS);
  }
});
await new Promise(done => server.listen(0, '127.0.0.1', done));
const home = `http://127.0.0.1:${server.address().port}`, all = new Map();
for (let run = 0; run < runs; run += 1) {
  for (const scene of scenes) for (const time of nets) for (let i = 0; i < ways.length; i += 1) {
    const { name, engine, dir } = ways[(i + run) % ways.length], model = SCENES[scene].model;
    [dist, net] = [dir, time];
    const browser = await chromium.launch({
      headless: !args.includes('--headed'), args: args.filter(a => a.startsWith('--arg=')).map(a => a.slice(6)),
      ...(value('channel') ? { channel: value('channel') } : {}), ...(value('chromium') ? { executablePath: value('chromium') } : {}),
    });
    try {
      const page = await browser.newPage({ viewport: { width: 820, height: 620 } });
      await page.goto(home + '/none');
      await page.goto(`${home}/?${new URLSearchParams({ engine, backend, scene, count: SCENES[scene].counts?.[0] ?? '1', warm: '1', frames: '1', ...(model ? { model: '/models/' + model } : {}) })}`);
      await page.waitForFunction(() => window.result, null, { timeout: 60000 });
      const { load, error } = await page.evaluate(() => ({ load: window.result.load, error: window.result.error }));
      if (!load) throw new Error(`${name} ${scene}: ${error}`);
      const key = [scene, time, name].join(' ');
      all.set(key, [...(all.get(key) ?? []), load]);
    } finally { await browser.close(); }
  }
}
server.close();
const median = list => list.sort((a, b) => a - b)[Math.floor(list.length / 2)];
for (const [key, loads] of all) {
  const of = part => loads.map(load => load[part]);
  console.log(key.padEnd(26), ['import', 'start', 'firstFrame', 'total'].map(part => `${part} ${median(of(part)).toFixed(0).padStart(5)}`).join('  '), ' all', of('total').map(Math.round).join(' '));
}
