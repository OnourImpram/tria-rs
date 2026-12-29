// Genuine pinned Three.js r188 positive ordinary metadata only. No Tria
// alpha proof, fixed packet, renderer, compressed decoding or device parity.
import assert from "node:assert/strict";
import {pathToFileURL} from "node:url";
const {REVISION,DataTexture,CompressedTexture,RGBAFormat,UnsignedByteType,UVMapping,RepeatWrapping,MirroredRepeatWrapping,ClampToEdgeWrapping,NearestFilter,LinearFilter,SRGBColorSpace,LinearSRGBColorSpace,RGBA_BPTC_Format,RGBA_ETC2_EAC_Format,RGBA_ASTC_4x4_Format}=await import(pathToFileURL(process.argv[2]));
assert.equal(REVISION,"188");
const wraps=new Map([[RepeatWrapping,"repeat"],[MirroredRepeatWrapping,"mirror"],[ClampToEdgeWrapping,"clamp"]]),filters=new Map([[NearestFilter,"nearest"],[LinearFilter,"linear"]]),colors=new Map([[SRGBColorSpace,"srgb"],[LinearSRGBColorSpace,"linear"]]);
const forms=new Map([[RGBAFormat,"rgba8"],[RGBA_BPTC_Format,"bc7-rgba"],[RGBA_ETC2_EAC_Format,"etc2-rgba8"],[RGBA_ASTC_4x4_Format,"astc-4x4-rgba"]]);
const rows=[];
function observe(name,t,want){
 const row={name,width:t.width,height:t.height,wrapU:wraps.get(t.wrapS),wrapV:wraps.get(t.wrapT),minFilter:filters.get(t.minFilter),magFilter:filters.get(t.magFilter),colorSpace:colors.get(t.colorSpace),storageFormat:forms.get(t.format),explicitMips:t.mipmaps.length,compressed:!!t.isCompressedTexture,generateMips:t.generateMipmaps};
 assert.deepEqual(row,want);rows.push(row);
}
const px=Uint8Array.of(255,0,0,255,0,0,255,255,0,255,0,255,255,255,255,255);
const t=new DataTexture(px,2,2,RGBAFormat,UnsignedByteType,UVMapping,MirroredRepeatWrapping,ClampToEdgeWrapping,NearestFilter,NearestFilter,1,SRGBColorSpace);
const base={name:"decoded",width:2,height:2,wrapU:"mirror",wrapV:"clamp",minFilter:"nearest",magFilter:"nearest",colorSpace:"srgb",storageFormat:"rgba8",explicitMips:0,compressed:false,generateMips:false};
observe("decoded",t,base);t.wrapS=ClampToEdgeWrapping;t.wrapT=RepeatWrapping;
observe("wrap",t,{...base,name:"wrap",wrapU:"clamp",wrapV:"repeat"});
t.image={data:Uint8Array.of(1,2,3,0,4,5,6,0),width:2,height:1};t.colorSpace=LinearSRGBColorSpace;t.minFilter=LinearFilter;t.magFilter=LinearFilter;
observe("updated",t,{...base,name:"updated",height:1,wrapU:"clamp",wrapV:"repeat",colorSpace:"linear",minFilter:"linear",magFilter:"linear"});
assert.deepEqual(rows[0],base);
for(const [format,color,count,name]of [[RGBA_BPTC_Format,LinearSRGBColorSpace,2,"bc7"],[RGBA_ETC2_EAC_Format,SRGBColorSpace,3,"etc2"],[RGBA_ASTC_4x4_Format,SRGBColorSpace,4,"astc"]]){
 const mips=Array.from({length:count},(_,i)=>{const width=Math.max(1,8>>i),height=Math.max(1,4>>i);return {width,height,data:new Uint8Array(Math.ceil(width/4)*Math.ceil(height/4)*16).fill(i+17)};});
 const c=new CompressedTexture(mips,8,4,format,UnsignedByteType,UVMapping,ClampToEdgeWrapping,MirroredRepeatWrapping,LinearFilter,LinearFilter,1,color);
 observe(name,c,{name,width:8,height:4,wrapU:"clamp",wrapV:"mirror",minFilter:"linear",magFilter:"linear",colorSpace:colors.get(color),storageFormat:forms.get(format),explicitMips:count,compressed:true,generateMips:false});
 assert.equal(c.image.data,undefined);
}
console.log(JSON.stringify({scope:"r188 ordinary DataTexture and explicit CompressedTexture authored metadata only",revision:REVISION,rows,noRenderer:true,noDecode:true,noAlphaProofParityClaim:true,noGpuMipOrDeviceParityClaim:true}));
