import type {TriaEngine as CpuEngine} from "@tria-rs/web";
import type {TriaEngine as AssetEngine} from "@tria-rs/web/gpu";
declare const cpu: CpuEngine, gpu: AssetEngine;
const cpuRows = cpu.textures.materialUses(0, 5);
const gpuRows = gpu.textures.materialUses(0, 5);
type Uses=readonly {readonly materialId:number;readonly slots:readonly ("texture"|"normalTexture"|"metallicRoughnessTexture"|"occlusionTexture"|"emissiveTexture"|"matcapTexture")[]}[];
const a:Uses=cpuRows,b:Uses=gpuRows;
void [a,b];
// @ts-expect-error explicit whole-material scan budget is required.
cpu.textures.materialUses(0);
// @ts-expect-error ID is not a string.
gpu.textures.materialUses("0",5);
