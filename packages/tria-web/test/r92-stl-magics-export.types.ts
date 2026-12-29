// Explicit bounded Magics-style STL output, separate from the existing colorless API.
import type {TriaEngine as Base, GeometryId} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const base: Base, asset: Asset, id: GeometryId;
const a: Uint8Array = base.geometries.exportStlMagics(id, 1024);
const b: Uint8Array = asset.geometries.exportStlMagics(id, 1024);
void [a,b];
// @ts-expect-error geometry identifier is numeric
base.geometries.exportStlMagics("mesh", 1024);
// @ts-expect-error explicit bounded cap
asset.geometries.exportStlMagics(id);
// @ts-expect-error cap is a numeric primitive, not a scene export options object
base.geometries.exportStlMagics(id, {world:true});
