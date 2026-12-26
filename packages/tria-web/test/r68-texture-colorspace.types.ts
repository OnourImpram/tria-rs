// Strict installed declarations: both entries, fluent return, literal choice only.
import type { TriaEngine as Cpu, TextureId } from "@tria-rs/web";
import type { TriaEngine as Asset } from "@tria-rs/web/gpu";
declare const cpu: Cpu, asset: Asset, id: TextureId;
const a: typeof cpu.textures = cpu.textures.setColorSpace(id, "linear");
const b: typeof asset.textures = asset.textures.setColorSpace(id, "srgb");
a.readPixels(id);
b.setSampling(id, { wrapU: "clamp" });
// @ts-expect-error not a supported color encoding
cpu.textures.setColorSpace(id, "display-p3");
// @ts-expect-error object is not a color-space literal
asset.textures.setColorSpace(id, { colorSpace: "linear" });
// @ts-expect-error ID must be numeric
cpu.textures.setColorSpace("0", "linear");
// @ts-expect-error required explicit encoding, no default
asset.textures.setColorSpace(id);
// @ts-expect-error no conversion or upload option
cpu.textures.setColorSpace(id, "linear", { convertPixels: true });
