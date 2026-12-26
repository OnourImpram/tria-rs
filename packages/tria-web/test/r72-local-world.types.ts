import {TriaEngine as Base, type Vec3Tuple} from "@tria-rs/web";
import {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const cpu: Base, gpu: Asset;
const a:[number,number,number] = cpu.scene.localToWorld(1,[1,2,3] as const);
const p:Vec3Tuple = [4,5,6] as const;
const b:[number,number,number] = gpu.scene.worldToLocal(1,p);
a[0]=0;b[1]=1;
void [a,b];
// @ts-expect-error point is an exact three-number tuple
cpu.scene.localToWorld(1,[1,2]);
// @ts-expect-error node IDs remain numeric
gpu.scene.worldToLocal("node",[1,2,3]);
// @ts-expect-error scalar is a number, not a string
gpu.scene.worldToLocal(1,[1,"2",3]);
