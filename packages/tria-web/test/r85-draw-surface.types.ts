import type {TriaEngine as CPU, WorldRay} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const cpu:CPU, asset:Asset;
type Hit={nodeId:number;draw:number;distance:number;position:readonly [number,number,number];uv:readonly [number,number];triangle:number;vertices:readonly [number,number,number];barycentric:readonly [number,number,number]};
const ray:WorldRay={origin:[12.5,.25,8],direction:[0,0,-2]};
const a:Hit[]=cpu.pickDrawSurfaceHits(ray,8);
const b:Hit[]=asset.pickDrawSurfaceHits(ray,8);
console.log(a[0].vertices,b[0].barycentric);
// @ts-expect-error explicit retained-draw limit
cpu.pickDrawSurfaceHits(ray);
// @ts-expect-error budget is primitive number
asset.pickDrawSurfaceHits(ray,"8");
// @ts-expect-error exact ray tuple
cpu.pickDrawSurfaceHits({origin:[0,0],direction:[0,0,-2]},8);
// @ts-expect-error barycentric result is not a typed array view
const bad:{barycentric:Float64Array}[]=asset.pickDrawSurfaceHits(ray,8);
