// Explicit ordinary owned XYZ/XYZRGB import, not a URL or automatic format route.
import type {TriaEngine as Base,GeometryId,FileData} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const base:Base,asset:Asset,bytes:FileData;
const a:GeometryId=base.geometries.fromXyz(bytes);
const b:GeometryId=asset.geometries.fromXyz(bytes);
void[a,b];
// @ts-expect-error input is caller-owned bytes, not a URL or text
base.geometries.fromXyz("sample.xyz");
// @ts-expect-error wrong typed array element representation
asset.geometries.fromXyz(new Uint16Array(4));
// @ts-expect-error missing source bytes
base.geometries.fromXyz();
// @ts-expect-error no additional formats or import options
asset.geometries.fromXyz(bytes,{world:true});
