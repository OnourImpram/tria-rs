import { TriaEngine, type PostProcessOptions, type ToneMap } from "@tria-rs/web";
import { TriaEngine as GpuEngine } from "@tria-rs/web/gpu";

class Effects implements PostProcessOptions {
  readonly vignette = .35;
  get toneMap(): ToneMap { return "neutral"; }
  get exposure(): number { return 2; }
  get bloomEnabled(): boolean | undefined { return undefined; }
}
class InvalidComputedExposure implements PostProcessOptions {
  readonly toneMap = "neutral" as const;
  get exposure(): number { return NaN; } // runtime finiteness must still be validated
}
declare const cpu: TriaEngine;
declare const gpu: GpuEngine;
for (const engine of [cpu, gpu]) {
  engine.postProcess.set(new Effects());
  engine.postProcess.set(new InvalidComputedExposure());
  // @ts-expect-error exposure is numeric, not a string
  engine.postProcess.set({ exposure: "bright" });
}
