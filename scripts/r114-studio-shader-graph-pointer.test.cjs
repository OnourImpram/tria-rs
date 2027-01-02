'use strict';
const A=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {test}=require('node:test'),{createHash}=require('node:crypto');
const source=fs.readFileSync(process.env.TRIA_R114_STUDIO_NODE_EDITOR||path.join(__dirname,'../apps/studio/node_editor.js'));
const H=b=>createHash('sha256').update(b).digest('hex');
console.log('R114_GRAPH_SOURCE '+JSON.stringify({sha256:H(source),bytes:source.length}));
class Target {
 constructor(){this.listeners=new Map()}
 addEventListener(type,fn){let set=this.listeners.get(type);if(!set)this.listeners.set(type,set=new Set());set.add(fn)}
 removeEventListener(type,fn){this.listeners.get(type)?.delete(fn)}
 send(type,ev={}){for(const fn of [...(this.listeners.get(type)||[])])fn({type,...ev})}
 count(){return [...this.listeners.values()].reduce((n,s)=>n+s.size,0)}
}
class Element extends Target {
 constructor(tag){super();this.tagName=tag;this.children=[];this.attrs=new Map();this.style={};this.textContent='';this.parentElement=null;this.value='';this.clientWidth=360;this.clientHeight=220;this.scrollLeft=0;this.scrollTop=0;this.captures=new Set()}
 setAttribute(k,v){this.attrs.set(k,String(v));if(k==='value')this.value=String(v)}
 getAttribute(k){return this.attrs.get(k)??null}
 append(...nodes){for(const n of nodes){n.parentElement=this;this.children.push(n)}}
 replaceChildren(...nodes){for(const n of this.children)n.parentElement=null;this.children=[];this.append(...nodes)}
 setPointerCapture(id){this.captures.add(id)}
 hasPointerCapture(id){return this.captures.has(id)}
 releasePointerCapture(id){this.captures.delete(id)}
}
const graph={schema_version:1,nodes:[{op:'ConstFloat',value:1},{op:'ConstFloat',value:2},{op:'Add',a:0,b:1}],output:{color:2},displacement:null};
const graph2={schema_version:1,nodes:[{op:'ConstFloat',value:5},{op:'ConstFloat',value:8},{op:'Mul',a:0,b:1}],output:{color:2},displacement:null};
function harness(){
 const W=new Target(),mount=new Element('mount'),doc={createElement:t=>new Element(t),createElementNS:(_,t)=>new Element(t)};
 const applied=[];const c=vm.createContext({window:W,document:doc});vm.runInContext(source.toString('utf8'),c,{filename:'literal-node-editor.js'});
 const editor=W.TriaNodeEditor.create(mount,{onApplyJson:x=>{applied.push(x);return null}});editor.loadJson(JSON.stringify(graph));
 const all=n=>[n,...n.children.flatMap(all)],svg=()=>all(mount).find(n=>n.tagName==='svg'),node=id=>all(svg()).find(n=>n.getAttribute('data-node-index')===String(id));
 const snap=()=>({positions:all(svg()).filter(n=>n.getAttribute('data-node-index')!==null).map(n=>[n.getAttribute('data-node-index'),n.getAttribute('transform')]),viewBox:svg().getAttribute('viewBox'),listeners:W.count(),applied:[...applied]});
 const event=(id,x,y,buttons=1)=>({pointerId:id,pointerType:'mouse',isPrimary:id===1,button:0,buttons,clientX:x,clientY:y,stopPropagation(){},preventDefault(){}});
 return {snap,down(id=1,n=0,x=100,y=100){node(n).send('pointerdown',event(id,x,y))},move(id,x,y,buttons=1){W.send('pointermove',event(id,x,y,buttons))},up(id,x=100,y=100){W.send('pointerup',event(id,x,y,0))},cancel(id){W.send('pointercancel',event(id,100,100,0))},reset(){all(mount).find(n=>n.tagName==='button'&&n.textContent==='Reset Layout').onclick()},load(){editor.loadJson(JSON.stringify(graph2))}};
}
const log=(label,row)=>console.log('R114_GRAPH_ROW '+JSON.stringify({label,...row}));
const xy=(s,n=0)=>s.positions.find(x=>x[0]===String(n))[1];
test('R114_REQUIRED foreign pointer motion and release never own a graph drag',()=>{
 const h=harness(),initial=h.snap();h.down();h.move(1,125,115);const owner=h.snap();h.move(2,270,240);const foreignMove=h.snap();h.up(2);h.move(1,150,130);const ownerAgain=h.snap();h.up(1);const released=h.snap();
 log('foreign',{initial,owner,foreignMove,ownerAgain,released});A.notEqual(xy(owner),xy(initial));A.equal(xy(foreignMove),xy(owner));A.notEqual(xy(ownerAgain),xy(owner));A.deepEqual(released.positions,ownerAgain.positions);A.equal(released.listeners,0);
});
test('R114_REQUIRED pointer cancellation retires drag and later independent movement is inert',()=>{
 const h=harness();h.down();h.move(1,125,115);const before=h.snap();h.cancel(1);const cancelled=h.snap();h.move(2,400,350,0);const later=h.snap();h.up(2);
 log('cancel',{before,cancelled,later});A.deepEqual(cancelled.positions,before.positions);A.equal(cancelled.listeners,0);A.deepEqual(later,cancelled);
});
test('R114_REQUIRED reset layout retires an active graph drag',()=>{
 const h=harness(),initial=h.snap();h.down(1,2);h.move(1,125,115);h.reset();const reset=h.snap();h.move(1,2000,1800);const later=h.snap();h.up(1);
 log('reset-active',{initial,reset,later});A.deepEqual(reset.positions,initial.positions);A.equal(reset.viewBox,initial.viewBox);A.equal(reset.listeners,0);A.deepEqual(later,reset);
});
test('R114_REQUIRED replacing graph document retires an active drag',()=>{
 const h=harness();h.down(1,2);h.move(1,125,115);h.load();const loaded=h.snap();h.move(1,2000,1800);const later=h.snap();h.up(1);
 log('load-active',{loaded,later});A.equal(loaded.listeners,0);A.deepEqual(later,loaded);
});
test('R114_POSITIVE ordinary owner movement and release update only its node',()=>{
 const h=harness(),initial=h.snap();h.down();h.move(1,125,115);const moved=h.snap();h.up(1);const released=h.snap();h.move(2,400,350,0);const later=h.snap();
 log('ordinary',{initial,moved,released,later});A.notEqual(xy(initial),xy(moved));A.deepEqual(initial.positions.slice(1),moved.positions.slice(1));A.deepEqual(moved.positions,released.positions);A.equal(released.listeners,0);A.deepEqual(later,released);A.deepEqual(later.applied,[]);
});
test('R114_POSITIVE idle reset and replacement restore baseline layout without graph edits',()=>{
 const h=harness(),initial=h.snap();h.down();h.move(1,125,115);h.up(1);h.reset();const reset=h.snap();h.load();const loaded=h.snap();
 log('idle-reset-load',{initial,reset,loaded});A.deepEqual(reset,initial);A.equal(loaded.listeners,0);A.deepEqual(loaded.applied,[]);
});
