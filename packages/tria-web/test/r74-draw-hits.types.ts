import {TriaEngine as Base, type WorldRay} from "@tria-rs/web";
import {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const cpu: Base, gpu: Asset;
type Hit = {nodeId:number;draw:number;distance:number;position:readonly [number,number,number];uv:readonly [number,number];triangle:number};
const ray:WorldRay = {origin:[0,0,8],direction:[0,0,-2]};
const a:Hit[] = cpu.pickDrawHits(ray,7);
const b:Hit[] = gpu.pickDrawHits(gpu.camera.ray(0,0),7);
const ordinal:number = a[0].draw, triangle:number = b[0].triangle;
void [ordinal,triangle];
// @ts-expect-error explicit retained-draw budget required
cpu.pickDrawHits(ray);
// @ts-expect-error invalid direction tuple
gpu.pickDrawHits({origin:[0,0,8],direction:[0,-2]},7);
// @ts-expect-error budget must be a number
cpu.pickDrawHits(ray,"7");
// @ts-expect-error no raw-point primitive in this triangle-only query
const c:{primitive:{kind:"point"}}[] = gpu.pickDrawHits(ray,7);
void c;
