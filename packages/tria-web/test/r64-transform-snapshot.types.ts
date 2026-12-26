// Both public installed entry points: old positional overload remains valid.
import type { TriaEngine as Cpu, NodeId, NodeTransform } from "@tria-rs/web";
import type { TriaEngine as Asset } from "@tria-rs/web/gpu";
declare const cpu: Cpu, asset: Asset, node: NodeId;
const oldCpu = cpu.scene.setTransform(node, [1, 2, 3]);
const oldAsset = asset.scene.setTransform(node, [1, 2, 3], [0, 0, 0, 1], [1, 0, -2]);
const restoreCpu: typeof cpu.scene = cpu.scene.setTransform(node, cpu.scene.get(node).transform);
const restoreAsset: typeof asset.scene = asset.scene.setTransform(node, asset.scene.getTransform(node));
declare const readonlyPose: Readonly<NodeTransform>;
oldCpu.setTransform(node, readonlyPose);
oldAsset.setTransform(node, readonlyPose);
// @ts-expect-error pose must have all three local TRS components.
cpu.scene.setTransform(node, { position: [1, 2, 3], rotation: [0, 0, 0, 1] });
// @ts-expect-error snapshot overload cannot mix a positional quaternion.
asset.scene.setTransform(node, readonlyPose, [0, 0, 0, 1]);
// @ts-expect-error snapshots are local TRS, not node placement options.
cpu.scene.setTransform(node, { ...readonlyPose, parent: null });
// @ts-expect-error bad quaternion shape.
asset.scene.setTransform(node, { ...readonlyPose, rotation: [0, 0, 1] });
// @ts-expect-error unsigned node ID is numeric, never a string.
cpu.scene.setTransform("node", readonlyPose);
