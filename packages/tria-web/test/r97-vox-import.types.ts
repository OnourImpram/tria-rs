// Explicit ordinary owned single-model VOX surface import, not URL/automatic route.
import type {TriaEngine as Base,GeometryId,FileData} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const base:Base,asset:Asset,bytes:FileData;
const a:GeometryId=base.geometries.fromVox(bytes);
const b:GeometryId=asset.geometries.fromVox(bytes);
void[a,b];
// @ts-expect-error input is caller-owned bytes, not a URL or text
base.geometries.fromVox("sample.vox");
// @ts-expect-error wrong typed array element representation
asset.geometries.fromVox(new Uint16Array(4));
// @ts-expect-error missing source bytes
base.geometries.fromVox();
// @ts-expect-error no unscoped format or import options
asset.geometries.fromVox(bytes,{world:true});
