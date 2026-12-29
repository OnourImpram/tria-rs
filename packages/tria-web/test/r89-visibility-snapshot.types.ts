import type {TriaEngine as CPU,NodeId} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const cpu:CPU,asset:Asset,under:NodeId;
type Row={readonly id:NodeId;readonly parent:NodeId|null;readonly visible:boolean;readonly visibleInHierarchy:boolean};
const all:readonly Row[]=cpu.scene.visibilitySnapshot(16);
const subtree:readonly Row[]=asset.scene.visibilitySnapshot(16,under);
const parent:NodeId|null|undefined=subtree[0]?.parent;
const visible:boolean|undefined=all[0]?.visibleInHierarchy;
void [parent,visible];
// @ts-expect-error explicit primitive cap
cpu.scene.visibilitySnapshot();
// @ts-expect-error no string cap
asset.scene.visibilitySnapshot("16",under);
// @ts-expect-error optional under is a node id, not null
cpu.scene.visibilitySnapshot(16,null);
// @ts-expect-error owned record has boolean effective visibility
const invalid:readonly {visibleInHierarchy:number}[]=asset.scene.visibilitySnapshot(16);
void invalid;
