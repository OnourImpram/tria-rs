// Explicit ordinary PCD caller-byte geometry adoption, both CPU-capable entries.
import type {TriaEngine as Base,GeometryId,FileData} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const base:Base,asset:Asset,bytes:FileData;
const a:GeometryId=base.geometries.fromPcd(bytes);
const b:GeometryId=asset.geometries.fromPcd(new Uint8Array(0));
base.geometries.readAttributes(a);asset.geometries.remove(b);
// @ts-expect-error caller-owned bytes only, no text or URL
base.geometries.fromPcd("cloud.pcd");
// @ts-expect-error wrong typed array
asset.geometries.fromPcd(new Uint16Array(0));
// @ts-expect-error no material or implicit scene options
base.geometries.fromPcd(bytes,{material:0});
// @ts-expect-error no URL resolution callback
asset.geometries.fromPcd(bytes,()=>null);
