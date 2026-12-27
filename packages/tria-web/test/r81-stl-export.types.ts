import {TriaEngine as Base, type GeometryId} from "@tria-rs/web";
import {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const base: Base, asset: Asset, id: GeometryId;
const a: Uint8Array = base.geometries.exportStl(id, 1024);
const b: Uint8Array = asset.geometries.exportStl(id);
void [a,b];
// @ts-expect-error local geometry ID must be numeric
base.geometries.exportStl("1");
// @ts-expect-error maxBytes is numeric
asset.geometries.exportStl(id, "1024");
// @ts-expect-error STL export has no world or download options
base.geometries.exportStl(id, {world: true});
