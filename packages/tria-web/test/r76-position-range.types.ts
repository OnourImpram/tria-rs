import {TriaEngine as Base, type GeometryId, type Geometries} from "@tria-rs/web";
import {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const base: Base, asset: Asset, id: GeometryId;
const a: Geometries = base.geometries.updatePositionsRange(id, 1, new Float32Array([0, 1, 2]), 1024);
const b: Geometries = asset.geometries.updatePositionsRange(id, 0, [1, 2, 3] as const);
void [a,b];
// @ts-expect-error first vertex offset must be numeric
base.geometries.updatePositionsRange(id, "1", [0, 1, 2]);
// @ts-expect-error requires ordinary number array or genuine Float32Array
asset.geometries.updatePositionsRange(id, 0, new Float64Array([1, 2, 3]));
// @ts-expect-error positions are required
base.geometries.updatePositionsRange(id, 1);
