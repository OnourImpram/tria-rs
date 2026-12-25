// Compile-only against the installed public entries, not source paths.
import type { TriaEngine as Base, HdrEnvironmentPixels as BasePixels, HdrEnvironmentOptions as BaseOptions } from "@tria-rs/web";
import type { TriaEngine as Asset, HdrEnvironmentPixels as AssetPixels, HdrEnvironmentOptions as AssetOptions } from "@tria-rs/web/gpu";
declare const base:Base, asset:Asset;
const pixels:BasePixels={width:16,height:8,data:new Float32Array(16*8*3)};
const options:AssetOptions={intensity:.25};
const assetPixels:AssetPixels=pixels;
const baseOptions:BaseOptions=options;
base.lights.setHdrEnvironment(pixels,baseOptions).clearIbl();
asset.lights.setHdrEnvironment(assetPixels,options).enableStudioIbl();
for(const engine of [base,asset]) {
  engine.lights.setHdrEnvironment(new Uint8Array());
  engine.lights.setHdrEnvironment(new ArrayBuffer(0),{intensity:1});
  // @ts-expect-error HDR RGB pixels require a genuine float32 view.
  engine.lights.setHdrEnvironment({width:1,height:1,data:new Uint8Array(3)});
  // @ts-expect-error Numeric dimensions.
  engine.lights.setHdrEnvironment({width:"1",height:1,data:new Float32Array(3)});
  // @ts-expect-error Numeric intensity.
  engine.lights.setHdrEnvironment(new Uint8Array(),{intensity:"1"});
  // @ts-expect-error No equirectangular rotation or background API claimed.
  engine.lights.setHdrEnvironment(new Uint8Array(),{rotation:1});
  // @ts-expect-error A source is required.
  engine.lights.setHdrEnvironment();
}
