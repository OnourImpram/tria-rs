// Run in clean installed consumer; does not import/evaluate SDK or WASM.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync,realpathSync} from 'node:fs';
import {dirname,join} from 'node:path';
import {fileURLToPath} from 'node:url';
const root=join(dirname(fileURLToPath(import.meta.url)),'node_modules','@tria-rs','web');
assert.equal(realpathSync(root),root,'Unexpected local package symlink');
const observed={};
for(const [spec,path] of Object.entries({"@tria-rs/web":"dist/index.js","@tria-rs/web/gpu":"dist/gpu.js","@tria-rs/web/wasm/tria_wasm_bg.wasm":"wasm/tria_wasm_bg.wasm","@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm":"wasm/tria_wasm_gpu_bg.wasm"})){
  const url=new URL(import.meta.resolve(spec));
  const expected=join(root,path);
  assert.ok(url.protocol==='file:' && !url.search && !url.hash,'Unexpected module URL');
  assert.equal(fileURLToPath(url),expected,'Unexpected nonlocal module resolution: '+spec);
  assert.equal(realpathSync(expected),expected,'Unexpected module symlink: '+spec);
  observed[spec]={path,sha256:createHash('sha256').update(readFileSync(expected)).digest('hex')};
}
console.log(JSON.stringify(observed,null,2));
