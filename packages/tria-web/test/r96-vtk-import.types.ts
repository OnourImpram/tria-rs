// Explicit ordinary owned VTK POLYDATA surface import, not URL/automatic route.
import type {TriaEngine as Base,GeometryId,FileData} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const base:Base,asset:Asset,bytes:FileData;
const a:GeometryId=base.geometries.fromVtk(bytes);
const b:GeometryId=asset.geometries.fromVtk(bytes);
void[a,b];
// @ts-expect-error input is caller-owned bytes, not a URL or text
base.geometries.fromVtk("sample.vtk");
// @ts-expect-error wrong typed array element representation
asset.geometries.fromVtk(new Uint16Array(4));
// @ts-expect-error missing source bytes
base.geometries.fromVtk();
// @ts-expect-error no unscoped format or import options
asset.geometries.fromVtk(bytes,{world:true});
