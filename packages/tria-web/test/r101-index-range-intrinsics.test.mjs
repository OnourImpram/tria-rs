// Supplemental selected-range boundary control, separate from the frozen 10-case fixture.
// A raw stub isolates the SDK wrapper from any renderer or wasm-bindgen JS method.
import assert from "node:assert/strict";
import {test} from "node:test";
import {runInNewContext} from "node:vm";
import {Geometries as CpuGeometries} from "../src/index.ts";
import {Geometries as GpuGeometries} from "../src/gpu.ts";

const Array32=Uint32Array, concrete=Array32.prototype, typed=Object.getPrototypeOf(concrete);
const good=()=>runInNewContext("new Uint32Array(new Uint32Array([9,0,4,9,2,2,3,1,9]).buffer,4,7)");
const bad=()=>new Array32([0,4,9,2,2,3,4]);
for(const [entry,Geometries] of [["CPU",CpuGeometries],["GPU-capable CPU",GpuGeometries]]){
 test(entry+": R101 index-range copy invokes no mutable typed-array hooks",()=>{
  let value=good(),rawCalls=0,hooks=0,answer,rejected;
  const facade=new Geometries({geometry_index_range(){rawCalls++;return value;}});
  const forbidden=()=>{hooks++;throw Error("unexpected typed-array hook");};
  const descriptors=[
   [typed,"length",{get:forbidden,configurable:true}],
   [typed,"buffer",{get:forbidden,configurable:true}],
   [typed,Symbol.iterator,{value:forbidden,configurable:true}],
   [typed,"subarray",{value:forbidden,configurable:true}],
   [concrete,"constructor",{value:{get [Symbol.species](){return forbidden();}},configurable:true}],
   [globalThis,"Uint32Array",{value:forbidden,configurable:true}],
  ];
  const originals=descriptors.map(([target,key])=>[target,key,Object.getOwnPropertyDescriptor(target,key)]);
  const invalid=bad();
  // No assertions, asynchronous work or external renderer/native calls while
  // temporarily replacing global hooks. Restore even when the wrapper fails.
  try{
   for(const [target,key,descriptor] of descriptors)Object.defineProperty(target,key,descriptor);
   answer=facade.readIndexRange(7,2,2,8);
   value=invalid;
   try{facade.readIndexRange(7,2,2,8);}catch(error){rejected=error;}
  }finally{
   for(const [target,key,descriptor] of originals.reverse()){
    if(descriptor)Object.defineProperty(target,key,descriptor);else delete target[key];
   }
  }
  assert.equal(hooks,0);assert.equal(rawCalls,2);
  assert.equal(answer.topology,"triangles");assert.equal(answer.firstIndex,2);
  assert.equal(answer.vertexCount,4);assert.equal(answer.totalIndexCount,9);
  assert.equal(Object.getPrototypeOf(answer.indices),concrete);
  assert.deepEqual([...answer.indices],[3,1]);
  assert.match(rejected?.message??"",/^invalid geometry index range value$/);
  answer.indices.fill(0);
  const again=good();value=again;
  const owned=facade.readIndexRange(7,2,2,8).indices;
  assert.notEqual(owned.buffer,again.buffer);assert.deepEqual([...owned],[3,1]);
 });
}
