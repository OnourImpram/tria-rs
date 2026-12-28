import type {TriaEngine as CPU, Geometries, GeometryId} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const cpu:CPU, asset:Asset, id:GeometryId;
const a:Geometries=cpu.geometries.recomputeTangents(id,312);
const b:Geometries=asset.geometries.recomputeTangents(id,312);
console.log(a.readAttributes(id).tangents,b.readAttributes(id).tangents);
// @ts-expect-error explicit whole represented destination payload cap
cpu.geometries.recomputeTangents(id);
// @ts-expect-error primitive numeric cap
asset.geometries.recomputeTangents(id,"312");
