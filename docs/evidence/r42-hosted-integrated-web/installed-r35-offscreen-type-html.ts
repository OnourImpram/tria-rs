import { TriaEngine as CpuEngine } from "@tria-rs/web";
import { TriaEngine as AssetEngine } from "@tria-rs/web/gpu";
const target = document.createElement("canvas");
new CpuEngine(64, 48).renderToCanvas(target);
new AssetEngine(64, 48).renderToCanvas(target);
