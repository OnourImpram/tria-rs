import type {TriaEngine as CPU,NodeId} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const cpu:CPU,asset:Asset,id:NodeId;
type Row=Readonly<{partIndex:number;geometryId:number;materialId:number;layerMask:number}>;
const a:ReadonlyArray<Row>=cpu.scene.partBindings(id,2,4);
const b:ReadonlyArray<Row>=asset.scene.partBindings(id,2,4);
const mask:number=a[0].layerMask;
const geometry:number=b[0].geometryId;
void [mask,geometry];
// @ts-expect-error both explicit budgets required
cpu.scene.partBindings(id,2);
// @ts-expect-error node ID cannot be a coercible string
asset.scene.partBindings("0",2,4);
// @ts-expect-error cap must be numeric
cpu.scene.partBindings(id,2,"4");
// @ts-expect-error layerMask is numeric, not boolean
const wrong:ReadonlyArray<{layerMask:boolean}>=asset.scene.partBindings(id,2,4);
void wrong;
