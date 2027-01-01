import type {Scene as BaseScene, NodeId} from "../src/index.ts";
import type {Scene as AssetScene} from "../src/gpu.ts";
declare const base: BaseScene;
declare const asset: AssetScene;
declare const ids: Uint32Array;
declare const values: Float32Array;
declare const plainIds: readonly NodeId[];
declare const plainValues: readonly number[];
const a:number=base.updateTransformsBatch(ids,values);
const b:number=base.updateInstancesBatch(plainIds,plainValues);
const c:number=asset.updateTransformsBatch(plainIds,values);
const d:number=asset.updateInstancesBatch(ids,plainValues);
// @ts-expect-error wrong typed ID stream
base.updateTransformsBatch(new Float32Array(),values);
// @ts-expect-error wrong typed value stream
asset.updateInstancesBatch(ids,new Float64Array());
// @ts-expect-error primitive strings are never IDs
asset.updateTransformsBatch(["0"],values);
// @ts-expect-error primitive strings are never packed values
base.updateInstancesBatch(ids,["1"]);
void [a,b,c,d];
