import type {TriaEngine as CPU,NodeId,GeometryId,MaterialId} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const cpu:CPU,asset:Asset,n:NodeId,g:GeometryId,m:MaterialId;
const a:typeof cpu.scene=cpu.scene.replacePart(n,0,g,m,0,1);
const b:typeof asset.scene=asset.scene.replacePart(n,1,g,m,0xffffffff,2);
void [a,b];
// @ts-expect-error explicit maxParts required
cpu.scene.replacePart(n,0,g,m,0);
// @ts-expect-error geometry ID cannot be a coercible string
asset.scene.replacePart(n,0,"0",m,0,1);
// @ts-expect-error layer mask is numeric, not boolean
cpu.scene.replacePart(n,0,g,m,true,1);
// @ts-expect-error cap must be numeric
asset.scene.replacePart(n,0,g,m,0,"1");
