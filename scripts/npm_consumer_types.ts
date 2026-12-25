// Compile this in an empty consumer containing ONLY the packed Web SDK.
// No source aliases, module stubs, skipLibCheck or runtime execution.
// Reuse the exact R43 compile-only fixture copied beside this file.
import type {} from "./r43-primitive-placement.types.js";
import type {} from "./r44-light-inspection.types.js";
import type {} from "./r45-node-inspection.types.js";
import type {} from "./r46-texture-sampling.types.js";
import type {} from "./r47-material-attachment.types.js";
import type {} from "./r49-structural-material-options.types.js";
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

// R37 compile-only canvas admission and structural rejection controls.
const html = document.createElement("canvas");
const offscreen = new OffscreenCanvas(32, 32);
engine.renderToCanvas(html);
gpu.renderToCanvas(html);
engine.renderToCanvas(offscreen);
gpu.renderToCanvas(offscreen);
// @ts-expect-error The CPU entry rejects objects without a real canvas context.
engine.renderToCanvas({ width: 32, height: 32 });
// @ts-expect-error The asset-enabled entry rejects the same non-canvas objects.
gpu.renderToCanvas({ width: 32, height: 32 });
