import type {TriaEngine as CPU,NodeId,NodeTransform} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
type Row=Readonly<{id:NodeId,parent:NodeId|null,children:readonly NodeId[],name:string,transform:Readonly<NodeTransform>,worldMatrix:Float32Array,visible:boolean,visibleInHierarchy:boolean}>;
type Rows=readonly Row[];
declare const cpu:CPU,asset:Asset,n:NodeId;
const a:Rows=cpu.scene.hierarchySnapshot(6,1024);
const b:Rows=asset.scene.hierarchySnapshot(4,1024,n);
void [a,b];
// Old only the two real positive method sites diagnose absence; current
// validate both signatures without importing a not-yet-present row type.
type Signature=(maxVisited:number,maxBytes:number,under?:NodeId)=>Rows;
type Actual<S>=S extends {hierarchySnapshot:infer F extends (...args:never[])=>unknown}?F:Signature;
type Exact<A,B>=A extends B?B extends A?true:false:false;
type Assert<T extends true>=T;
type C=Assert<Exact<Parameters<Actual<CPU["scene"]>>,Parameters<Signature>>>;
type D=Assert<Exact<Parameters<Actual<Asset["scene"]>>,Parameters<Signature>>>;
type E=Assert<Exact<ReturnType<Actual<CPU["scene"]>>,Rows>>;
type F=Assert<Exact<ReturnType<Actual<Asset["scene"]>>,Rows>>;
type G=Assert<Exact<ReturnType<Actual<CPU["scene"]>>[number]["children"],readonly NodeId[]>>;
type H=Assert<Exact<ReturnType<Actual<Asset["scene"]>>[number]["worldMatrix"],Float32Array>>;
export type Checks=[C,D,E,F,G,H];
