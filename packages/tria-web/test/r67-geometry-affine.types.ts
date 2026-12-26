// Public package contract, no projected declarations in actual old baseline.
import type { TriaEngine as Cpu, GeometryId, Mat4 } from "@tria-rs/web";
import type { TriaEngine as Asset } from "@tria-rs/web/gpu";
declare const cpu: Cpu, asset: Asset, id: GeometryId, matrix: Mat4, literal: readonly number[];
const a: GeometryId = cpu.geometries.transformed(id, matrix);
const b: GeometryId = asset.geometries.transformed(id, literal, 4096);
cpu.geometries.readMesh(a);
asset.geometries.remove(b);
// @ts-expect-error matrix is not a scalar
cpu.geometries.transformed(id, 1);
// @ts-expect-error typed matrix must be Float32Array, not Int32Array
asset.geometries.transformed(id, new Int32Array(16));
// @ts-expect-error string resource ID
cpu.geometries.transformed("0", literal);
// @ts-expect-error budget must be numeric bytes
asset.geometries.transformed(id, matrix, "4096");
// @ts-expect-error no extra automatic rebind/material options
cpu.geometries.transformed(id, matrix, 4096, { material: 0 });
