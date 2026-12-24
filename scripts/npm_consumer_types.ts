// Compile this in an empty consumer containing ONLY the packed Web SDK.
// No source aliases, module stubs, skipLibCheck or runtime execution.
import { TriaEngine, initTriaSync, type MaterialOptions } from "@tria-rs/web";
import {
  GpuRenderer, TriaEngine as GpuEngine, type ModelOptions, type PixelPickResult,
} from "@tria-rs/web/gpu";
import { tria_wasm_version } from "@tria-rs/web/wasm";

const engine = new TriaEngine(32, 32);
const material: MaterialOptions = { baseColor: [1, 0, 0, 1] };
engine.scene.addPrimitive("a", "sphere", engine.materials.create(material));
// @ts-expect-error The CPU-only entry point has no model loader.
engine.models;
const gpu = new GpuEngine(32, 32);
const options: ModelOptions = { name: "fixture" };
const model = gpu.models.loadGlb(new Uint8Array(), options);
const hit: PixelPickResult | null = gpu.pickPixel(0, 0);
// @ts-expect-error A consumer must spell the PBR option `metallic`.
gpu.materials.create({ metalness: 1 });
const version: string = tria_wasm_version();
void hit; void model; void version; void initTriaSync; void GpuRenderer;
