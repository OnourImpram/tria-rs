import {TriaEngine as Base, type GeometryId} from "@tria-rs/web";
import {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const base: Base, asset: Asset, id: GeometryId;
const a: Uint8Array = base.geometries.exportPly(id, 1024);
const b: Uint8Array = asset.geometries.exportPly(id);
void [a,b];
// @ts-expect-error a numeric geometry ID is required
base.geometries.exportPly("1");
// @ts-expect-error maxBytes is numeric
asset.geometries.exportPly(id, "1024");
// @ts-expect-error no scene or transform options
base.geometries.exportPly(id, {world: true});
