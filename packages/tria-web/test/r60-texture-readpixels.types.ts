// Additive bounded stored RGBA readback, both installed public entrypoints.
import type { TriaEngine as Cpu, TextureId, TexturePixelSnapshot, PixelSource } from "@tria-rs/web";
import type { TriaEngine as Asset } from "@tria-rs/web/gpu";
declare const cpu: Cpu, asset: Asset, texture: TextureId;
const a: TexturePixelSnapshot = cpu.textures.readPixels(texture);
const b: TexturePixelSnapshot = asset.textures.readPixels(texture, 16);
const source: PixelSource = a;
a.data[0] = 21;
cpu.textures.update(texture, source);
const filter: "linear" | "nearest" = b.filter;
const colorSpace: "linear" | "srgb" = a.colorSpace;
const wrap: "repeat" | "mirror" | "clamp" = a.wrapU;
const flag: boolean = b.linearLevelZero;
void [filter, colorSpace, wrap, flag];
// @ts-expect-error string is not a texture ID.
cpu.textures.readPixels("texture");
// @ts-expect-error missing required texture ID.
asset.textures.readPixels();
// @ts-expect-error a byte budget is numeric, not an options object.
cpu.textures.readPixels(texture, { maxBytes: 16 });
// @ts-expect-error no mip-level selector in this API.
asset.textures.readPixels(texture, 16, 1);
