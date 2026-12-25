// Actual installed public TypeScript declarations, both entry points.
import type { TriaEngine as Base, NodeId as BaseId, SubtreeCopy as BaseCopy } from "@tria-rs/web";
import type { TriaEngine as Asset, NodeId as AssetId, SubtreeCopy as AssetCopy } from "@tria-rs/web/gpu";
declare const base:Base, asset:Asset, original:BaseId, destination:AssetId;
const one:BaseCopy=base.scene.duplicateSubtree(original);
const two:AssetCopy=asset.scene.duplicateSubtree(original,destination);
const root:BaseId=one.root;
const mapped:AssetId|undefined=two.mapping.get(original);
void root;void mapped;
for(const engine of [base,asset]){
  const copy=engine.scene.duplicateSubtree(original,null);
  const result:ReadonlyMap<BaseId,BaseId>=copy.mapping;
  void result;
  // @ts-expect-error caller sees a readonly mapping.
  copy.mapping.set(original,destination);
  // @ts-expect-error parent is a node number or null.
  engine.scene.duplicateSubtree(original,"parent");
  // @ts-expect-error source is required.
  engine.scene.duplicateSubtree();
}
