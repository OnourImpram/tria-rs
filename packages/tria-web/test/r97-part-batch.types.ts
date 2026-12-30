import type {TriaEngine as CPU,NodeId,GeometryId,MaterialId} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const cpu:CPU,asset:Asset,n:NodeId,g:GeometryId,m:MaterialId,words:readonly number[];
const a:typeof cpu.scene=cpu.scene.replaceParts(n,Uint32Array.of(0,g,m,0),1);
const b:typeof asset.scene=asset.scene.replaceParts(n,words,4096);
void [a,b];
// @ts-expect-error explicit complete-node cap required
cpu.scene.replaceParts(n,words);
// @ts-expect-error typed array must be Uint32Array, not Float32Array
asset.scene.replaceParts(n,new Float32Array(4),1);
// @ts-expect-error number array cannot contain strings
cpu.scene.replaceParts(n,[0,g,m,"0"],1);
// @ts-expect-error node ID is not coercible
asset.scene.replaceParts("0",words,1);
// @ts-expect-error cap must be numeric
cpu.scene.replaceParts(n,words,"1");
