import type {TriaEngine as CPU, GeometryId, MaterialId} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const cpu: CPU, asset: Asset, geometry: GeometryId, material: MaterialId;
const g:readonly {readonly nodeId:number;readonly partIndex:number;readonly layerMask:number}[]=cpu.scene.resourceUses("geometry",geometry,8,32);
const m:readonly {readonly nodeId:number;readonly partIndex:number;readonly layerMask:number}[]=asset.scene.resourceUses("material",material,8,32);
const mask:number=g[0].layerMask|m[0].layerMask;void mask;
// @ts-expect-error only explicit registered geometry or material selectors
cpu.scene.resourceUses("texture",geometry,8,32);
// @ts-expect-error whole authored part cap is mandatory
asset.scene.resourceUses("material",material,8);
