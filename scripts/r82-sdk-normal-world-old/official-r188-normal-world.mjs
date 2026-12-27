// Single caller-owned official r188 archive. No renderer or network.
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const p=process.argv[2];assert.ok(p);const h=b=>createHash('sha256').update(b).digest('hex');
assert.equal(h(readFileSync(p)),'6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9');
const core=execFileSync('tar',['-xOzf',p,'package/build/three.core.js'],{maxBuffer:8*1024*1024});
assert.equal(core.length,1500994);const coreSha256=h(core);assert.equal(coreSha256,'d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7');
const T=await import('data:text/javascript;base64,'+core.toString('base64'));assert.equal(T.REVISION,'188');
const norm=a=>{const length=Math.hypot(...a);return a.map(v=>v/length);};
function near(a,b){assert.equal(a.length,b.length);for(let i=0;i<a.length;i++)assert.ok(Number.isFinite(a[i])&&Math.abs(a[i]-b[i])<=1e-12);}
const rows=[];
function query(name,o,n,w){const world=new T.Vector3(...n).applyNormalMatrix(new T.Matrix3().getNormalMatrix(o.matrixWorld));near(world.toArray(),w);
  const roundTrip=world.clone().applyNormalMatrix(new T.Matrix3().getNormalMatrix(o.matrixWorld.clone().invert())).toArray();near(roundTrip,norm(n));rows.push({case:name,local:n,world:world.toArray(),roundTrip});return world;}
const root=new T.Object3D();root.position.set(5,-2,9);root.scale.set(2,3,-4);const c=new T.Object3D();c.position.set(-1,2,3);c.quaternion.set(.5,.5,.5,.5);c.scale.set(1,2,.5);root.add(c);root.updateMatrixWorld(true);
near(c.matrixWorld.elements,[0,3,0,0,0,0,-8,0,1,0,0,0,3,4,-3,1]);const w=query('reflected',c,[9,-48,2],[2/7,3/7,6/7]);
const tangentDots=[[16,3,0],[2,0,-9]].map(n=>w.dot(new T.Vector3(...n).applyMatrix3(new T.Matrix3().setFromMatrix4(c.matrixWorld))));assert.deepEqual(tangentDots,[0,0]);
const d=new T.Object3D();d.position.set(3,-2,1);d.scale.set(2,4,8);const e=new T.Object3D();e.position.set(1,2,3);e.quaternion.set(0,0,.6,.8);e.scale.set(1,2,.5);d.add(e);d.updateMatrixWorld(true);
near(e.matrixWorld.elements,[.56,3.84,0,0,-3.84,2.24,0,0,0,0,4,0,5,6,25,1]);const sh=norm([-34,31,75]);query('shear',e,[1,2,3],sh);d.position.set(-10,5,7);d.updateMatrixWorld(true);query('shear-translated',e,[1,2,3],sh);
const MAX=3.4028234663852886e38,MIN=2**-149,g=new T.Object3D();g.position.set(MAX,0,0);g.scale.set(.5,2,4);g.updateMatrixWorld(true);query('large-translation',g,[1,1,1],norm([8,2,1]));
const i=new T.Object3D();i.updateMatrixWorld(true);query('identity-max',i,[MAX,MAX,0],norm([1,1,0]));query('identity-min',i,[MIN,MIN,0],norm([1,1,0]));
console.log(JSON.stringify({scope:'Official r188 Vector3.applyNormalMatrix/Matrix3.getNormalMatrix mathematical reference only, no renderer',revision:T.REVISION,coreSha256,rows,tangentDots}));
