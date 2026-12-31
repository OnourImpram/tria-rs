import type {TriaEngine as Base,GeometryId,Geometries} from "../src/index.ts";
import type {TriaEngine as Asset} from "../src/gpu.ts";
declare const base:Base,asset:Asset,id:GeometryId;
const legacy:Geometries=base.geometries.update(id,{uvs:[.25,.5,.75,.5]});
const selected:Float32Array=asset.geometries.readAttributeRange(id,"uvs",1,1,8);
const a:Geometries=base.geometries.updateUvsRange(id,1,new Float32Array([.25,.5]),456);
const b:Geometries=asset.geometries.updateUvsRange(id,1,[.25,.5] as const,456);
type Sig=(id:GeometryId,firstVertex:number,uvs:Float32Array|readonly number[],maxBytes:number)=>Geometries;
type Actual<T>=T extends {updateUvsRange:infer F extends (...args:never[])=>unknown}?F:Sig;
type Exact<A,B>=(<T>()=>T extends A?1:2) extends (<T>()=>T extends B?1:2)?true:false;
type Assert<T extends true>=T;
type A=Assert<Exact<Parameters<Actual<Base["geometries"]>>,Parameters<Sig>>>;
type B=Assert<Exact<Parameters<Actual<Asset["geometries"]>>,Parameters<Sig>>>;
type C=Assert<Exact<ReturnType<Actual<Base["geometries"]>>,Geometries>>;
type D=Assert<Exact<ReturnType<Actual<Asset["geometries"]>>,Geometries>>;
void [legacy,selected,a,b];
// @ts-expect-error Requires an explicit complete stored payload cap.
base.geometries.updateUvsRange(id,1,[.25,.5]);
// @ts-expect-error UV pairs must be Float32 or numeric arrays.
asset.geometries.updateUvsRange(id,1,new Uint32Array([1,0]),456);
// @ts-expect-error The first vertex is numeric.
base.geometries.updateUvsRange(id,"1",[.25,.5],456);
// @ts-expect-error No options object or secondary selector.
asset.geometries.updateUvsRange(id,1,{uvs1:[.25,.5]},456);
// @ts-expect-error No coercive strings.
asset.geometries.updateUvsRange(id,1,[".25",".5"],456);
export type Checks=[A,B,C,D];
