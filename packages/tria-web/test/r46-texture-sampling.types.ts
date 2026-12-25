// Compile-only public installed-package consumer of the additive sampler editor.
import type { TriaEngine as BaseEngine, TextureSamplingOptions as BaseSampling } from "@tria-rs/web";
import type { TriaEngine as AssetEngine, TextureSamplingOptions as AssetSampling } from "@tria-rs/web/gpu";
declare const base: BaseEngine;
declare const assets: AssetEngine;
const a: BaseSampling = {wrapU:"mirror",filter:"nearest"};
const b: AssetSampling = {wrapV:"clamp"};
const baseTextures: BaseEngine["textures"] = base.textures.setSampling(1,a).setSampling(1,{});
const assetTextures: AssetEngine["textures"] = assets.textures.setSampling(1,b).setSampling(1,{filter:undefined});
void baseTextures; void assetTextures;
for(const engine of [base,assets]) {
  // @ts-expect-error Numeric texture ID required.
  engine.textures.setSampling("1",{});
  // @ts-expect-error Color interpretation remains immutable by sampler edits.
  engine.textures.setSampling(1,{colorSpace:"linear"});
  // @ts-expect-error Tria does not expose Three.js wrapS names.
  engine.textures.setSampling(1,{wrapS:"clamp"});
  // @ts-expect-error Unsupported filter mode.
  engine.textures.setSampling(1,{filter:"mipmap"});
  // @ts-expect-error Explicit null is not an omitted sampler option.
  engine.textures.setSampling(1,{wrapU:null});
}
