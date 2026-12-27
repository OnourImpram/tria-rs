// Exact DoubleSide static identity indexed geometry, not scene/deformed/normal parity.
import fs from 'node:fs';
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
const [, , moduleFile, modelFile, out] = process.argv;
assert.ok(moduleFile && modelFile && out);
const THREE = await import(pathToFileURL(moduleFile));
assert.equal(THREE.REVISION,'188');
const model = JSON.parse(fs.readFileSync(modelFile,'utf8'));
let cases = [];
for (const c of model.cases) {
  if (c.topology !== 'triangles') continue;
  const geometry=new THREE.BufferGeometry();
  for (const [key,attribute,size] of [['p','position',3],['n','normal',3],['uv','uv',2]]) {
    geometry.setAttribute(attribute,new THREE.Float32BufferAttribute(c.vertices.flatMap(v=>v[key]),size));
  }
  geometry.setIndex(c.indices);
  const material=new THREE.MeshBasicMaterial({side: THREE.DoubleSide});
  const mesh=new THREE.Mesh(geometry,material);
  mesh.updateMatrixWorld(true);
  const ray=new THREE.Raycaster(new THREE.Vector3(...c.origin),new THREE.Vector3(...c.direction));
  const hits=ray.intersectObject(mesh,false);
  assert.equal(hits.length,c.hits.length,c.name);
  const actual=hits.map(h=>({triangle:h.faceIndex,distance:h.distance,point:h.point.toArray(),bary:h.barycoord.toArray(),uv:h.uv.toArray()}));
  // JS numeric equality treats signed zeros as the same numeric result.
  const eq=(a,b)=>{assert.equal(a.length,b.length);for(let i=0;i<a.length;i++)assert.ok(a[i]===b[i],`${c.name}: ${a[i]} != ${b[i]}`);};
  for(let i=0;i<actual.length;i++) {
    const a=actual[i],e=c.hits[i];
    assert.equal(a.triangle,e.triangle,c.name);
    assert.ok(a.distance===e.distance,c.name);
    eq(a.point,e.position);eq(a.bary,e.bary);eq(a.uv,e.uv);
  }
  cases.push({name:c.name,hits:actual});
  geometry.dispose();material.dispose();
}
assert.equal(cases.length,9);
assert.equal(cases.reduce((n,c)=>n+c.hits.length,0),18);
const receipt={revision:THREE.REVISION,qualification:'Official pinned Three r188 static identity indexed DoubleSide ray: faceIndex, order, distance, point, barycentric and UV exact independent Fraction; normals excluded because Three faces the ray; native line/point topology not compared.',cases};
fs.writeFileSync(out,JSON.stringify(receipt,null,2)+'\n');
console.log('R76_R188_REFERENCE revision=188 cases=9 hits=18 exact=1');
