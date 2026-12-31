import type {TriaEngine as Base,TextureId,TexturePixelSnapshot,TexturePixelRegion} from "../src/index.ts";
import type {TriaEngine as Asset,TexturePixelRegion as AssetRegion} from "../src/gpu.ts";
declare const base:Base,asset:Asset,id:TextureId;
const whole:TexturePixelSnapshot=base.textures.readPixels(id,48);
const legacy=asset.textures.updateRegion(id,1,1,{width:2,height:2,data:new Uint8Array(16)},48);
const a:TexturePixelRegion=base.textures.readRegion(id,1,1,2,2,16);
const b:AssetRegion=asset.textures.readRegion(id,1,1,2,2,16);
type Sig=(id:TextureId,x:number,y:number,width:number,height:number,maxBytes:number)=>TexturePixelRegion;
type Actual<T>=T extends {readRegion:infer F extends (...args:never[])=>unknown}?F:Sig;
type Exact<A,B>=(<T>()=>T extends A?1:2) extends (<T>()=>T extends B?1:2)?true:false;
type Assert<T extends true>=T;
type A=Assert<Exact<Parameters<Actual<Base["textures"]>>,Parameters<Sig>>>;
type B=Assert<Exact<Parameters<Actual<Asset["textures"]>>,Parameters<Sig>>>;
type ReturnExact<T,R>=T extends {readRegion:infer F extends (...args:never[])=>unknown}?Exact<ReturnType<F>,R>:true;
type C=Assert<ReturnExact<Base["textures"],TexturePixelRegion>>;
type D=Assert<ReturnExact<Asset["textures"],AssetRegion>>;
type Shape={readonly textureWidth:number;readonly textureHeight:number;readonly x:number;readonly y:number;readonly width:number;readonly height:number;readonly data:Uint8Array;readonly colorSpace:"srgb"|"linear";readonly wrapU:"repeat"|"mirror"|"clamp";readonly wrapV:"repeat"|"mirror"|"clamp";readonly filter:"linear"|"nearest";readonly linearLevelZero:boolean};
type ShapeExact<T>=T extends {readRegion:(...args:never[])=>unknown}?Exact<keyof ReturnType<Actual<T>>,keyof Shape>:true;
type E=Assert<ShapeExact<Base["textures"]>>;
type F=Assert<ShapeExact<Asset["textures"]>>;
const cpuShape:Shape=a,gpuShape:Shape=b;
void [whole,legacy,cpuShape,gpuShape];
// @ts-expect-error explicit selected payload budget is mandatory
base.textures.readRegion(id,1,1,2,2);
// @ts-expect-error no coercive coordinates
asset.textures.readRegion(id,"1",1,2,2,16);
// @ts-expect-error rectangle dimensions are numeric
base.textures.readRegion(id,1,1,[2],2,16);
// @ts-expect-error texture ID must be numeric
asset.textures.readRegion("1",1,1,2,2,16);
// @ts-expect-error no options-object alternative
base.textures.readRegion(id,{x:1,y:1,width:2,height:2},16);
// @ts-expect-error byte budget is numeric
asset.textures.readRegion(id,1,1,2,2,"16");
export type Checks=[A,B,C,D,E,F];
