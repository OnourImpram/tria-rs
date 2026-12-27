import type { TriaEngine as CPU, Vec3Tuple } from "@tria-rs/web";
import type { TriaEngine as Asset } from "@tria-rs/web/gpu";
declare const cpu: CPU, asset: Asset;
const o={eye:[0,0,8],target:[0,0,0],up:[0,1,0],left:-1,right:3,bottom:-.5,top:2.5,near:.5,far:16.5} as const;
type Snapshot=Readonly<{eye:Vec3Tuple,target:Vec3Tuple,up:Vec3Tuple,left:number,right:number,bottom:number,top:number,near:number,far:number}>;
const a:typeof cpu.camera=cpu.camera.setOrthographicBounds(o);
const b:Snapshot|null=cpu.camera.getOrthographicBounds();
const c:typeof asset.camera=asset.camera.setOrthographicBounds(o);
const d:Snapshot|null=asset.camera.getOrthographicBounds();
a.setOrthographic({eye:o.eye,target:o.target,up:o.up,xMag:2,yMag:1.5,near:o.near,far:o.far});
c.ray(0,0);if(b)console.log(b.left);if(d)console.log(d.top);
// @ts-expect-error missing explicit bounds
cpu.camera.setOrthographicBounds({eye:o.eye,target:o.target,up:o.up,near:o.near,far:o.far});
// @ts-expect-error invalid plane scalar
asset.camera.setOrthographicBounds({...o,left:"-1"});
// @ts-expect-error magnitude is not an asymmetric bounds field
cpu.camera.setOrthographicBounds({...o,xMag:2});
// @ts-expect-error getter takes no argument
asset.camera.getOrthographicBounds("symmetric");
// @ts-expect-error nullable projection must be checked
const bad:Snapshot=cpu.camera.getOrthographicBounds();
