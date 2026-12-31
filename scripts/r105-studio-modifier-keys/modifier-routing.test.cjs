'use strict';
// Controlled direct invocation of the literal production listener, not DOM,
// browser hardware, OS/global shortcuts, or a simulated external navigation.
const test=require('node:test'),A=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),{createHash}=require('node:crypto');
const H=b=>createHash('sha256').update(b).digest('hex');
const source=fs.readFileSync(process.env.TRIA_R105_STUDIO_SOURCE||path.resolve(__dirname,'../../apps/studio/index.html'));
const begin=Buffer.from('// Keyboard shortcuts (1-9, 0 switch scenes;'),end=Buffer.from('new ResizeObserver(');
A.equal(source.indexOf(begin),source.lastIndexOf(begin));A.equal(source.indexOf(end),source.lastIndexOf(end));
A(source.indexOf(begin)>=0&&source.indexOf(end)>source.indexOf(begin));
const block=source.subarray(source.indexOf(begin),source.indexOf(end)),matrixRaw=fs.readFileSync(path.join(__dirname,'matrix.json'));
const matrix=JSON.parse(matrixRaw);
A.equal(matrix.length,35);A.equal(new Set(matrix.map(x=>x.id)).size,35);
console.log('R105_MODIFIER_SOURCE '+JSON.stringify({htmlSha256:H(source),blockSha256:H(block),matrixSha256:H(matrixRaw)}));
function observe(c){
 const actions=[],vp={closest:()=>null},rec=(k,...args)=>actions.push([k,...args]),handlers=[];
 const ctx={vp,studio:{},addEventListener:(type,fn)=>{A.equal(type,'keydown');handlers.push(fn)},
  selectScene:i=>rec('scene',i),resetCamera:()=>rec('reset'),
  changeGizmoMode:(i,b)=>rec('gizmo',i,b),toggleGizmoSpace:()=>rec('space'),
  runSceneEdit:v=>rec('edit',v),scaleZoom:v=>rec('zoom',v),orbitBy:(x,y)=>rec('orbit',x,y),
  $:id=>{A.equal(id,'play');return{click:()=>rec('play')}},
  cancelGizmoOnEscape:()=>{rec('cancel');return true}};
 vm.runInNewContext(block.toString('utf8'),ctx,{filename:'literal-studio-keyboard-listener'});
 A.equal(handlers.length,1);
 const target=c.target==='viewport'?vp:{closest:selector=>{
  A.equal(selector,'button,select,input,textarea');
  return ['button','select','input','textarea'].includes(c.target)?target:null;
 }};
 const ev={key:c.key,ctrlKey:c.ctrl,metaKey:c.meta,altKey:c.alt,shiftKey:c.shift,target,defaultPrevented:false,
  preventDefault(){this.defaultPrevented=true},
  getModifierState(n){A.equal(n,'AltGraph');return c.altGraph}};
 handlers[0](ev);
 return {prevented:ev.defaultPrevented,actions};
}
for(const c of matrix)test((c.required?'R105_REQUIRED ':'R105_POSITIVE ')+c.id,()=>{
 const got=observe(c);
 console.log('R105_MODIFIER '+JSON.stringify({id:c.id,...got}));
 A.deepEqual(got,c.desired);
});
