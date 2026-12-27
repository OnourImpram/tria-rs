import type { TriaEngine as CPU, TextureId, PixelSource, Textures } from "@tria-rs/web";
import type { TriaEngine as Asset } from "@tria-rs/web/gpu";
declare const cpu: CPU, asset: Asset, id: TextureId;
const p:Readonly<PixelSource>={width:2,height:2,data:new Uint8Array(16)};
const a:Textures=cpu.textures.updateRegion(id,1,1,p);
const b:Textures=asset.textures.updateRegion(id,1,1,{width:2,height:2,data:new Uint8ClampedArray(16)},48);
a.setSampling(id,{filter:"nearest"}); b.setColorSpace(id,"linear");
// @ts-expect-error coordinate is numeric
cpu.textures.updateRegion(id,"1",1,p);
// @ts-expect-error region accepts packed RGBA byte views only
asset.textures.updateRegion(id,1,1,{width:2,height:2,data:new Float32Array(16)});
// @ts-expect-error full resident cap is numeric
asset.textures.updateRegion(id,1,1,p,"48");
