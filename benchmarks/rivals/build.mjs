// Bundles every engine with its adapter for the scenes, and writes down the sizes.
import { build } from 'esbuild';
import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { brotliCompressSync, gzipSync, constants } from 'node:zlib';
import { fileURLToPath } from 'node:url';

const here = new URL('./', import.meta.url), out = new URL('./dist/', here);
mkdirSync(out, { recursive: true });
const wasm = new URL('../../packages/tria-web/wasm/tria_wasm_gpu_bg.wasm', here);
const entries = { tria: 'tria', 'three-webgl': 'three-webgl', 'three-webgpu': 'three-webgpu', babylon: 'babylon', playcanvas: 'playcanvas', 'three-splats': 'three-splats', 'babylon-splats': 'babylon-splats', 'playcanvas-splats': 'playcanvas-splats' };
const sizes = {};
for (const [name, source] of Object.entries(entries)) {
  // Each alone, one file: what a page with only this engine has to load.
  await build({ entryPoints: [fileURLToPath(new URL(`./src/${source}.mjs`, here))], outfile: fileURLToPath(new URL(`./dist/${name}.js`, here)), bundle: true, format: 'esm', minify: !process.env.PLAIN, target: 'es2022', platform: 'browser', logLevel: 'error', legalComments: 'none', external: ['*.wasm'] });
  const files = [readFileSync(new URL(`./${name}.js`, out)), ...(name === 'tria' ? [readFileSync(wasm)] : [])];
  const sum = f => files.reduce((n, file) => n + f(file).length, 0);
  sizes[name] = { raw: sum(x => x), gzip: sum(x => gzipSync(x, { level: 9 })), brotli: sum(x => brotliCompressSync(x, { params: { [constants.BROTLI_PARAM_QUALITY]: 11 } })) };
}
await build({ entryPoints: [fileURLToPath(new URL('./src/page.mjs', here))], outfile: fileURLToPath(new URL('./dist/page.js', here)), bundle: true, format: 'esm', external: ['./*.js'], logLevel: 'error' });
copyFileSync(new URL('./index.html', here), new URL('./index.html', out));
copyFileSync(wasm, new URL('./tria_wasm_gpu_bg.wasm', out));
writeFileSync(new URL('./sizes.json', out), JSON.stringify(sizes, null, 2) + '\n');
console.table(sizes);
