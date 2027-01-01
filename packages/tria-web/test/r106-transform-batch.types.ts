import type {TriaEngine as Base,NodeId,NodeTransformBatch,Scene} from "../src/index.ts";
import type {TriaEngine as Asset,NodeTransformBatch as GpuBatch} from "../src/gpu.ts";
declare const base:Base,asset:Asset,ids:readonly NodeId[],packed:Uint32Array,bytes:number;
const legacy:ReturnType<Scene["getTransform"]>=base.scene.getTransform(0);
const updated:number=asset.scene.updateTransformsBatch(packed,new Float32Array(10));
const a:NodeTransformBatch=base.scene.readTransformsBatch(ids,bytes);
const b:GpuBatch=asset.scene.readTransformsBatch(packed,bytes);
const returnedIds:Uint32Array=a.ids;
const returnedTrs:Float32Array=b.transforms;
asset.scene.updateTransformsBatch(a.ids,a.transforms);
type Sig=(ids:Uint32Array|readonly NodeId[],maxBytes:number)=>NodeTransformBatch;
type Get<T>=T extends Record<"readTransformsBatch",infer F extends (...args:never[])=>unknown>?F:Sig;
type Exact<X,Y>=(<T>()=>T extends X?1:2) extends (<T>()=>T extends Y?1:2)?true:false;
type Assert<T extends true>=T;
type S=Assert<Exact<Get<Scene>,Sig>>;
type A=Assert<Exact<Get<Base["scene"]>,Sig>>;
type B=Assert<Exact<Get<Asset["scene"]>,Sig>>;
void [legacy,updated,returnedIds,returnedTrs];
// @ts-expect-error IDs are not a float stream.
base.scene.readTransformsBatch(new Float32Array([1]),44);
// @ts-expect-error Budget is explicit and required.
asset.scene.readTransformsBatch(packed);
// @ts-expect-error IDs cannot be string arrays.
asset.scene.readTransformsBatch(["1"],44);
// @ts-expect-error A byte budget cannot be a string.
base.scene.readTransformsBatch(ids,"44");
type Shape={readonly ids:Uint32Array;readonly transforms:Float32Array};
type ResultShape<T>=T extends Record<"readTransformsBatch",(...args:never[])=>infer R>?R:Shape;
type R=Assert<Exact<ResultShape<Scene>,Shape>>;
export type Checks=[S,A,B,R];
