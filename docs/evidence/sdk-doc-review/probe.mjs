import {readFileSync} from 'node:fs';import * as cpu from '../../../packages/tria-web/src/index.ts';import * as gpu from '../../../packages/tria-web/src/gpu.ts';
const file=(suffix)=>readFileSync(new URL('../../../packages/tria-web/wasm/tria_wasm'+suffix+'_bg.wasm',import.meta.url));
const capture=fn=>{try{return {ok:true,value:fn()}}catch(e){return {ok:false,error:e.message}}};
const quad={positions:[-1,-1,0,1,-1,0,1,1,0,-1,1,0],indices:[0,1,2,0,2,3],uvs:[0,0,1,0,1,1,0,1]};
for(const [name,sdk,suffix] of [['CPU',cpu,''],['GPU',gpu,'_gpu']]){
 sdk.initTriaSync(file(suffix));
 const e=new sdk.TriaEngine(64,64),another=new sdk.TriaEngine(64,64);
 const material=e.materials.create({unlit:true}), geometry=e.geometries.create(quad), texture=e.textures.create({width:1,height:1,data:Uint8Array.of(255,0,0,255)});
 const node=e.scene.addMesh('a',geometry,material),other=e.scene.addMesh('b',geometry,material);
 const independent={material:another.materials.create(),geometry:another.geometries.create(quad),node:another.scene.addGroup('other')};
 another.dispose();
 e.scene.remove(node);
 const inUse=capture(()=>e.geometries.remove(geometry));
 e.scene.remove(other);
 const retained={geometry:e.geometries.info(geometry).vertices,material:e.materials.get(material),texture:e.textures.size(texture)};
 e.materials.update(material,{texture});
 e.scene.addMesh('painted',geometry,material);
 e.camera.lookAt({eye:[0,0,4],target:[0,0,0]});
 const center=()=>Array.from(e.renderCpu().slice((32*64+32)*4,(32*64+32)*4+4));
 const before=center(), json=e.exportSceneJson();
 e.importSceneJson(json); const painted=e.scene.find('painted'), newMaterial=e.scene.getMaterials(painted)[0];const after=center(), imported=e.materials.get(newMaterial);
 const oldTexture=capture(()=>e.textures.size(texture));
 const coerced=capture(()=>e.geometries.info(e.geometries.create({positions:['0','0','0','1','0','0','0','1','0']})).vertices);
 console.log(JSON.stringify({name,local:{material,geometry,node,texture},independent,inUse,retained:{vertices:retained.geometry,texture:retained.texture},before,after,oldTexture,importedTexture:imported.texture,coerced}));e.dispose();
}
const e=new gpu.TriaEngine(64,64),m=e.models.loadGlb(readFileSync(new URL('../../../crates/tria-assets/fixtures/ribbon.glb',import.meta.url)));const cloth=m.find('Ribbon');
const idleSeek=capture(()=>{m.time=.5}),idleSpeed=capture(()=>{m.speed=2});
m.play(0,{loop:'once',time:1,speed:0});const full=e.scene.worldBounds(cloth),state={playing:m.playing,time:m.time,speed:m.speed};const json=e.exportSceneJson();e.importSceneJson(json);const newCloth=e.scene.find('Ribbon');console.log(JSON.stringify({model:{idleSeek,idleSpeed,state,full:full.max,after:e.scene.worldBounds(newCloth).max,oldPlaying:capture(()=>m.playing),oldNode:cloth,newCloth}}));e.dispose();
