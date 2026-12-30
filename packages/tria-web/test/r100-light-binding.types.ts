// Compile without evaluating either declared engine.
import type {TriaEngine as Base, LightId, NodeId, LightBinding as BaseBinding} from "../src/index.ts";
import type {TriaEngine as Assets, LightBinding as AssetsBinding} from "../src/gpu.ts";
declare const base:Base,assets:Assets,id:LightId;
const a:BaseBinding=base.lights.getBinding(id);
const b:AssetsBinding=assets.lights.getBinding(id);
type Expected=Readonly<{node:NodeId|null,shadow:Readonly<{near:number,bias:number}>|null}>;
type Exact<A,B>=[A] extends [B]?[B] extends [A]?true:false:false;
type Assert<T extends true>=T;
type Sig=(id:LightId)=>Expected;
type Actual<T>=T extends {getBinding:infer F extends (...args:never[])=>unknown}?F:Sig;
type A=Assert<Exact<Parameters<Actual<Base["lights"]>>,Parameters<Sig>>>;
type B=Assert<Exact<Parameters<Actual<Assets["lights"]>>,Parameters<Sig>>>;
type C=Assert<Exact<ReturnType<Actual<Base["lights"]>>,Expected>>;
type D=Assert<Exact<ReturnType<Actual<Assets["lights"]>>,Expected>>;
type E=Assert<Exact<BaseBinding,Expected>>;
type F=Assert<Exact<AssetsBinding,Expected>>;
for(const value of [a,b]){
 const node:NodeId|null=value.node;
 const shadow:Readonly<{near:number,bias:number}>|null=value.shadow;
 if(shadow){const pair:[number,number]=[shadow.near,shadow.bias];void pair;}
 void node;
 // @ts-expect-error The node field is read-only in the public snapshot.
 value.node=0;
 if(shadow){
  // @ts-expect-error The authored near value is read-only in the public snapshot.
  shadow.near=1;
 }
}
// These older controls remain compile-only; ensure legacy LightValues shape stays unchanged.
const old=base.lights.get(id);
// @ts-expect-error LightValues is not an attachment snapshot.
old.node;
// @ts-expect-error LightValues has no shadow snapshot.
old.shadow;
// @ts-expect-error The new getter must accept only numeric light ids.
const bad=base.lights.getBinding("0");
void bad;
export type Checks=[A,B,C,D,E,F];

