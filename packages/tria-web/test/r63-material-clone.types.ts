// Actual installed declarations, both CPU-capable entry points.
import type { TriaEngine as Cpu, MaterialId } from "@tria-rs/web";
import type { TriaEngine as Asset } from "@tria-rs/web/gpu";
declare const cpu: Cpu, asset: Asset, material: MaterialId;
const a: MaterialId = cpu.materials.clone(material);
const b: MaterialId = asset.materials.clone(material);
cpu.materials.update(a, { roughness: 0.5 });
asset.materials.get(b);
// @ts-expect-error string is not a material ID.
cpu.materials.clone("material");
// @ts-expect-error the source ID is required.
asset.materials.clone();
// @ts-expect-error no options object.
cpu.materials.clone({ id: material });
// @ts-expect-error clone does not deep-copy textures or accept mode options.
asset.materials.clone(material, { textures: true });
