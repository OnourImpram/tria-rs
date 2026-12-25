// Installed declarations and caller-owned typed arrays on both public entries.
import type {TriaEngine as Base,GeometryId,GeometryMeshSnapshot,Topology} from "@tria-rs/web";
import type {TriaEngine as Asset,GeometryMeshSnapshot as AssetSnapshot} from "@tria-rs/web/gpu";
declare const base:Base,asset:Asset,id:GeometryId;
const one:GeometryMeshSnapshot=base.geometries.readMesh(id);
const two:AssetSnapshot=asset.geometries.readMesh(id,48);
for(const mesh of [one,two]){
  const xyz:Float32Array=mesh.positions,indices:Uint32Array=mesh.indices,topology:Topology=mesh.topology;
  xyz[0]=1;indices[0]=0;void topology;
  // @ts-expect-error snapshot fields are readonly, arrays are mutable.
  mesh.positions=new Float32Array(3);
}
for(const engine of [base,asset]){
  // @ts-expect-error geometry id is required.
  engine.geometries.readMesh();
  // @ts-expect-error maxBytes is numeric, not a string.
  engine.geometries.readMesh(id,"48");
  // @ts-expect-error geometry id is numeric.
  engine.geometries.readMesh("geometry");
}
