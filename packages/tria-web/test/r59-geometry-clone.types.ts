// Public installed TypeScript contract in both entries; numeric geometry IDs.
import type { TriaEngine as Cpu, GeometryId } from "@tria-rs/web";
import type { TriaEngine as Asset } from "@tria-rs/web/gpu";
declare const cpu: Cpu, asset: Asset, geometry: GeometryId;
const a: GeometryId = cpu.geometries.clone(geometry);
const b: GeometryId = asset.geometries.clone(geometry);
cpu.geometries.update(a, { positions: new Float32Array(12) });
asset.geometries.remove(b);
cpu.geometries.readMesh(geometry);
// @ts-expect-error string is not a geometry ID.
cpu.geometries.clone("geometry");
// @ts-expect-error source ID is required.
asset.geometries.clone();
// @ts-expect-error no clone options object.
cpu.geometries.clone({ id: geometry });
// @ts-expect-error no extra argument or material option.
asset.geometries.clone(geometry, { material: 1 });
