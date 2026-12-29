// Explicit bounded edge-only binary PLY output, separate from existing exportPly.
import type {TriaEngine as Base, GeometryId} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const base: Base, asset: Asset, id: GeometryId;
const a: Uint8Array = base.geometries.exportPlyEdges(id, 1024);
const b: Uint8Array = asset.geometries.exportPlyEdges(id, 1024);
void [a,b];
// @ts-expect-error geometry identifier is numeric
base.geometries.exportPlyEdges("mesh", 1024);
// @ts-expect-error explicit bounded cap
asset.geometries.exportPlyEdges(id);
// @ts-expect-error cap is a numeric primitive, not a scene export options object
base.geometries.exportPlyEdges(id, {world:true});
