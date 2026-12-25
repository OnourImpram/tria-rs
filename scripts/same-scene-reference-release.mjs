/** Exact local official release input. Never downloads or installs Three.js. */
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
const ENTRY='three.webgpu.js';
const ROUTE=/^\/reference-release\/([A-Za-z0-9][A-Za-z0-9_.-]*\.js)$/;
const sha256=bytes=>createHash('sha256').update(bytes).digest('hex');

export function loadOfficialRelease(root,archive){
  // Reuse the bounded, independently pinned R31 parser. It opens and verifies
  // one immutable tar snapshot before reading regular, flat built modules.
  // Return that same verified snapshot to the loopback server, never extract
  // arbitrary tar paths, reopen the supplied archive or install a dependency.
  const packet=JSON.parse(execFileSync('python3',['-B','-c',String.raw`
import base64,json,sys
sys.path.insert(0,sys.argv[1])
from three_release_renderer_input import OFFICIAL, load_verified_build
snapshot=load_verified_build(sys.argv[2])
print(json.dumps({'pin':dict(OFFICIAL),'catalog':snapshot.inventory(),'modules':{name:base64.b64encode(body).decode('ascii') for name,body in snapshot.modules.items()}},separators=(',',':')))
`,join(root,'scripts'),archive],{encoding:'utf8',maxBuffer:192*1024*1024,stdio:['ignore','pipe','pipe']}));
  const modules=new Map();
  for(const [name,encoded] of Object.entries(packet.modules)){
    const body=Buffer.from(encoded,'base64'),row=packet.catalog[name];
    if(!ROUTE.test('/reference-release/'+name)||body.toString('base64')!==encoded||!row||row.bytes!==body.length||row.sha256!==sha256(body))
      throw Error('Official snapshot transfer digest mismatch');
    modules.set(name,body);
  }
  if(Object.keys(packet.catalog).length!==modules.size||!modules.has(ENTRY))throw Error('Official snapshot module inventory mismatch');
  return {modules,served:[],catalog:packet.catalog,report:{status:'verified-input',lane:'official-release-r188',archive:packet.pin,
    sha256:packet.pin.sha256,sourceRevision:packet.pin.revision,packageVersion:packet.pin.version,buildModules:packet.catalog}};
}

export function identifyOfficialBody(reference,path){
  const match=ROUTE.exec(path),body=match&&reference.modules.get(match[1]),row=match&&reference.catalog[match[1]];
  if(!body||!row)throw Error('Unverified official renderer route');
  const actual={path,status:200,bytes:body.length,sha256:sha256(body)};
  if(actual.bytes!==row.bytes||actual.sha256!==row.sha256)throw Error('Official served module byte digest mismatch');
  return {body,actual};
}

// Both the actual HTTP response bytes handed to the socket and the browser's
// completed response bodies must match the immutable verified snapshot. This
// is separate from the GPU/visual pre- and postflight policy.
export function verifyOfficialImport(catalog,server,browser,revision){
  if(revision!=='188')throw Error('Unexpected official runtime revision');
  function check(rows,side){
    const names={},canonical=[];
    for(const row of rows){
      const match=typeof row?.path==='string'&&ROUTE.exec(row.path),name=match&&match[1],pin=name&&catalog[name];
      if(!pin||row.status!==200||row.bytes!==pin.bytes||row.sha256!==pin.sha256)
        throw Error('Official '+side+' module digest/route/status mismatch');
      names[name]={bytes:row.bytes,sha256:row.sha256};canonical.push(JSON.stringify([row.path,row.status,row.bytes,row.sha256]));
    }
    return {names,canonical:canonical.sort()};
  }
  const sent=check(server,'served'),received=check(browser,'browser response');
  if(!Object.hasOwn(sent.names,ENTRY))throw Error('Official renderer entrypoint was not served');
  if(JSON.stringify(sent.canonical)!==JSON.stringify(received.canonical))throw Error('Official browser response inventory does not match actual served modules');
  return Object.fromEntries(Object.entries(sent.names).sort(([a],[b])=>a.localeCompare(b)));
}
