import type { Models, ModelOptions } from "../src/gpu.ts";
declare const models: Models;
declare const glb: Uint8Array;
declare const text: string;
models.loadGlb(glb, { sceneOrdinal: 0, lights: false });
const selected: ModelOptions = { sceneOrdinal: 1, lights: false };
void models.loadGltf(text, undefined, selected);
void models.load("https://example.invalid/model.gltf", selected);
// @ts-expect-error Ordinal must be numeric.
models.loadGlb(glb, { sceneOrdinal: "0" });
// @ts-expect-error Ordinal is never a scene name.
models.loadGltf(text, undefined, { sceneOrdinal: { name: "repeat" } });
// @ts-expect-error Null is not omitted.
void models.load("https://example.invalid/model.gltf", { sceneOrdinal: null });
