// Compile-only installed consumers, both public entries.
import type { TriaEngine as BaseEngine, NodeId, MaterialId } from "@tria-rs/web";
import type { TriaEngine as AssetEngine } from "@tria-rs/web/gpu";
declare const base: BaseEngine, assets: AssetEngine;
declare const node: NodeId, material: MaterialId;
const baseScene: BaseEngine["scene"] = base.scene.setMaterialAt(node,0,material).setMaterial(node,material);
const assetScene: AssetEngine["scene"] = assets.scene.setMaterialAt(node,1,material).setMaterial(node,material);
void baseScene;void assetScene;
for(const engine of [base,assets]) {
  // @ts-expect-error Runtime validates integer part index; string not accepted.
  engine.scene.setMaterialAt(node,"0",material);
  // @ts-expect-error Numeric material handle required.
  engine.scene.setMaterialAt(node,0,"0");
  // @ts-expect-error Numeric node handle required.
  engine.scene.setMaterialAt("node",0,material);
  // @ts-expect-error A part and material are both required.
  engine.scene.setMaterialAt(node,0);
  // @ts-expect-error No additional options or material-array overload.
  engine.scene.setMaterialAt(node,0,material,{});
}
