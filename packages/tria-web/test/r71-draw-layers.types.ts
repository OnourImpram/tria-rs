import {TriaEngine as Base} from "@tria-rs/web";
import {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const cpu: Base, gpu: Asset;
const a:typeof cpu.scene = cpu.scene.setDrawLayerMask(1,0x80000000);
const b:number[] = gpu.scene.getDrawLayerMasks(1);
const c:typeof gpu.scene = gpu.scene.setActiveDrawLayerMask(0xffffffff);
const d:number = cpu.scene.getActiveDrawLayerMask();
b[0]=0;
void [a,c,d];
// @ts-expect-error mask is numeric, not a string
cpu.scene.setDrawLayerMask(1,"1");
// @ts-expect-error mask is numeric, not a bigint
gpu.scene.setActiveDrawLayerMask(1n);
// @ts-expect-error node IDs remain numeric
cpu.scene.getDrawLayerMasks("node");
