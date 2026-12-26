// Installed public type contract, no new options or returned resource.
import type { TriaEngine as Cpu, GeometryId } from "@tria-rs/web";
import type { TriaEngine as Asset } from "@tria-rs/web/gpu";
declare const cpu: Cpu, asset: Asset, geometry: GeometryId;
const a: Cpu["geometries"] = cpu.geometries.recomputeSmoothNormals(geometry);
const b: Asset["geometries"] = asset.geometries.recomputeSmoothNormals(geometry);
a.update(geometry, { positions: new Float32Array(15) });
b.readMesh(geometry);
// @ts-expect-error string IDs are invalid.
cpu.geometries.recomputeSmoothNormals("geometry");
// @ts-expect-error an ID is required.
asset.geometries.recomputeSmoothNormals();
// @ts-expect-error no options object.
cpu.geometries.recomputeSmoothNormals({ id: geometry });
// @ts-expect-error no additional arguments or posed-mode switch.
asset.geometries.recomputeSmoothNormals(geometry, { posed: true });
