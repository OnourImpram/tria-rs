// Independent official r188 indexed point raycast reference, not raster pixel parity.
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";
const root=process.argv[2];assert.ok(root);
const {REVISION,BufferGeometry,Float32BufferAttribute,Points,PointsMaterial,Raycaster,Vector3}=await import(pathToFileURL(root+"/build/three.module.js"));
assert.equal(REVISION,"188");
const o=1/64;
const geometry=new BufferGeometry();
geometry.setAttribute("position",new Float32BufferAttribute([2,0,2,-2,1.5,2,o,-o,2,0,-1.5,2,1,-.5,7.5,-1,-.5,-8.5,1,.5,9],3));
geometry.setIndex([1,2,2,0,3,4,5,6]);
const material=new PointsMaterial();
const points=new Points(geometry,material);points.updateMatrixWorld(true);
const ray=new Raycaster(new Vector3(o,-o,8),new Vector3(0,0,-1),0,20);
ray.params.Points.threshold=.01;
const hits=ray.intersectObject(points,false);assert.equal(hits.length,2);
for(const h of hits){assert.equal(h.index,2);assert.equal(h.distance,6);assert.equal(h.distanceToRay,0);assert.deepEqual(h.point.toArray(),[o,-o,2]);assert.equal(h.object,points);}
console.log("R78_R188_INDEXED_POINT "+JSON.stringify({revision:REVISION,sourceVertexIndices:hits.map(h=>h.index),distances:hits.map(h=>h.distance),worldRayThreshold:.01,originalOccurrenceNotReturned:hits.every(h=>!("occurrence" in h)),notRasterPixelParity:true}));
geometry.dispose();material.dispose();
