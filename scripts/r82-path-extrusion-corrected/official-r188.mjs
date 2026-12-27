// Actual official Three.js r188 ExtrudeGeometry position reference.
// Same authored samples and exact starting section phase. No topology/UV/normal parity.
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import assert from 'node:assert/strict';
const [packageDir, oraclePath, output] = process.argv.slice(2);
assert(packageDir && oraclePath && output && !fs.existsSync(output));
const THREE = await import(pathToFileURL(path.resolve(packageDir, 'build/three.module.js')));
assert.equal(THREE.REVISION, '188');
const oracle = JSON.parse(fs.readFileSync(oraclePath, 'utf8'));
class Samples extends THREE.Curve {
  constructor(rows) { super(); this.rows=rows; this.pointCalls=[]; this.tangentCalls=[]; }
  index(t) { const i=t*2; assert(Number.isInteger(i) && i>=0 && i<3); return i; }
  getPointAt(t,target=new THREE.Vector3()) { this.pointCalls.push(t); return target.fromArray(this.rows[this.index(t)].point); }
  getTangentAt(t,target=new THREE.Vector3()) { this.tangentCalls.push(t); return target.fromArray(this.rows[this.index(t)].tangent).normalize(); }
}
const word=x=>{const b=Buffer.alloc(4);b.writeFloatBE(x);return b.toString('hex');};
const same=(a,b)=>a.every((x,i)=>Math.abs(x-b[i])<=oracle.tolerance);
const cases={};
for (const name of oracle.official_cases) {
  const test=oracle.cases[name];const curve=new Samples(test.samples);const section=new THREE.Shape();
  // r188 +Z seed gives N=-Y and B=+X. Map Tria (u,v) to (-v,u).
  for (let i=0;i<oracle.section.length;i++) { const [u,v]=oracle.section[i]; if (i===0) section.moveTo(-v,u); else section.lineTo(-v,u); }
  section.closePath();
  const mesh=new THREE.ExtrudeGeometry(section,{steps:2,bevelEnabled:false,extrudePath:curve});
  assert.equal(mesh.index,null);const pos=mesh.getAttribute('position');assert.equal(pos.itemSize,3);assert.equal(pos.count,60);
  assert.deepEqual(curve.pointCalls,[0,.5,1]);assert.deepEqual(curve.tangentCalls,[0,.5,1]);
  const expected=test.rings.flatMap((ring,level)=>ring.map((point,corner)=>({level,corner,point})));
  const occurrences=Array(12).fill(0);const words=[];
  for(let i=0;i<pos.count;i++) {
    const p=[pos.getX(i),pos.getY(i),pos.getZ(i)];assert(p.every(Number.isFinite));
    const matches=expected.map((r,j)=>same(p,r.point)?j:-1).filter(j=>j>=0);
    assert.equal(matches.length,1,name+' vertex '+i+': '+p);occurrences[matches[0]]++;
    words.push(p.map(word).join(','));
  }
  assert(occurrences.every(x=>x>0));
  cases[name]={positionCount:pos.count,positionWords:words,levelCornerOccurrences:occurrences,pointCalls:curve.pointCalls,tangentCalls:curve.tangentCalls,allExpectedRings:true};mesh.dispose();
}
assert.equal(Object.keys(cases).length,6);
fs.writeFileSync(output,JSON.stringify({classification:'actual_official_three_r188_extrude_geometry_position_reference_only',revision:THREE.REVISION,phaseAlignment:'(-v,u), starting tangent +Z',cases},null,2)+'\n');
console.log('R82 official r188 actual: 6 cases, 360 represented positions, 72 level/corner sets, all matched. No topology/normal/UV or GPU parity claim.');
