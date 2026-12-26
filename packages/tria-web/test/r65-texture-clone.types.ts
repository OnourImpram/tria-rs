// Actual installed declarations, both CPU-capable public entries.
import type { TriaEngine as Cpu, TextureId } from "@tria-rs/web";
import type { TriaEngine as Asset } from "@tria-rs/web/gpu";
declare const cpu: Cpu, asset: Asset, texture: TextureId;
const a: TextureId = cpu.textures.clone(texture);
const b: TextureId = asset.textures.clone(texture);
cpu.textures.update(a, { width: 1, height: 1, data: new Uint8Array(4) });
asset.textures.setSampling(b, { wrapU: "clamp" });
// @ts-expect-error a string is not a texture ID.
cpu.textures.clone("texture");
// @ts-expect-error the source ID is required.
asset.textures.clone();
// @ts-expect-error no options object, only a texture ID.
cpu.textures.clone({ id: texture });
// @ts-expect-error no mip/deep-copy mode or second argument.
asset.textures.clone(texture, { mips: true });
