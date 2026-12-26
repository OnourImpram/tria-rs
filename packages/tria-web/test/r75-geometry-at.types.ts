import {TriaEngine as Base, type NodeId, type GeometryId, type Scene} from "@tria-rs/web";
import {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const base: Base, asset: Asset, node: NodeId, geometry: GeometryId;
const a: Scene = base.scene.setGeometryAt(node, 0, geometry);
const b: Scene = asset.scene.setGeometryAt(node, 1, geometry);
void [a,b];
// @ts-expect-error explicit zero-based part index and geometry required
base.scene.setGeometryAt(node, geometry);
// @ts-expect-error part index is numeric
asset.scene.setGeometryAt(node, "1", geometry);
// @ts-expect-error geometry is a numeric ID
base.scene.setGeometryAt(node, 0, "geometry");
