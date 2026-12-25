import { TriaEngine as CpuEngine } from "@tria-rs/web";
import { TriaEngine as AssetEngine } from "@tria-rs/web/gpu";
const target = { width: 1, height: 1 };
new CpuEngine(64, 48).renderToCanvas(target);
new AssetEngine(64, 48).renderToCanvas(target);
