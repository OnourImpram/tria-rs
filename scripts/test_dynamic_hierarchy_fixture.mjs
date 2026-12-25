import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {hierarchyWorkload,phaseTransforms,leafWorldMatrix,analyticHierarchy,oracleRgba,inspectHierarchyPicture,hierarchyProbes} from '../packages/tria-web/examples/dynamic-hierarchy.mjs';

const sha=b=>createHash('sha256').update(b).digest('hex');
const independent=JSON.parse(readFileSync(new URL('../docs/evidence/r45-dynamic-hierarchy-plan/analytic-oracle.json',import.meta.url))).rows;
test('authored hierarchy sizes, topology, unique names and packed real parent updates',()=>{
  for(const side of [16,32]){
    const spec=hierarchyWorkload(side),n=side*side,g=n/16;
    assert.equal(spec.groups.length,g);assert.equal(spec.groups.flatMap(p=>p.leaves).length,n);
    assert.equal(spec.geometry.positions.length,8*3);assert.equal(spec.geometry.indices.length,12);assert.equal(spec.submittedTriangles,n*4);
    assert.equal(new Set(spec.groups.flatMap(p=>[p.name,...p.leaves.map(l=>l.name)])).size,n+g);
    assert.ok(spec.groups.every(p=>p.leaves.length===16));
    assert.equal(new Set([0,1,2,3].map(p=>sha(phaseTransforms(spec,p)))).size,4);
    for(let p=0;p<4;p++)assert.equal(phaseTransforms(spec,p).length,g*10);
  }
  assert.throws(()=>hierarchyWorkload(64));assert.throws(()=>phaseTransforms(hierarchyWorkload(16),4));
});
test('independent analytic group rotation moves a real leaf and rotates its local basis',()=>{
  const s=hierarchyWorkload(16),g=s.groups[0],leaf=g.leaves[0],a=leafWorldMatrix(s,g,leaf,0),b=leafWorldMatrix(s,g,leaf,1);
  assert.deepEqual(a.slice(0,4),[leaf.scale,0,0,0]);assert.deepEqual(b.slice(0,4),[0,leaf.scale,0,0]);
  assert.notEqual(a[12],b[12]);assert.notEqual(a[13],b[13]);assert.equal(a[14],0);assert.equal(b[14],0);
  assert.equal(a[15],1);assert.equal(b[15],1);
});
test('all four phase masks are distinct, exact nonoverlapping, and probes identify current orientation',()=>{
  for(const side of [16,32]){
    const spec=hierarchyWorkload(side),hashes=[];
    for(let phase=0;phase<4;phase++){
      const oracle=analyticHierarchy(spec,phase),raw=oracleRgba(oracle),probes=hierarchyProbes(spec,phase,oracle);
      hashes.push(sha(raw));assert.equal(raw.length,800*600*4);
      const control=independent.find(r=>r.side===side&&r.phase===phase);
      assert.equal(sha(raw),control.idealRgbaSha256);
      assert.equal(sha(Uint8Array.from(oracle.classes,c=>c?1:0)),control.idealMaskSha256);
      assert.equal(oracle.foreground,control.foreground);assert.deepEqual(oracle.paletteCounts,control.paletteCounts);
      assert.ok(oracle.foreground>43000&&oracle.foreground<54000);assert.ok(oracle.edgePixels<oracle.foreground*.08);
      assert.ok(oracle.paletteCounts.every(n=>n>oracle.foreground*.2));
      assert.equal(probes.length,12);
      assert.equal(probes.filter(p=>p.kind==='notch').length,4);
      assert.doesNotThrow(()=>inspectHierarchyPicture(spec,phase,raw,oracle));
    }
    assert.equal(new Set(hashes).size,4);
    assert.equal(sha(oracleRgba(analyticHierarchy(spec,0))),hashes[0]);
  }
});
test('strict current-frame oracle rejects stale, blank, wrong interior/notch, alpha, and palette; permits only boundary ambiguity',()=>{
  const spec=hierarchyWorkload(16),a=analyticHierarchy(spec,0),img=oracleRgba(a);
  assert.throws(()=>inspectHierarchyPicture(spec,1,img));
  const blank=Buffer.alloc(img.length);for(let i=3;i<blank.length;i+=4)blank[i]=255;
  assert.throws(()=>inspectHierarchyPicture(spec,0,blank,a));
  for(const probe of hierarchyProbes(spec,0,a)){
    const bad=Uint8Array.from(img),off=4*(probe.y*spec.width+probe.x);
    bad.set(probe.kind==='notch'?[97,173,246,255]:[0,0,0,255],off);
    assert.throws(()=>inspectHierarchyPicture(spec,0,bad,a));
  }
  const alpha=Uint8Array.from(img);alpha[3]=0;assert.throws(()=>inspectHierarchyPicture(spec,0,alpha,a));
  const edge=a.allowed.findIndex(bits=>bits!==0&&(bits&(bits-1))!==0);
  assert.ok(edge>=0);const altered=Uint8Array.from(img),next=a.classes[edge]===0?Math.log2(a.allowed[edge]&~1):0;
  altered.set(next===0?[0,0,0,255]:a.palette[next-1].concat(255),4*edge);
  assert.doesNotThrow(()=>inspectHierarchyPicture(spec,0,altered,a));
  altered.set([255,0,255,255],4*edge);assert.throws(()=>inspectHierarchyPicture(spec,0,altered,a));
});
