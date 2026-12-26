// Desired explicit geometry-only PLY API in both modules.
import type {TriaEngine as Base,GeometryId,FileData} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const base:Base,asset:Asset,bytes:FileData;
const a:GeometryId=base.geometries.fromPly(bytes);
const b:GeometryId=asset.geometries.fromPly(new Uint8Array(0));
base.geometries.readMesh(a);asset.geometries.remove(b);
// @ts-expect-error caller-owned bytes only, no text/URL
base.geometries.fromPly("mesh.ply");
// @ts-expect-error wrong typed array
asset.geometries.fromPly(new Uint16Array(0));
// @ts-expect-error no model/material options
base.geometries.fromPly(bytes,{material:0});
// @ts-expect-error no implicit URL resolution
asset.geometries.fromPly(bytes,()=>null);
