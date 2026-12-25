// Strict compile-only consumer of the installed package, tested separately
// under Bundler and NodeNext. Never execute the declared engine values.
import type { NodeId, NodeOptions, TriaEngine as BaseEngine } from "@tria-rs/web";
import type { TriaEngine as AssetEngine } from "@tria-rs/web/gpu";

declare const base: BaseEngine;
declare const asset: AssetEngine;
for (const engine of [base, asset]) {
  const material = engine.materials.create({ unlit: true });
  const parent = engine.scene.addGroup("Assembly");
  const options: NodeOptions = { parent, position: [1, 0, 0], euler: [0, .5, 0], scale: [1, 2, 1], visible: false };
  const node: NodeId = engine.scene.addPrimitive("Panel", "box", material, options);
  engine.scene.addPrimitive("Default", "box", material);
  engine.scene.addPrimitive("Legacy", "box", material, [0, 0, 0], 2);
  engine.scene.addPrimitive("Scale only", "box", material, undefined, [1, 2, 1]);
  engine.scene.addPrimitive("Default options", "box", material, {});
  engine.scene.setVisible(node, true);
  // @ts-expect-error unknown node option
  engine.scene.addPrimitive("Invalid", "box", material, { scael: 2 });
  // @ts-expect-error do not mix NodeOptions with legacy fifth scale argument
  engine.scene.addPrimitive("Ambiguous", "box", material, { parent }, 2);
  // @ts-expect-error malformed positional tuple
  engine.scene.addPrimitive("Invalid position", "box", material, [1, 2]);
}
