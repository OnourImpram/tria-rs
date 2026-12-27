import type { TriaEngine as CPU } from "@tria-rs/web";
import type { TriaEngine as Asset } from "@tria-rs/web/gpu";
declare const cpu: CPU, asset: Asset;
const a:typeof cpu.scene = cpu.scene.setDrawLayerMaskAt(1,0,0x80000000);
const b:typeof asset.scene = asset.scene.setDrawLayerMaskAt(1,1,0);
const masks:number[] = cpu.scene.getDrawLayerMasks(1);
const c:typeof asset.scene = asset.scene.setDrawLayerMask(1,0xffffffff);
const d:number = asset.scene.getActiveDrawLayerMask();
masks[0]=0; void [a,b,c,d];
// @ts-expect-error index is numeric
cpu.scene.setDrawLayerMaskAt(1,"0",1);
// @ts-expect-error mask is numeric
asset.scene.setDrawLayerMaskAt(1,0,"1");
// @ts-expect-error node ID is numeric
cpu.scene.setDrawLayerMaskAt("node",0,1);
