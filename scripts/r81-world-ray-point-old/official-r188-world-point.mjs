/* Original analytic axis-aligned fixture, genuine pinned Three.js r188 Raycaster. */
import fs from 'node:fs';
import { pathToFileURL } from 'node:url';
const [modulePath, oraclePath, outPath] = process.argv.slice(2);
const THREE = await import(pathToFileURL(modulePath));
if (THREE.REVISION !== '188') throw Error('wrong official revision');
const { official } = JSON.parse(fs.readFileSync(oraclePath, 'utf8'));
const frac = ([n,d]) => n/d;
const words = (values) => values.map(v => {
  const buf = new ArrayBuffer(4), dv = new DataView(buf);
  dv.setFloat32(0,v===0?0:v,false);
  return dv.getUint32(0,false).toString(16).padStart(8,'0');
}).join(',');
const nearDepth=1+1/65536;
const samples=[];
for (const e of official) {
  const [sx,sy,sz]=e.scale.map(frac),[tx,ty,tz]=e.translation.map(frac);
  const z=e.localSign,depth=frac(e.localDepth),positions=[],uv=[],normals=[],indices=[];
  function tri(plane,x,near,reverse) {
    const p=[[x-1,-1,plane],[x+1,-1,plane],[x,1,plane]];
    const u=near?[[.5,.25],[.75,.25],[.5,.75]]:[[0,0],[.25,0],[0,.25]];
    const order=reverse?[1,0,2]:[0,1,2];
    for(const i of order){positions.push(...p[i]);uv.push(...u[i]);normals.push(...(near?[1,0,0]:[0,0,1]));indices.push(indices.length);}
  }
  tri(z,0,false,z<0);tri(z*depth,0,true,z<0);
  for(const v of [-64,-48,-32,-16,16,32,48,64])tri(v,4,false,false);
  const geometry=new THREE.BufferGeometry();
  geometry.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));
  geometry.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));
  geometry.setAttribute('normal',new THREE.Float32BufferAttribute(normals,3));
  geometry.setIndex(indices);
  const material=new THREE.MeshBasicMaterial({side:THREE.DoubleSide});
  const mesh=new THREE.Mesh(geometry,material);
  mesh.position.set(tx,ty,tz);mesh.scale.set(sx,sy,sz);mesh.updateMatrixWorld(true);
  const ray=new THREE.Raycaster(new THREE.Vector3(...e.origin.map(frac)),new THREE.Vector3(0,0,e.direction));
  const all=ray.intersectObject(mesh,false);
  if(all.length!==2)throw Error('wrong complete intersected layer roster '+e.name+' '+e.variant);
  const nearest=all[0];
  if(nearest.faceIndex!==e.triangle||words([nearest.distance])!==e.distance||words(nearest.point.toArray())!==e.point||words(nearest.uv.toArray())!==e.uv)
    throw Error('independent authored world hit mismatch '+e.name+' '+e.variant+' '+JSON.stringify({face:nearest.faceIndex,dist:nearest.distance,point:nearest.point.toArray()}));
  const nearestDistance=frac(e.worldParameter);
  if(Math.abs(nearest.distance-nearestDistance)>1e-9)throw Error('unexpected official Number distance');
  const rows=all.map(h=>({triangle:h.faceIndex,distance:h.distance,point:h.point.toArray(),uv:h.uv.toArray(),distanceF32:words([h.distance]),pointF32:words(h.point.toArray()),uvF32:words(h.uv.toArray())}));
  samples.push({case:e.name,variant:e.variant,hits:rows,nearestMatchesIndependent:true});
  geometry.dispose();material.dispose();
}
if(samples.length!==20)throw Error('wrong official roster');
fs.writeFileSync(outPath,JSON.stringify({classification:'actual_official_r188_world_ray_hits',revision:THREE.REVISION,scope:'static authored axis ray; official Number distance, compared to Tria rounded f32 separately',samples},null,2)+'\n');
console.log('PASS genuine official r188 world-ray references',samples.length, 'complete two-hit payloads each');
