// node start-compare.mjs --dists name=dir,name=dir --backend webgl2 --scenes empty,model [--runs 10] [--net 0,250]
//   [--engines tria,three] [--chromium path] [--channel chromium] [--headed] [--arg=--flag]
// Start times of builds beside each other, each in a browser of its own and in turns, so that a machine
// that gets slower meets all of them. The engines other than Tria.rs are taken from the first folder.
// The times are those of `load` in the README: the model is there before they begin, and the first frame ends
// with a pixel read back, or on WebGPU with the word of the queue. `--net` holds back the WebAssembly module of
// Tria.rs alone, so that it arrives within so many milliseconds. It is no comparison of engines over a network.
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';
import { serve } from './serve.mjs';
import { SCENES } from './src/scenes.mjs';

const here = dirname(fileURLToPath(import.meta.url)), args = process.argv.slice(2);
const value = (name, other) => { const at = args.indexOf('--' + name); return at < 0 ? other : args[at + 1]; };
const dists = value('dists', 'dist=' + resolve(here, 'dist')).split(',').map(pair => [pair.split('=')[0], resolve(pair.slice(pair.indexOf('=') + 1))]);
const backend = value('backend', 'webgl2'), runs = Number(value('runs', '10')), scenes = value('scenes', 'empty').split(',');
const nets = value('net', '0').split(',').map(Number), engines = value('engines', 'tria').split(',');
const ways = engines.flatMap(engine => (engine === 'tria' ? dists : dists.slice(0, 1)).map(([name, dir]) => ({ name: engine === 'tria' ? name : engine, engine, dir })));
const PARTS = 24, models = resolve(here, 'models');
let dist = '', net = 0, card = '';
const { home, close } = await serve(path => (path.startsWith('/models/') ? [models, path.slice(8)] : [dist, path.slice(1) || 'index.html']), (file, body, response) => {
  if (!net || !file.endsWith('.wasm')) return false;
  const part = Math.ceil(body.length / PARTS);
  for (let i = 0; i < PARTS; i += 1) {
    setTimeout(() => { response.write(body.subarray(i * part, (i + 1) * part)); if (i === PARTS - 1) response.end(); }, net * (i + 1) / PARTS);
  }
  return true;
});
const all = new Map();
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
      const { load, error, drawnBy } = await page.evaluate(() => ({ load: window.result.load, error: window.result.error, drawnBy: window.result.drawnBy }));
      if (!load) throw new Error(`${name} ${scene}: ${error}`);
      card = JSON.stringify(drawnBy);
      const key = [scene, time, name].join(' ');
      all.set(key, [...(all.get(key) ?? []), load]);
    } finally { await browser.close(); }
  }
}
close();
console.log('drawn by', card);
const median = list => list.sort((a, b) => a - b)[Math.floor(list.length / 2)];
for (const [key, loads] of all) {
  const of = part => loads.map(load => load[part]);
  console.log(key.padEnd(26), ['import', 'start', 'firstFrame', 'total'].map(part => `${part} ${median(of(part)).toFixed(0).padStart(5)}`).join('  '), ' all', of('total').map(Math.round).join(' '));
}
