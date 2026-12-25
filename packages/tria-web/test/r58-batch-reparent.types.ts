// Public installed declaration contract in both package entry points.
import type { TriaEngine as Cpu, NodeId } from "@tria-rs/web";
import type { TriaEngine as Asset } from "@tria-rs/web/gpu";
declare const cpu: Cpu, asset: Asset, a: NodeId, b: NodeId, parent: NodeId;
const roots: readonly NodeId[] = [a, b];
const packed = new Uint32Array([a, b]);
const aScene: typeof cpu.scene = cpu.scene.reparentManyPreservingWorld(roots, parent);
const bScene: typeof asset.scene = asset.scene.reparentManyPreservingWorld(packed, null);
void aScene; void bScene;
cpu.scene.reparentManyPreservingWorld(packed, parent);
asset.scene.reparentManyPreservingWorld(roots, null);
cpu.scene.setParent(a, parent, true);
asset.scene.updateTransformsBatch(packed, new Float32Array(20));
// @ts-expect-error wrong typed representation for numeric IDs.
cpu.scene.reparentManyPreservingWorld(new Float32Array([a]), parent);
// @ts-expect-error strings are not NodeId values.
asset.scene.reparentManyPreservingWorld(["not-an-id"], null);
// @ts-expect-error destination must be explicit (null to promote).
cpu.scene.reparentManyPreservingWorld(roots);
// @ts-expect-error structural ArrayLike is not a supported ID array.
asset.scene.reparentManyPreservingWorld({0:a,length:1}, parent);
// @ts-expect-error string destinations are not NodeId values.
asset.scene.reparentManyPreservingWorld(roots, "parent");
