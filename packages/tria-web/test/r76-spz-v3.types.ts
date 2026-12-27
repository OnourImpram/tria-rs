import {TriaEngine as Cpu} from "@tria-rs/web";
import {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const cpu: Cpu, asset: Asset;
declare const bytes: Uint8Array, buffer: ArrayBuffer;
const a: {readonly count: number; readonly version: 3; readonly antialiased: boolean} = cpu.splats.loadSpzV3(bytes,2);
const b: typeof a = asset.splats.loadSpzV3(buffer);
void [a,b];
