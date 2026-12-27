// Independent official r188 public buffer-geometry attribute reference.
// Its live attribute objects are intentionally not an owned-snapshot parity claim.
import assert from "node:assert/strict";
import {pathToFileURL} from "node:url";
const root=process.argv[2];assert.ok(root);
const {REVISION,BufferGeometry,Float32BufferAttribute}=await import(pathToFileURL(root+"/build/three.module.js"));
assert.equal(REVISION,"188");
const streams={
 position:[3,[-0,0,0,1,0,0,0,1,0]],normal:[3,[0,0,1,0,0,1,0,0,1]],
 uv:[2,[.125,.875,.5,.875,.125,.25]],uv1:[2,[.25,.75,.75,.75,.25,.25]],
 color:[4,[1,0,0,1,0,.5,0,.5,0,0,1,.25]],tangent:[4,[1,0,0,1,1,0,0,1,1,0,0,-1]]
};
const g=new BufferGeometry();g.setIndex([0,1,2]);
for(const [n,[size,values]] of Object.entries(streams))g.setAttribute(n,new Float32BufferAttribute(values,size));
for(const [n,[size,values]] of Object.entries(streams)){
 const a=g.getAttribute(n);assert.equal(a.itemSize,size);assert.deepEqual([...a.array],values);assert.equal(a,g.getAttribute(n));
}
assert.deepEqual([...g.getIndex().array],[0,1,2]);assert.equal(g.getAttribute("missing"),undefined);
console.log("R79_R188_GEOMETRY_ATTRIBUTES "+JSON.stringify({revision:REVISION,attributes:Object.keys(streams).sort(),itemSizes:Object.fromEntries(Object.entries(streams).map(([k,v])=>[k,v[0]])),indexCount:g.getIndex().count,allStoredValuesExact:true,liveAttributeIdentity:true,ownedSnapshotParityClaim:false}));
g.dispose();
