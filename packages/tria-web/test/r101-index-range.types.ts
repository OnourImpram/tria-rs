import type {TriaEngine as Base, GeometryId, Topology, GeometryIndexRange as BaseRange} from "../src/index.ts";
import type {TriaEngine as Assets, GeometryIndexRange as AssetsRange} from "../src/gpu.ts";
declare const base:Base,assets:Assets,g:GeometryId;
const a:BaseRange=base.geometries.readIndexRange(g,2,3,12);
const b:AssetsRange=assets.geometries.readIndexRange(g,2,3,12);
type Expected=Readonly<{topology:Topology,vertexCount:number,totalIndexCount:number,firstIndex:number,indices:Uint32Array}>;
type Exact<A,B>=(<T>()=>T extends A?1:2) extends (<T>()=>T extends B?1:2)?true:false;
type Assert<T extends true>=T;
type Sig=(id:GeometryId,firstIndex:number,indexCount:number,maxBytes:number)=>Expected;
type Actual<T>=T extends {readIndexRange:infer F extends (...args:never[])=>unknown}?F:Sig;
type Import<T>=0 extends (1&T)?Expected:T;
type A=Assert<Exact<Parameters<Actual<Base["geometries"]>>,Parameters<Sig>>>;
type B=Assert<Exact<Parameters<Actual<Assets["geometries"]>>,Parameters<Sig>>>;
type C=Assert<Exact<ReturnType<Actual<Base["geometries"]>>,Expected>>;
type D=Assert<Exact<ReturnType<Actual<Assets["geometries"]>>,Expected>>;
type E=Assert<Exact<Import<BaseRange>,Expected>>;
type F=Assert<Exact<Import<AssetsRange>,Expected>>;
const controlled:Expected=a;
const controlled2:Expected=b;
for(const value of [controlled,controlled2]){
 const indices:Uint32Array=value.indices;indices[0]=123;
 // @ts-expect-error Metadata and owned-array reference are readonly.
 value.totalIndexCount=0;
 // @ts-expect-error Metadata and owned-array reference are readonly.
 value.firstIndex=0;
 // @ts-expect-error The public snapshot has an owned Uint32Array, not a replacement property.
 value.indices=new Uint32Array();
}
// @ts-expect-error Required explicit cap.
base.geometries.readIndexRange(g,0,1);
// @ts-expect-error Numeric-only argument type.
assets.geometries.readIndexRange(g,"0",1,4);
// @ts-expect-error Keep existing attribute selectors limited to vertex streams.
base.geometries.readAttributeRange(g,"indices",0,1,4);
const old=base.geometries.readMesh(g,84);
const oldIndex:Uint32Array=old.indices;
void oldIndex;
export type Checks=[A,B,C,D,E,F];
