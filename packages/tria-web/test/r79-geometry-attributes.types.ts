import type { TriaEngine as CPU, GeometryId, Topology } from "@tria-rs/web";
import type { TriaEngine as Asset } from "@tria-rs/web/gpu";
declare const cpu: CPU, asset: Asset, id: GeometryId;
type Snapshot=Readonly<{positions:Float32Array;indices:Uint32Array;normals:Float32Array;uvs:Float32Array;uvs1:Float32Array|null;sourceUv0:Float32Array|null;colors:Float32Array|null;tangents:Float32Array|null;topology:Topology}>;
const a:Snapshot=cpu.geometries.readAttributes(id);
const b:Snapshot=asset.geometries.readAttributes(id,228);
a.positions[0]=1;b.indices[0]=2;
if(a.uvs1&&b.sourceUv0)console.log(a.uvs1[0],b.sourceUv0[0]);
if(a.colors&&b.tangents) console.log(a.colors[3],b.tangents[3],a.normals[1],b.uvs[0],a.topology);
// @ts-expect-error optional result is nullable
const bad:Float32Array=a.colors;
// @ts-expect-error geometry ID is numeric
cpu.geometries.readAttributes("0");
// @ts-expect-error byte cap is numeric
asset.geometries.readAttributes(id,"228");
