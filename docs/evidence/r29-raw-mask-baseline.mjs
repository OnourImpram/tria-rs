import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
const directory=process.env.TRIA_R29_WASM_DIR||'tria-evidence/r27-hosted-web/wasm';
const sha=x=>createHash('sha256').update(x).digest('hex');
const bytes=fs.readFileSync(directory+'/tria_wasm_bg.wasm');
const {TriaEngine,initSync}=await import(pathToFileURL(process.cwd()+'/'+directory+'/tria_wasm.js'));
initSync({module:bytes});
console.log('SOURCE',fs.readFileSync(directory+'/../source-commit.txt','utf8').trim(),'WASM_SHA256',sha(bytes),'NODE',process.version);
const F=x=>Float32Array.from(x),D=x=>Float64Array.from(x),U=x=>Uint32Array.from(x);
const n=65, red=[255,0,0,255], green=[0,255,0,255], cyan=[0,188,188,255];
const nextUp=x=>{let f=F([x]); new Uint32Array(f.buffer)[0]++; return f[0];};
const eq=(a,b)=>Buffer.compare(a,b)===0;
const diff=(a,b)=>{let count=0;for(let i=0;i<a.length;i+=4)if(a[i]!==b[i]||a[i+1]!==b[i+1]||a[i+2]!==b[i+2]||a[i+3]!==b[i+3])count++;return count;};
const at=(z)=>F([0,0,z,0,0,0,1,1,1,1]); const cases=[];
const alphas=[['factor',.5,1,false],['vertex',1,.5,true],['product',.5,.5,true],['zero-factor',0,1,false],['zero-vertex',1,0,true],['one',1,1,false]];
let failures=0,controls=0;
for (const [type,positions,indices,z] of [
 ['lines',[-.8,0,0,.8,0,0],[0,1],1],
 ['points',[0,0,0],[0],1],
 ['near-clipped-line',[-.01,0,3.95,.30,0,3.0],[0,1],0],
]) for (const [label,factor,vertex,hasColors] of alphas) {
 let e=new TriaEngine(n,n);
 try {
 e.set_camera(0,0,4,0,0,0,Math.PI/3,.1,30);
 e.set_clear_color(0,0,0,1);
 const material=(rgba,cutoff=NaN,blend=false)=>e.set_material(undefined,'unlit,baseColor,alphaCutoff,blend',D([1,...rgba,cutoff,+blend]));
 const geom=(pos,idx,col,topo)=>e.create_geometry(F(pos),U(idx),undefined,undefined,undefined,col&&F(col),undefined,topo);
 const quad=geom([-3,-3,0,3,-3,0,3,3,0,-3,3,0],[0,1,2,0,2,3],null,'triangles');
 const back=e.add_node('green',undefined,quad,material([0,1,0,1]),at(0),true);
 const witness=e.add_node('blue-blend',undefined,quad,material([0,0,1,.5],NaN,true),at(.5),false);
 const topo=type==='points'?'points':'lines';
 const color=hasColors?Array.from({length:positions.length/3},()=>[1,1,1,vertex]).flat():null;
 const raw=geom(positions,indices,color,topo);
 const alpha=Math.fround(factor*vertex), low=alpha*.5, high=nextUp(alpha);
 const mat=material([1,0,0,factor],alpha);
 const node=e.add_node('raw',undefined,raw,mat,at(z),false);
 const render=()=>Buffer.from(e.render_cpu());
 const pick=(x,y)=>Array.from(e.pick_pixel(x,y));
 const c=(cutoff)=>{e.set_material(mat,'alphaCutoff',D([cutoff])); assert.equal(e.material_values(mat,'alphaCutoff')[0],cutoff);return render()};
 const clear=render(); e.set_node_visible(witness,true);const clearW=render();e.set_node_visible(witness,false);
 e.set_node_visible(node,true);
 const lower=c(low),equal=c(alpha),above=c(high),cutoffZero=c(0),whole=c(nextUp(1));
 assert.equal(eq(lower,equal),true);assert.equal(eq(cutoffZero,equal),true);
 assert.equal(eq(whole,clear),true);assert.ok(diff(equal,clear)>0);
 const hit=Array.from({length:n*n},(_,i)=>i).find(i=>equal[i*4]===255&&equal[i*4+1]===0&&equal[i*4+2]===0);
 assert.notEqual(hit,undefined);let x=hit%n,y=Math.floor(hit/n);
 const pixel=(image)=>Array.from(image.subarray(hit*4,hit*4+4));
 assert.deepEqual(pixel(equal),red);assert.deepEqual(pixel(clear),green);assert.deepEqual(pixel(clearW),cyan);
 c(high);assert.equal(pick(x,y)[0],back);
 e.set_node_visible(witness,true);
 const aboveW=render(), picked=pick(x,y);
 assert.equal(picked[0],witness);
 e.set_node_visible(node,false);assert.equal(eq(render(),clearW),true);
 assert.equal(pick(x,y)[0],witness);e.set_node_visible(node,true);
 const equalW=c(alpha);assert.deepEqual(pixel(equalW),red);
 e.set_node_visible(witness,false);
 if(type!=='near-clipped-line') {
   e.set_node_position(node,0,0,-.5);assert.equal(eq(render(),clear),true);
 }
 const passed=eq(above,clear)&&eq(aboveW,clearW);
 if(!passed)failures++;
 controls++;
 console.log(JSON.stringify({type,label,alpha,cutoffBits:new Uint32Array(F([high]).buffer)[0].toString(16),high,covered:diff(equal,clear),aboveVisible:diff(above,clear),aboveVsEqual:diff(above,equal),depthWitnessDifference:diff(aboveW,clearW),abovePixel:pixel(above),aboveWitnessPixel:pixel(aboveW),expectedWitnessPixel:pixel(clearW),pickNode:picked[0],pickDepth:picked[3],pixel:[x,y],equalSHA256:sha(equal),aboveSHA256:sha(above),clearSHA256:sha(clear),pass:passed}));
 } finally { e.free(); }
}
console.log('SUMMARY',JSON.stringify({cases:controls,expectedMaskFailures:failures,passed:controls-failures,texture:'none',depth:'later transparent image witness; no direct WASM depth read'}));
assert.equal(controls,18);
assert.equal(failures,15,'baseline should fail below-threshold raw MASK in all non-one cases');
