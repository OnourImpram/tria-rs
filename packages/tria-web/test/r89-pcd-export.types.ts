// Explicit bounded local binary point-cloud export, both CPU-capable entries.
import type {TriaEngine as Base, GeometryId} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const base: Base, asset: Asset, id: GeometryId;
const a: Uint8Array = base.geometries.exportPcd(id, 1024);
const b: Uint8Array = asset.geometries.exportPcd(id, 1024);
void [a,b];
// @ts-expect-error geometry identifier is numeric
base.geometries.exportPcd("cloud", 1024);
// @ts-expect-error explicit whole file byte cap is required
asset.geometries.exportPcd(id);
// @ts-expect-error cap is numeric, no options or implicit sensor/scene pose
base.geometries.exportPcd(id, {scene:true});
