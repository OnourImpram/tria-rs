// Memory of the NVIDIA card that is in use, in MiB, and a check that the number means something:
//   node card.mjs [--chromium path] [--channel chromium] [--headed] [--arg=--flag]
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const wait = ms => new Promise(done => setTimeout(done, ms));

/** What `nvidia-smi` says of the whole card, or null without one. */
export function cardMiB() {
  try { return Number(execFileSync('nvidia-smi', ['--query-gpu=memory.used', '--format=csv,noheader,nounits', '--id=0'], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] })); } catch { return null; }
}

/** Which card it is and how fast it runs at this moment, or null without one. */
export function cardState() {
  try {
    const [name, driver, clock, temperature, memory, state] = execFileSync('nvidia-smi', ['--query-gpu=name,driver_version,clocks.gr,temperature.gpu,clocks.mem,pstate', '--format=csv,noheader,nounits', '--id=0'], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim().split(', ');
    return { name, driver, clockMHz: Number(clock), celsius: Number(temperature), memoryClockMHz: Number(memory), state };
  } catch { return null; }
}

/** A `drawnBy` as one line. */
export const deviceName = by => by.renderer ?? [by.vendor, by.architecture, by.isFallbackAdapter ? 'fallback' : ''].filter(Boolean).join(' ');

/** `cardMiB` once it stands still: a browser that was closed gives its memory back a little later. */
export async function settledCardMiB() {
  let last = cardMiB(), same = 0;
  for (let i = 0; last !== null && same < 3 && i < 40; i += 1) { await wait(100); const now = cardMiB(); same = now === last ? same + 1 : 0; last = now; }
  return last;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const { chromium } = await import('playwright');
  const args = process.argv.slice(2), value = name => { const i = args.indexOf('--' + name); return i < 0 ? undefined : args[i + 1]; };
  const rows = [];
  for (const want of [0, 256, 512]) {
    const idle = await settledCardMiB();
    const browser = await chromium.launch({ headless: !args.includes('--headed'), ...(value('channel') ? { channel: value('channel') } : {}), ...(value('chromium') ? { executablePath: value('chromium') } : {}), args: args.filter(a => a.startsWith('--arg=')).map(a => a.slice(6)) });
    const page = await browser.newPage();
    // Textures of 32 MiB that were cleared, so that the driver has to have them.
    await page.evaluate(want => {
      const gl = window.gl = document.createElement('canvas').getContext('webgl2');
      gl.getExtension('EXT_color_buffer_float');
      window.textures = Array.from({ length: want / 32 }, () => {
        const texture = gl.createTexture(), target = gl.createFramebuffer();
        gl.bindTexture(gl.TEXTURE_2D, texture);
        gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA16F, 2048, 2048);
        gl.bindFramebuffer(gl.FRAMEBUFFER, target);
        gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, texture, 0);
        gl.clearBufferfv(gl.COLOR, 0, [1, 0.5, 0.25, 1]);
        return texture;
      });
      gl.finish();
    }, want);
    const loaded = await settledCardMiB();
    await page.evaluate(() => { for (const t of textures) gl.deleteTexture(t); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.finish(); });
    await wait(500);
    const freed = await settledCardMiB();
    await browser.close();
    rows.push({ askedMiB: want, idle, loaded, freed, closed: await settledCardMiB() });
    console.log(JSON.stringify(rows.at(-1)));
  }
  if (rows[0].idle === null) { console.log('NOT RUN: no nvidia-smi on this machine'); process.exit(2); }
  const seen = i => rows[i].loaded - rows[i].idle - (rows[0].loaded - rows[0].idle), given = i => rows[i].loaded - rows[i].freed;
  console.log(JSON.stringify({ seenFor256: seen(1), seenFor512: seen(2), givenBack256: given(1), givenBack512: given(2) }));
  if (Math.abs(seen(1) - 256) > 48 || Math.abs(seen(2) - 512) > 64) { console.log('NOT RUN: the browser does not keep its textures on this card'); process.exit(2); }
}
