import type {TriaEngine as CPU,GeometryId} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const cpu: CPU, asset: Asset, id: GeometryId;
const a: Float32Array=cpu.geometries.readAttributeRange(id,"positions",0,1,12);
const b: Float32Array=asset.geometries.readAttributeRange(id,"colors",0,1,16);
a[0]=b[0];
// @ts-expect-error indices are deliberately not a stored vertex attribute selector
cpu.geometries.readAttributeRange(id,"indices",0,1,4);
// @ts-expect-error maximum payload bytes is explicit
asset.geometries.readAttributeRange(id,"uvs",0,1);
