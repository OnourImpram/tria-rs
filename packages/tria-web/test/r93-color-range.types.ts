import {TriaEngine as Base, type GeometryId, type Geometries} from "@tria-rs/web";
import {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const base: Base, asset: Asset, id: GeometryId;
const a: Geometries = base.geometries.updateColorsRange(id, 1, new Float32Array([0, 1, 0, 1]), 1024);
const b: Geometries = asset.geometries.updateColorsRange(id, 0, [1, 2, 3, 1] as const, 1024);
void [a,b];
// @ts-expect-error first vertex offset must be numeric
base.geometries.updateColorsRange(id, "1", [0, 1, 0, 1], 1024);
// @ts-expect-error requires ordinary array or genuine Float32Array
asset.geometries.updateColorsRange(id, 0, new Float64Array([1, 2, 3, 1]), 1024);
// @ts-expect-error explicit whole payload cap required
base.geometries.updateColorsRange(id, 0, [0, 1, 0, 1]);
