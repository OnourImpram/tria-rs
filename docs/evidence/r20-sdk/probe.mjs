import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import * as cpu from '../../packages/tria-web/src/index.ts';
import * as gpu from '../../packages/tria-web/src/gpu.ts';
const cap=f=>{try{f();return {ok:true}}catch(e){return {ok:false,error:e.message}}};
for(const [kind,sdk,suffix] of [['CPU',cpu,''],['GPU',gpu,'_gpu']]){
 const bytes=readFileSync(new URL('../../packages/tria-web/wasm/tria_wasm'+suffix+'_bg.wasm',import.meta.url));sdk.initTriaSync(bytes);
 for(const style of ['line','point']){
  const e=new sdk.TriaEngine(64,64);e.camera.lookAt({eye:[0,0,4],target:[0,0,0]});
  const original=style==='line'?{width:12}:{size:[12,12],units:'pixels'};
  const mat=e.materials.create({unlit:true,baseColor:[1,0,0,1],[style]:original});
  if(style==='line'){const geom=e.geometries.create({positions:[-1,0,0,1,0,0],topology:'lines'});e.scene.addMesh('line',geom,mat);}
  else e.scene.addPrimitive('point','point',mat);
  const pickBefore=e.pickPixel(32,35), before=e.renderCpu(), beforeMat=e.materials.get(mat);
  const invalid=style==='line'?{width:NaN}:{size:[NaN,12],units:'pixels'};
  const update=cap(()=>e.materials.update(mat,{baseColor:[0,1,0,1],[style]:invalid}));
  const after=e.renderCpu(),afterMat=e.materials.get(mat),pickAfter=e.pickPixel(32,35);
  const nanControl=style==='line'?cap(()=>e.materials.update(mat,{line:{width:12,dash:NaN}})):cap(()=>e.materials.update(mat,{point:{size:[12,NaN]}}));
  console.log(JSON.stringify({kind,sha:createHash('sha256').update(bytes).digest('hex'),style,update,beforeStyle:beforeMat[style],afterStyle:afterMat[style],beforeColor:beforeMat.baseColor,afterColor:afterMat.baseColor,pickBefore:pickBefore?.primitive??null,pickAfter:pickAfter?.primitive??null,imageChanged:Buffer.compare(before,after)!==0,nanControl}));
  e.dispose();
 }
}
