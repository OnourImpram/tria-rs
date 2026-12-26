// Execute only after root admits the exact actual native baseline. Use the
// separately verified official MIT r188 npm package, not a copied loader.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import crypto from 'node:crypto';

const args=process.argv.slice(2);
assert.equal(args.length,4,'usage: node verify-r72-official-r188-tga.mjs REF ORACLE NATIVE_RECEIPT OUT');
const [ref,oraclePath,nativePath,outPath]=args;
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const pins={
  'examples/jsm/loaders/TGALoader.js':'034c95f0a27380ec2ce14aa0a5eb2a937444fd90ccc95f6be58c4cf3c283a2b4',
  'build/three.module.js':'39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d',
  'build/three.core.js':'d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7',
  'package.json':'6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196',
  'LICENSE':'8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc',
};
const files={};
for(const [name,expected] of Object.entries(pins)){
  const b=fs.readFileSync(path.resolve(ref,name));
  assert.equal(sha(b),expected,name);
  files[name]={bytes:b.length,sha256:expected};
}
const pkg=JSON.parse(fs.readFileSync(path.resolve(ref,'package.json'),'utf8'));
assert.equal(pkg.name,'three');assert.equal(pkg.version,'0.188.0');
const {REVISION}=await import(pathToFileURL(path.resolve(ref,'build/three.module.js')).href);
assert.equal(REVISION,'188');
const {TGALoader}=await import(pathToFileURL(path.resolve(ref,'examples/jsm/loaders/TGALoader.js')).href);
const oracleBytes=fs.readFileSync(oraclePath);
const oracle=JSON.parse(oracleBytes);
const nativeBytes=fs.readFileSync(nativePath);
const native=JSON.parse(nativeBytes);
assert.equal(native.oracleSha256,sha(oracleBytes));
assert.equal(native.markers,94);
assert.ok(['guarded_actual_r72_indexed_tga_old','guarded_actual_r72_indexed_tga_corrected'].includes(native.classification));
assert.deepEqual(native.profiles.debug.rows,native.profiles.release.rows);
const nativeRows=Object.values(native.profiles.debug.rows).flat();
const cases=[...oracle.prior.filter(x=>x.threeReference),...oracle.targets];
assert.equal(cases.length,19);
const results=[];
for(const c of cases){
  const marker=nativeRows.filter(x=>(x.startsWith('R72_TGA_PRIOR ')||x.startsWith('R72_TGA_TARGET '))&&x.split(' ').includes('case='+c.case));
  assert.equal(marker.length,1,c.case);
  assert.ok(marker[0].split(' ').includes('wire='+c.wire),c.case+' actual native wire');
  const raw=Buffer.from(c.wire,'hex');assert.equal(raw.length,c.bytes);assert.equal(sha(raw),c.sha256);
  const wire=Uint8Array.from(raw).buffer;
  const image=new TGALoader().parse(wire);
  assert.equal(image.width,4,c.case);assert.equal(image.height,2,c.case);
  assert.equal(image.data.length,32,c.case);assert.equal(Buffer.from(image.data).toString('hex'),c.rgba,c.case);
  assert.equal(image.flipY,true,c.case);assert.equal(image.generateMipmaps,true,c.case);
  // The private reference is the returned top-left RGBA data, NOT later upload.
  results.push({case:c.case,wireBytes:raw.length,wireSha256:sha(raw),rgba:Buffer.from(image.data).toString('hex'),rgbaSha256:sha(image.data),width:image.width,height:image.height,flipY:image.flipY,generateMipmaps:image.generateMipmaps});
}
const report={classification:'actual_official_three_r188_tga_valid_decode_reference',revision:REVISION,packageVersion:pkg.version,files,oracleSha256:sha(oracleBytes),nativeReceiptSha256:sha(nativeBytes),validCases:results.length,selectedIndexedCases:oracle.targets.length,results,scope:'only valid raw returned RGBA8; no malformed Three.js or rendering claim'};
fs.writeFileSync(outPath,JSON.stringify(report,null,2)+'\n');
