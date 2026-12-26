// Desired additive public contract in both actual package entries.
import type { TriaEngine as Cpu, GeometryId, FileData } from "@tria-rs/web";
import type { TriaEngine as Asset } from "@tria-rs/web/gpu";
declare const cpu: Cpu, asset: Asset, bytes: FileData;
const a: GeometryId = cpu.geometries.fromStl(bytes);
const b: GeometryId = asset.geometries.fromStl(new Uint8Array(0));
cpu.geometries.readMesh(a);
asset.geometries.remove(b);
// @ts-expect-error text is not file bytes
cpu.geometries.fromStl("solid");
// @ts-expect-error wrong typed array
asset.geometries.fromStl(new Float32Array(1));
// @ts-expect-error the bounded source loader creates only a geometry resource
cpu.geometries.fromStl(bytes, { material: 0 });
// @ts-expect-error no implicit URL resolver or model options
asset.geometries.fromStl(bytes, () => null);
