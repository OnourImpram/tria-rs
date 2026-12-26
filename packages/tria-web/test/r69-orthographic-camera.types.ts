import type { TriaEngine as CPU, Vec3Tuple } from "@tria-rs/web";
import type { TriaEngine as Asset } from "@tria-rs/web/gpu";
declare const cpu: CPU, asset: Asset;
const opts={eye:[0,0,4],target:[0,0,0],up:[0,1,0],xMag:2,yMag:1.5,near:.5,far:10} as const;
type Snapshot=Readonly<{eye:Vec3Tuple,target:Vec3Tuple,up:Vec3Tuple,xMag:number,yMag:number,near:number,far:number}>;
const a:typeof cpu.camera=cpu.camera.setOrthographic(opts);
const b:Snapshot|null=cpu.camera.getOrthographic();
const c:typeof asset.camera=asset.camera.setOrthographic(opts);
const d:Snapshot|null=asset.camera.getOrthographic();
a.lookAt({eye:[0,0,4],target:[0,0,0],fovY:.9});c.ray(0,0);
if(b)console.log(b.xMag);if(d)console.log(d.up);
// @ts-expect-error missing explicit projection fields
cpu.camera.setOrthographic({eye:opts.eye,target:opts.target,up:opts.up});
// @ts-expect-error invalid scalar type
asset.camera.setOrthographic({...opts,xMag:"2"});
// @ts-expect-error perspective projection is not an orthographic option
cpu.camera.setOrthographic({...opts,fovY:.9});
// @ts-expect-error getter takes no argument
asset.camera.getOrthographic("perspective");
// @ts-expect-error nullable active projection must be checked
const bad:Snapshot=cpu.camera.getOrthographic();
