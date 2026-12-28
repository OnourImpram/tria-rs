import {TriaEngine as Base, type GeometryId} from "@tria-rs/web";
import {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const base: Base, asset: Asset, id: GeometryId;
const a: Uint8Array = base.geometries.exportObj(id, 1024);
const b: Uint8Array = asset.geometries.exportObj(id);
void [a,b];
// @ts-expect-error local geometry ID must be numeric
base.geometries.exportObj("1");
// @ts-expect-error maxBytes is numeric
asset.geometries.exportObj(id, "1024");
// @ts-expect-error no world/material/download options
base.geometries.exportObj(id, {world: true});
