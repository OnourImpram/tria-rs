import type {TriaEngine as Base,GeometryId,Geometries} from "../src/index.ts";
import type {TriaEngine as Asset} from "../src/gpu.ts";
declare const base:Base,asset:Asset,id:GeometryId;
const legacy:Geometries=base.geometries.update(id,{indices:[3,0,2,0,2,3,3,0,2]});
const selected:Uint32Array=asset.geometries.readIndexRange(id,2,2,8).indices;
const a:Geometries=base.geometries.updateIndexRange(id,2,new Uint16Array([2,0]),164);
const b:Geometries=asset.geometries.updateIndexRange(id,2,[2,0] as const,164);
type Sig=(id:GeometryId,firstIndex:number,indices:Uint32Array|Uint16Array|readonly number[],maxBytes:number)=>Geometries;
type Actual<T>=T extends {updateIndexRange:infer F extends (...args:never[])=>unknown}?F:Sig;
type Exact<A,B>=(<T>()=>T extends A?1:2) extends (<T>()=>T extends B?1:2)?true:false;
type Assert<T extends true>=T;
type A=Assert<Exact<Parameters<Actual<Base["geometries"]>>,Parameters<Sig>>>;
type B=Assert<Exact<Parameters<Actual<Asset["geometries"]>>,Parameters<Sig>>>;
type C=Assert<Exact<ReturnType<Actual<Base["geometries"]>>,Geometries>>;
type D=Assert<Exact<ReturnType<Actual<Asset["geometries"]>>,Geometries>>;
const wide:Parameters<Actual<Base["geometries"]>>[2]=new Uint32Array([65536]);
void [legacy,selected,a,b,wide];
// @ts-expect-error Requires explicit complete stored payload cap.
base.geometries.updateIndexRange(id,2,[2,0]);
// @ts-expect-error Index transport is not floating point.
asset.geometries.updateIndexRange(id,2,new Float32Array([2,0]),164);
// @ts-expect-error The offset is numeric, not a string.
base.geometries.updateIndexRange(id,"2",[2,0],164);
// @ts-expect-error The patch is an index array, not an options object.
asset.geometries.updateIndexRange(id,2,{indices:[2,0]},164);
// @ts-expect-error Index values are numeric.
asset.geometries.updateIndexRange(id,2,["2","0"],164);
export type Checks=[A,B,C,D];
