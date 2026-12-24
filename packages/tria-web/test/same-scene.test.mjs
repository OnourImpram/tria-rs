import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {test} from 'node:test';
import {initTriaSync,TriaEngine} from '../dist/index.js';
import {WIDTH,HEIGHT,workload,populate,inspectPicture,comparePictures,checkTelemetry} from '../examples/same-scene.mjs';
initTriaSync(readFileSync(new URL('../wasm/tria_wasm_bg.wasm',import.meta.url)));
test('same-scene actual CPU controls reject invalid evidence',()=>{
 for(const side of [16,32,64]){const spec=workload(side);assert.equal(spec.instances.length,side*side);assert.equal(spec.submittedTriangles,12*side*side);assert.deepEqual(spec,workload(side));}assert.throws(()=>workload(0),/side must be/);
 const spec=workload(16),engine=populate(new TriaEngine(WIDTH,HEIGHT),spec);
 try{const pixels=engine.renderCpu();checkTelemetry(spec,engine.telemetry());const visual=inspectPicture(spec,pixels);assert.equal(visual.samples.length,7);assert.deepEqual(comparePictures(pixels,pixels),{union:visual.foreground,intersection:visual.foreground,maskIou:1,unionRgbMae:0});const blank=new Uint8Array(pixels.length);for(let i=3;i<blank.length;i+=4)blank[i]=255;assert.throws(()=>inspectPicture(spec,blank),/visual fixture control failed/);assert.throws(()=>comparePictures(pixels,blank),/paired visual contract failed/);const wrong=pixels.slice(),probe=visual.samples[0],i=4*(probe.y*WIDTH+probe.x);wrong.set([255,255,255,255],i);assert.throws(()=>inspectPicture(spec,wrong),/visual fixture control failed/);const alpha=pixels.slice();alpha[i+3]=254;assert.throws(()=>inspectPicture(spec,alpha),/visual fixture control failed/);assert.throws(()=>checkTelemetry(spec,{...engine.telemetry(),triangles:spec.submittedTriangles-12}),/count contract failed/);}finally{engine.dispose();}
});
