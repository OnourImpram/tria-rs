// Supplemental JS wrapper boundary, not a native or generated-glue test.
import assert from "node:assert/strict";
import {test} from "node:test";
import {runInNewContext} from "node:vm";
import {Geometries as CpuGeometries} from "../src/index.ts";
import {Geometries as GpuGeometries} from "../src/gpu.ts";

const A32=Uint32Array,A16=Uint16Array,typed=Object.getPrototypeOf(A32.prototype);
const length=Object.getOwnPropertyDescriptor(typed,"length").get;
const buffer=Object.getOwnPropertyDescriptor(typed,"buffer").get;
for(const [entry,Geometries] of [["CPU",CpuGeometries],["GPU-capable CPU",GpuGeometries]]){
 test(entry+": R102 index-range input copy invokes no mutable typed-array hooks",()=>{
  const first=runInNewContext("new Uint16Array(new Uint16Array([99,2,0,99]).buffer,2,2)");
  const second=runInNewContext("new Uint32Array(new Uint32Array([99,2,0,99]).buffer,4,2)");
  const firstBuffer=buffer.call(first),secondBuffer=buffer.call(second);
  const invalid=new A32(new SharedArrayBuffer(8));
  const proxies=[invalid,new Proxy(second,{}),Object.create(A32.prototype)];
  const results=[],errors=[];
  let hooks=0;
  const facade=new Geometries({update_geometry_indices_range(id,offset,items,cap){
   results.push({id,offset,cap,length:length.call(items),storage:buffer.call(items),values:[items[0],items[1]],prototype:Object.getPrototypeOf(items)});
  }});
  const fail=()=>{hooks++;throw Error("unexpected typed-array hook");};
  const changes=[
   ...["length","buffer","byteOffset","byteLength"].map(key=>[typed,key,{get:fail,configurable:true}]),
   [typed,Symbol.iterator,{value:fail,configurable:true}],
   [typed,"subarray",{value:fail,configurable:true}],
   [typed,"set",{value:fail,configurable:true}],
   [A16.prototype,"constructor",{value:{get [Symbol.species](){return fail();}},configurable:true}],
   [A32.prototype,"constructor",{value:{get [Symbol.species](){return fail();}},configurable:true}],
   [globalThis,"Uint16Array",{value:fail,configurable:true}],
   [globalThis,"Uint32Array",{value:fail,configurable:true}],
  ];
  const originals=changes.map(([target,key])=>[target,key,Object.getOwnPropertyDescriptor(target,key)]);
  let returned;
  try{
   for(const [target,key,descriptor] of changes)Object.defineProperty(target,key,descriptor);
   returned=[facade.updateIndexRange(7,2,first,164),facade.updateIndexRange(7,2,second,164)];
   for(const invalid of proxies){try{facade.updateIndexRange(7,2,invalid,164);}catch(error){errors.push(error);}}
  }finally{
   for(const [target,key,descriptor] of originals.reverse()){
    if(descriptor)Object.defineProperty(target,key,descriptor);else delete target[key];
   }
  }
  assert.equal(hooks,0);assert.deepEqual(returned,[facade,facade]);assert.equal(errors.length,3);
  assert.equal(results.length,2);
  for(const result of results){
   assert.deepEqual([result.id,result.offset,result.cap,result.length],[7,2,164,2]);
   assert.equal(result.prototype,A32.prototype);assert.deepEqual(result.values,[2,0]);
   assert.notEqual(result.storage,firstBuffer);assert.notEqual(result.storage,secondBuffer);
  }
  assert.notEqual(results[0].storage,results[1].storage);
 });
}
