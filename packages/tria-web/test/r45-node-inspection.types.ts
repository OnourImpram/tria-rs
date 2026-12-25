// Compile-only consumer of the installed public type, not runtime code.
import type { TriaEngine as BaseEngine, NodeValues as BaseNode } from "@tria-rs/web";
import type { TriaEngine as AssetEngine, NodeValues as AssetNode } from "@tria-rs/web/gpu";
declare const base: BaseEngine;
declare const assets: AssetEngine;
const a: BaseNode = base.scene.get(3);
const b: AssetNode = assets.scene.get(3);
for (const node of [a,b]) {
  const id: number = node.id;
  const parent: number | null = node.parent;
  const name: string = node.name;
  const local: readonly [number,number,number] = node.transform.position;
  const orientation: readonly [number,number,number,number] = node.transform.rotation;
  const matrix: Float32Array = node.worldMatrix;
  const children: readonly number[] = node.children;
  const geometries: readonly number[] = node.geometries;
  const materials: readonly number[] = node.materials;
  const visible: boolean = node.visible;
  const hierarchy: boolean = node.visibleInHierarchy;
  const cast: boolean = node.shadows.cast;
  const receive: boolean = node.shadows.receive;
  // Mat4 is an independently owned typed array; its elements remain mutable.
  matrix[12] = 5;
  void id; void parent; void name; void local; void orientation;
  void children; void geometries; void materials; void visible; void hierarchy; void cast; void receive;
}
// R45_NEGATIVE_TYPES
for (const engine of [base,assets]) {
  const node = engine.scene.get(3);
  // @ts-expect-error Node ID is numeric.
  engine.scene.get("3");
  // @ts-expect-error A readonly snapshot, not a setter.
  node.visible = false;
  // @ts-expect-error Child IDs are a readonly list.
  node.children.push(2);
  // @ts-expect-error Local position is a readonly tuple.
  node.transform.position[0] = 2;
  // @ts-expect-error Snapshot transform properties are readonly.
  node.transform.scale = [1,1,1];
  // @ts-expect-error Material IDs are readonly.
  node.materials[0] = 2;
  // @ts-expect-error Shadow settings are readonly.
  node.shadows.cast = true;
  // @ts-expect-error Does not claim camera/frustum visibility.
  node.inFrustum;
}
