import type {TriaEngine as CPU,NodeId} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const cpu:CPU,asset:Asset,n:NodeId,matrix:readonly number[];
const a:typeof cpu.scene=cpu.scene.setWorldMatrix(n,new Float32Array(16),1);
const b:typeof asset.scene=asset.scene.setWorldMatrix(n,matrix,16384);
void [a,b];
// @ts-expect-error explicitly bounded complete affected hierarchy
cpu.scene.setWorldMatrix(n,matrix);
// @ts-expect-error only Float32Array, not Uint32Array
asset.scene.setWorldMatrix(n,new Uint32Array(16),1);
// @ts-expect-error no string numeric coercion
cpu.scene.setWorldMatrix(n,["0"],1);
// @ts-expect-error nonnumeric node identifier
asset.scene.setWorldMatrix("0",matrix,1);
// @ts-expect-error numeric visit limit
cpu.scene.setWorldMatrix(n,matrix,"1");
