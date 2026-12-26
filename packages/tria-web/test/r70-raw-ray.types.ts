import {TriaEngine as Base} from "@tria-rs/web";
import {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const cpu: Base, gpu: Asset;
type Vector = [number,number,number];
type Hit = {nodeId:number;draw:number;position:readonly [number,number,number];uv:readonly [number,number];rayDistance:number;separation:number;primitive:{kind:"point";occurrence:number;vertex:number}|{kind:"line";segment:number;vertices:readonly [number,number];fraction:number}};
const ray = {origin:[0,0,0] as Vector,direction:[0,0,2] as Vector};
const settings = {radius:.125,near:0,far:4};
const a:Hit|null = cpu.pickRawRay(ray,settings);
const b:Hit|null = gpu.pickRawRay(gpu.camera.ray(0,0),settings);
if(a?.primitive.kind==="point") {const vertex:number=a.primitive.vertex; void vertex;}
if(b?.primitive.kind==="line") {const fraction:number=b.primitive.fraction; void fraction;}
// @ts-expect-error finite closed bounds must be supplied
cpu.pickRawRay(ray,{radius:0,near:0});
// @ts-expect-error direction is a numeric tuple
gpu.pickRawRay({origin:[0,0,0],direction:[0,0]},settings);
// @ts-expect-error no triangle result in this explicit raw query
const c:{primitive:{kind:"triangle"}} = cpu.pickRawRay(ray,settings);
void c;
