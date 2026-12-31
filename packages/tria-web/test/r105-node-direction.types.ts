import type {TriaEngine as Base,NodeId,Vec3Tuple,Scene} from "../src/index.ts";
import type {TriaEngine as Asset} from "../src/gpu.ts";
declare const base:Base,asset:Asset,id:NodeId,d:Vec3Tuple;
const legacyPoint:[number,number,number]=base.scene.localToWorld(id,d);
const legacyNormal:[number,number,number]=asset.scene.worldNormalToLocal(id,d);
const a:[number,number,number]=base.scene.localDirectionToWorld(id,d);
const b:[number,number,number]=base.scene.worldDirectionToLocal(id,d);
const c:[number,number,number]=asset.scene.localDirectionToWorld(id,d);
const e:[number,number,number]=asset.scene.worldDirectionToLocal(id,d);
type Sig=(nodeId:NodeId,direction:Vec3Tuple)=>[number,number,number];
type A<T,K extends string>=T extends Record<K,infer F extends (...args:never[])=>unknown>?F:Sig;
type Exact<X,Y>=(<T>()=>T extends X?1:2) extends (<T>()=>T extends Y?1:2)?true:false;
type Assert<T extends true>=T;
type L=Assert<Exact<A<Scene,"localDirectionToWorld">,Sig>>;
type W=Assert<Exact<A<Scene,"worldDirectionToLocal">,Sig>>;
type BL=Assert<Exact<A<Base["scene"],"localDirectionToWorld">,Sig>>;
type AW=Assert<Exact<A<Asset["scene"],"worldDirectionToLocal">,Sig>>;
void [legacyPoint,legacyNormal,a,b,c,e];
// @ts-expect-error A real node ID is numeric.
base.scene.localDirectionToWorld("1",d);
// @ts-expect-error A direction is an exact three-number tuple.
asset.scene.worldDirectionToLocal(id,[1,2]);
// @ts-expect-error A direction is not a surface-vector or arbitrary typed-array container.
base.scene.localDirectionToWorld(id,new Float32Array([1,2,3]));
// @ts-expect-error Direction components are not coercive strings.
asset.scene.worldDirectionToLocal(id,["1",2,3]);
export type Checks=[L,W,BL,AW];
