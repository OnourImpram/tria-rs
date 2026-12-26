// Actual pinned r188 ordinary PLY loader on independently authored valid wire only.
// No edge/alpha/invalid input or cross-renderer equivalence claims.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {pathToFileURL} from 'node:url';
const [ref,oraclePath,nativePath,out] = process.argv.slice(2);
function need(ok,why){if(!ok)throw Error(why);}
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
const read=p=>fs.readFileSync(p);
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const oracleRaw=read(oraclePath),nativeRaw=read(nativePath);
const o=JSON.parse(oracleRaw), n=JSON.parse(nativeRaw);
need(o.classification==='pure_original_r73_ply_alias_wire_analytic_oracle','exact original fixture');
need(n.classification==='guarded_actual_r73_ply_vertex_aliases_old'||n.classification==='guarded_actual_r73_ply_vertex_aliases_corrected','actual native classified receipt');
need(n.oracleSha256===hash(oracleRaw),'same independent oracle bytes');
const pins={
  'examples/jsm/loaders/PLYLoader.js':'f6890c15fd623e7aa5130ddff91694771600499225a87f3c45541be6744fcf9f',
  'build/three.module.js':'39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d',
  'build/three.core.js':'d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7',
  'package.json':'6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196',
  'LICENSE':'8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc',
};
for(const [p,s] of Object.entries(pins))need(hash(read(path.join(ref,p)))===s,'official member pin '+p);
const {PLYLoader}=await import(pathToFileURL(path.resolve(ref,'examples/jsm/loaders/PLYLoader.js')).href);
const loader=new PLYLoader();
const {REVISION}=await import(pathToFileURL(path.resolve(ref,'build/three.module.js')).href);
need(REVISION==='188','exact module revision');
const rows=[];
for(const x of o.rows.filter(r=>r.reference)){
  const wire=Buffer.from(x.wire,'hex');
  need(wire.length===x.bytes && hash(wire)===x.sha256 && wire.toString('hex')===x.wire,'exact independent wire');
  for(const p of ['debug','release']){
    const a=n.profiles['geometry-'+p].rows[x.test].filter(r=>r.startsWith('R73_PLY_ROW case='+x.case+' '));
    need(a.length===1 && a[0].endsWith(' wire='+x.wire),'same actual native fixture wire');
  }
  const b=Uint8Array.from(wire); // independent exact view, not a prefix/suffix backing buffer
  const g=loader.parse(b.buffer);
  const attribute=(key,size)=>{
    const a=g.getAttribute(key);need(a&&a.count===3&&a.itemSize===size,'exact attribute '+key);
    return Array.from({length:3},(_,i)=>Array.from({length:size},(_,j)=>a.getComponent(i,j)));
  };
  const p=attribute('position',3),norm=attribute('normal',3),uv=attribute('uv',2),rgb=attribute('color',3);
  need(same(p,o.position),'ordered PLY position');
  need(same(norm,o.normal),'ordered explicit normal, not generated');
  need(same(uv,o.rawUv),'authored raw bottom-up UV');
  need(same(rgb,o.rgba.map(c=>c.slice(0,3).map(v=>v/255))),'ordered RGB endpoints only');
  const triangle=x.corrected.top==='triangle';
  const indices=g.index===null?null:Array.from(g.index.array);
  need(triangle?same(indices,[0,1,2]):x.corrected.top==='point'&&indices===null,'exact supported source topology');
  rows.push({case:x.case,wireSha256:x.sha256,position:p,normal:norm,rawUv:uv,
    topLeftUv:uv.map(([u,v])=>[u,1-v]),rgb,indices});
  g.dispose();
}
need(rows.length===24 && new Set(rows.map(r=>r.case)).size===24,'all valid ordinary reference scope');
fs.writeFileSync(out,JSON.stringify({classification:'actual_official_r188_ply_alias_reference',revision:REVISION,
  oracleSha256:hash(oracleRaw),nativeReceiptSha256:hash(nativeRaw),
  scope:'ordered positions, authored normals, raw UV and RGB endpoints on valid triangle/point fixtures; no alpha, edge, invalid input or renderer parity',rows},null,2)+'\n');
