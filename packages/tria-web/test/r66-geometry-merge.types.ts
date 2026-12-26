// Public installed TypeScript contract in both entries; geometry IDs are numeric.
import type { TriaEngine as Cpu, GeometryId } from "@tria-rs/web";
import type { TriaEngine as Asset } from "@tria-rs/web/gpu";
declare const cpu: Cpu, asset: Asset, ids: readonly GeometryId[];
const a: GeometryId = cpu.geometries.mergeCompatible(ids, 10, 12);
const b: GeometryId = asset.geometries.mergeCompatible(new Uint32Array(ids), 10, 12);
cpu.geometries.readMesh(a);
asset.geometries.remove(b);
// @ts-expect-error explicit vertex and index budgets are required.
cpu.geometries.mergeCompatible(ids, 10);
// @ts-expect-error string IDs are not admitted.
asset.geometries.mergeCompatible(["0"], 10, 12);
// @ts-expect-error signed typed view is not a supported ID list.
cpu.geometries.mergeCompatible(new Int32Array([0]), 10, 12);
// @ts-expect-error budget is numeric.
asset.geometries.mergeCompatible(ids, 10, "12");
// @ts-expect-error geometry ID list is required, not one scalar.
cpu.geometries.mergeCompatible(0, 10, 12);
// @ts-expect-error no implicit additional options/material binding.
asset.geometries.mergeCompatible(ids, 10, 12, { material: 0 });
