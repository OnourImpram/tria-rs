import type {TriaEngine as CPU, GeometryId, Vec3Tuple} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const cpu:CPU, asset:Asset, id:GeometryId;
type Hit={triangle:number;distance:number;position:readonly [number,number,number];vertices:readonly [number,number,number];barycentric:readonly [number,number,number]};
const point:Vec3Tuple=[0,0,0], matrix:Float32Array=new Float32Array(16);
const a:Hit|null=cpu.geometries.closestSurfacePoint(id,point,1,2);
const b:Hit|null=asset.geometries.closestSurfacePoint(id,point,2,2,matrix);
console.log(a?.vertices,b?.barycentric);
// @ts-expect-error explicit retained triangle-occurrence cap
cpu.geometries.closestSurfacePoint(id,point,1);
// @ts-expect-error cap is primitive number
asset.geometries.closestSurfacePoint(id,point,1,"2");
// @ts-expect-error point is a three-number tuple
cpu.geometries.closestSurfacePoint(id,[0,0],1,2);
// @ts-expect-error returned owned barycentrics are not an intrinsic typed array
const bad:{barycentric:Float64Array}|null=asset.geometries.closestSurfacePoint(id,point,1,2);
