// Actual installed Web declaration oracle. Choice uses ordinals, not names.
import type {TriaEngine as Asset,ModelOptions,FileData} from "@tria-rs/web/gpu";
import type {TriaEngine as Base} from "@tria-rs/web";
declare const asset:Asset, base:Base, bytes:FileData, json:string;
const names:readonly string[]=asset.models.inspectMaterialVariants(bytes);
const chosen:ModelOptions={materialVariant:0,lights:false};
const first=asset.models.loadGlb(bytes,chosen);
const second=asset.models.loadGltf(json,()=>null,{materialVariant:1});
const third=asset.models.load("https://example.invalid/model.glb",{materialVariant:2});
void first;void second;void third;void names;
asset.models.loadGlb(bytes);
asset.models.loadGltf(json);
// @ts-expect-error names are not valid ordinals.
asset.models.loadGlb(bytes,{materialVariant:"Blue"});
// @ts-expect-error null is not an ordinal.
asset.models.loadGlb(bytes,{materialVariant:null});
// @ts-expect-error inspector accepts exact source bytes, not a URL.
asset.models.inspectMaterialVariants("https://example.invalid/model.glb");
// @ts-expect-error base entry remains asset-free.
base.models.inspectMaterialVariants(bytes);
// @ts-expect-error readonly metadata result.
names.push("not an ordinal");
