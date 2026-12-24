const {test}=require('node:test');
const assert=require('node:assert/strict');
const {score,assertPicture,assertBackend,assertWidth}=require('./browser-evidence.cjs');
function sample(fn) {
  const w=128,h=96,buf=new Uint8Array(w*h*4);
  for(let y=0;y<h;y++)for(let x=0;x<w;x++)buf.set([...fn(x,y),255],(y*w+x)*4);
  return score(buf,w,h);
}
test('flat frame and tiny multicolor label do not count as rendering',()=>{
  const flat=sample(()=>[1,2,3]);
  assert.deepEqual(flat.dominantRgb,[1,2,3]);
  assert.equal(flat.dominantRgbCoverage,1);
  for(const image of [sample(()=>[1,2,3]),sample((x,y)=>x<16&&y<16?[x*16,y*16,(x+y)*8]:[1,2,3])])
    for(const kind of ['web','studio'])assert.throws(()=>assertPicture(image,kind),/Empty or localized/);
});
test('distributed scene colors pass the web package control',()=>{
  assertPicture(sample((x,y)=>[x*2,y*2,(x+y)%256]),'web');
});
test('a fallback on any scene is not a passing WebGPU or auto run',()=>{
  assertBackend('WebGPU',/WebGPU/,'WebGPU',0);
  assert.throws(()=>assertBackend('CPU',/WebGPU/,'WebGPU',1));
  assert.throws(()=>assertBackend('CPU',/WebGPU|CPU/,'WebGPU',9));
});

test('a 651px shader panel is not a 390px mobile layout',()=>{
  assertWidth({document:390,viewport:390},390,'gallery');
  for (const dimensions of [{document:651,viewport:651},{document:651,viewport:390},{document:390,viewport:651}]) {
    assert.throws(()=>assertWidth(dimensions,390,'shader'),/Page exceeds configured viewport/);
  }
});
