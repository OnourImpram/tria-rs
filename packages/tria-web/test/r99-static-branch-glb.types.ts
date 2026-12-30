import type {TriaEngine as CPU,NodeId} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const cpu:CPU,asset:Asset,n:NodeId;
const a:Uint8Array=cpu.exportGlbBranch(n,1);
const b:Uint8Array=asset.exportGlbBranch(n,67108864);
void [a,b];
// @ts-expect-error explicit byte budget
cpu.exportGlbBranch(n);
// @ts-expect-error no string ID coercion
asset.exportGlbBranch("0",1);
// @ts-expect-error numeric byte budget
cpu.exportGlbBranch(n,"1");
// @ts-expect-error no implicit options or boolean input
asset.exportGlbBranch(n,{maxBytes:1});
