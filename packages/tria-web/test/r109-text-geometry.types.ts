import type { Geometries as BaseGeometries, TextGeometryOptions, GeometryId } from "../src/index.ts";
import type { Geometries as GpuGeometries } from "../src/gpu.ts";
import type { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import type { TriaEngine as GpuRaw } from "../wasm/tria_wasm_gpu.js";
declare const base: BaseGeometries;
declare const gpu: GpuGeometries;
declare const baseRaw: BaseRaw;
declare const gpuRaw: GpuRaw;
declare const font: Uint8Array;
declare const buffer: ArrayBuffer;
const options: TextGeometryOptions={size:1,depth:0,maxBytes:912};
const a: GeometryId=base.fromText(font,"I",options);
const b: GeometryId=gpu.fromText(buffer,"O",{depth:0});
const c:number=baseRaw.create_text_geometry(font,"I",new Float64Array([1,0,0,0]),912);
const d:number=gpuRaw.create_text_geometry(font,"O",new Float64Array([1,0,0,0]),912);
// @ts-expect-error wrong font source
base.fromText(new Float32Array(),"I");
// @ts-expect-error wrong text type
gpu.fromText(font,123);
// @ts-expect-error unsupported curve options
base.fromText(font,"I",{curveSegments:8});
// @ts-expect-error wrong raw numeric transport
gpuRaw.create_text_geometry(font,"I",new Float32Array([1,0,0,0]),912);
void [a,b,c,d];
