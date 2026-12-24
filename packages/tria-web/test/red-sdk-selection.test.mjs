// Use a fresh process (node --test's default file isolation): WASM linear memory is high-water, not live heap.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import {initTriaSync,TriaEngine} from '../src/index.ts';
import {wasm_memory} from '../wasm/tria_wasm.js';
initTriaSync(readFileSync(new URL('../wasm/tria_wasm_bg.wasm',import.meta.url)));
test('retiring selected nodes plateaus in WASM memory just like retiring unselected nodes',t=>{
 const e=new TriaEngine(16,16);t.after(()=>e.dispose());
 function sample(selected){
  const sizes=[];
  for(let batch=0;batch<12;batch++){
   for(let i=0;i<2048;i++){
    const id=e.scene.addGroup('selection');
    if(selected)e.scene.setSelected(id,true);
    e.scene.remove(id);
   }
   assert.equal(e.telemetry().nodes,0);sizes.push(wasm_memory().buffer.byteLength);
  }
  return sizes;
 }
 const off=sample(false),on=sample(true);
 assert.equal(off.at(-1),off[0],JSON.stringify(off));
 assert.equal(on.at(-1),on[0],JSON.stringify({off,on}));
});
