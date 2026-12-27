import type { TriaEngine as CPU, NodeId, Vec3Tuple } from "@tria-rs/web";
import type { TriaEngine as Asset } from "@tria-rs/web/gpu";
declare const cpu: CPU, asset: Asset;
type Hit = Readonly<{nodeId:NodeId,draw:number,occurrence:number,vertex:number,depth:number,position:Vec3Tuple,uv:readonly[number,number]}>;
const a:Hit|null=cpu.pickRawPointPixel(48,36);
const b:Hit|null=asset.pickRawPointPixel(48,36);
if(a)console.log(a.nodeId,a.draw,a.occurrence,a.vertex,a.depth,a.position[0],a.uv[1]);
if(b)console.log(b.nodeId,b.draw,b.occurrence,b.vertex,b.depth,b.position[0],b.uv[1]);
// @ts-expect-error requires physical numeric coordinates
cpu.pickRawPointPixel("48",36);
// @ts-expect-error requires two coordinates
asset.pickRawPointPixel(48);
// @ts-expect-error nullable result must be checked
const bad:Hit=cpu.pickRawPointPixel(0,0);
