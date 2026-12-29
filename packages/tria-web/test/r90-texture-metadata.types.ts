import type {TriaEngine as CPU, TextureId} from "@tria-rs/web";
import type {TriaEngine as Asset} from "@tria-rs/web/gpu";
declare const cpu:CPU,asset:Asset,id:TextureId;
type Metadata=Readonly<{width:number;height:number;colorSpace:"srgb"|"linear";wrapU:"repeat"|"mirror"|"clamp";wrapV:"repeat"|"mirror"|"clamp";filter:"linear"|"nearest";linearLevelZero:boolean;storedMipLevels:number;maxMipLevels:number;storageFormat:"rgba8"|"bc7-rgba"|"etc2-rgba8"|"astc-4x4-rgba";constantAlphaByte:number|null}>;
const a:Metadata=cpu.textures.getMetadata(id);
const b:Metadata=asset.textures.getMetadata(id);
const alpha:number|null=a.constantAlphaByte;
const count:number=b.storedMipLevels;
void [alpha,count];
// @ts-expect-error texture ID must be supplied
cpu.textures.getMetadata();
// @ts-expect-error a string cannot coerce to a texture ID
asset.textures.getMetadata("0");
// @ts-expect-error no pixel byte budget is taken by fixed metadata
cpu.textures.getMetadata(id,16);
// @ts-expect-error stored alpha is a byte or null, never a bool
const wrong:{constantAlphaByte:boolean}=asset.textures.getMetadata(id);
void wrong;
