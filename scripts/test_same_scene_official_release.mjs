import {test} from 'node:test';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {mkdtempSync,writeFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
const runner=fileURLToPath(new URL('./benchmark-render-paths.mjs',import.meta.url));
const cli=(...args)=>spawnSync(process.execPath,[runner,...args],{encoding:'utf8'});
const digest=body=>createHash('sha256').update(body).digest('hex');

test('explicit official release and historical archive cannot be selected together',()=>{
  const r=cli('--three-release-archive','official.tgz','--three-archive','historical.zip');
  assert.equal(r.status,1);assert.match(r.stderr,/mutually exclusive/);
});
test('official release archive is validated before renderer setup',()=>{
  const d=mkdtempSync(join(tmpdir(),'tria-r188-reject-'));
  try{const p=join(d,'bad.tgz');writeFileSync(p,'not an archive');
    const r=cli('--three-release-archive',p,'--cpu-only','--out',join(d,'out'));
    assert.equal(r.status,1);assert.match(r.stderr,/official archive byte count/i);
  }finally{rmSync(d,{recursive:true,force:true});}
});
test('official import needs actual matching entrypoint and browser response bytes, not just the catalog',async()=>{
  const {verifyOfficialImport}=await import('./same-scene-reference-release.mjs');
  const entry=Buffer.from('synthetic entry'),core=Buffer.from('synthetic core');
  const catalog={'three.webgpu.js':{bytes:entry.length,sha256:digest(entry)},'three.core.js':{bytes:core.length,sha256:digest(core)}};
  const server=Object.entries(catalog).map(([name,stat])=>({path:'/reference-release/'+name,status:200,...stat}));
  const browser=server.map(row=>({...row}));
  assert.deepEqual(verifyOfficialImport(catalog,server,browser,'188'),catalog);
  assert.throws(()=>verifyOfficialImport(catalog,server,browser,'188dev'),/revision/);
  assert.throws(()=>verifyOfficialImport(catalog,server.slice(1),browser.slice(1),'188'),/entrypoint/);
  assert.throws(()=>verifyOfficialImport(catalog,server,browser.slice(1),'188'),/response/);
  assert.throws(()=>verifyOfficialImport(catalog,server,[{...browser[0],sha256:'0'.repeat(64)},browser[1]],'188'),/response/);
  assert.throws(()=>verifyOfficialImport(catalog,[...server,{path:'/reference-release/unknown.js',status:404}],browser,'188'),/served/);
  assert.throws(()=>verifyOfficialImport(catalog,[{...server[0],path:'/reference/three.webgpu.js'},server[1]],browser,'188'),/served/);
});
