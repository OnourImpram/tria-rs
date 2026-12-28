/** Pure independent hierarchy, authored counts and timing-state acceptance. */
import {groupPose,leafWorldMatrix} from './dynamic-hierarchy.mjs';
const TOL=2e-6;
const fail=(why,detail)=>{throw Error('dynamic hierarchy '+why+': '+JSON.stringify(detail));};
const vector=(actual,expected)=>Array.isArray(actual)&&actual.length===expected.length&&actual.every((x,i)=>Number.isFinite(x)&&Math.abs(x-expected[i])<=TOL);
const names=(actual,expected)=>Array.isArray(actual)&&actual.length===expected.length&&new Set(actual).size===expected.length&&expected.every(n=>actual.includes(n));
export const dynamicCycle=()=>[1,2,3,0];
// r188's public getContext() performs the backend's lazy native configure.
// Complete that setup before observing the first phase, not by drawing it twice.
export function prepareReferenceContext(renderer,canvas){
  const context=renderer.getContext(),actual=canvas.getContext('webgpu'),configuration=context?.getConfiguration?.();
  if(!renderer.backend?.isWebGPUBackend||!renderer.backend.device||!context||context!==actual||
    configuration?.device!==renderer.backend.device||!['rgba8unorm','bgra8unorm','rgba8unorm-srgb','bgra8unorm-srgb'].includes(configuration?.format))
    throw Error('actual reference canvas configuration is missing or mismatched');
  return configuration.format;
}
export function groupWorldMatrix(spec,g,phase){
  const p=groupPose(spec,g,phase), k=p.quarterTurn;
  const [xx,xy,yx,yy]=[[1,0,0,1],[0,1,-1,0],[-1,0,0,-1],[0,-1,1,0]][k];
  return [xx,xy,0,0,yx,yy,0,0,0,0,1,0,...p.position,1];
}
export function leafLocalMatrix(l){
  const s=l.scale;return [s,0,0,0,0,s,0,0,0,0,s,0,...l.center,1];
}
function quaternion(actual,expected){return vector(actual,expected)||vector(actual,expected.map(x=>-x));}
export function assertHierarchyState(spec,phase,state){
  const route=state?.route,n=spec.side**2,g=spec.groups.length;
  if(!['gpu','three','cpu'].includes(route)||state.phase!==phase||state.nodeCount!==(route==='three'?2*g:n+g)||state.geometry?.vertices!==8||state.geometry.indices!==12||
    !names(state.rootNames,spec.groups.map(x=>x.name))||state.groups?.length!==g)fail('inventory',{route,phase});
  const groupNames=new Set();
  for(let i=0;i<g;i++){
    const expected=spec.groups[i],actual=state.groups[i],pose=groupPose(spec,expected,phase);
    if(actual?.name!==expected.name||groupNames.has(actual.name)||actual.parent!==null||
      !vector(actual.position,pose.position)||!quaternion(actual.rotation,pose.rotation)||!vector(actual.scale,pose.scale)||
      !vector(actual.world,groupWorldMatrix(spec,expected,phase))||!names(actual.children,expected.leaves.map(x=>x.name))||actual.leaves?.length!==16)
      fail('parent state',{phase,group:expected.name,actual:actual?.name});
    groupNames.add(actual.name);
    for(let j=0;j<16;j++){
      const e=expected.leaves[j],a=actual.leaves[j];
      const localOk=route==='three'?vector(a?.local,leafLocalMatrix(e)):
        vector(a?.local?.position,e.center)&&quaternion(a?.local?.rotation,[0,0,0,1])&&vector(a?.local?.scale,[e.scale,e.scale,e.scale]);
      if(a?.name!==e.name||a.parent!==expected.name||!localOk||!vector(a.world,leafWorldMatrix(spec,expected,e,phase))||
        (route==='three'?!vector(a.color,spec.palette[e.material]):a.material!==e.material))
        fail('leaf state',{phase,leaf:e.name,actual:a?.name});
    }
  }
}
export function assertHierarchyCounters(spec,route,stats){
  const n=spec.side**2,g=spec.groups.length;
  if(route==='gpu'){
    if(stats?.instances!==n||stats.triangles!==4*n||stats.drawCalls!==1||stats.shadowDrawCalls!==0||stats.residentMeshes!==1||stats.residentTextures!==0)
      fail('Tria draw telemetry',stats);
  }else if(route==='three'){
    const required={calls:2,frameCalls:2,drawCalls:g+1,triangles:4*n+1,points:0,lines:0};
    const r=stats?.referenceCounters;
    if(stats?.instances!==n||stats.triangles!==4*n||stats.drawCalls!==g+1||stats.sceneDrawCalls!==g||stats.outputDrawCalls!==1||
      stats.totalTriangles!==4*n+1||stats.outputTriangles!==1||Object.entries(required).some(([k,x])=>
        !Number.isSafeInteger(r?.before?.[k])||r.before[k]<0||!Number.isSafeInteger(r?.after?.[k])||r.after[k]-r.before[k]!==x||r?.delta?.[k]!==x))fail('official native counter delta',stats);
  }else fail('invalid route',route);
}
export function assertHierarchyDraws(spec,route,stats,evidence,deviceId){
  assertHierarchyCounters(spec,route,stats);
  // Tria draws this scene to the canvas itself. The reference copies its picture there with one more draw.
  const n=spec.side**2,g=spec.groups.length,[sceneCount,outputCount]=route==='gpu'?[1,0]:[g,1];
  if(!Number.isSafeInteger(deviceId)||deviceId<=0||evidence?.unknown!==0||!Number.isSafeInteger(evidence?.calls)||
    (route==='gpu'?evidence.calls!==1:evidence.calls<2)||evidence.counts?.length!==1||evidence.counts[0]!==1||evidence.draws?.length!==sceneCount+outputCount)fail('native observed draw inventory',evidence);
  const common={first:0,firstInstance:0,topology:'triangle-list',samples:1,deviceId};
  const indexed={method:'drawIndexed',count:12,instances:route==='gpu'?n:16,baseVertex:0,...common};
  const output={method:'draw',count:3,instances:1,...common};
  const exact=(a,b)=>a&&Object.keys(a).length===Object.keys(b).length&&Object.entries(b).every(([k,v])=>a[k]===v);
  for(let i=0;i<sceneCount;i++)if(!exact(evidence.draws[i],indexed))fail('native indexed hierarchy draw',evidence.draws[i]);
  if(outputCount&&!exact(evidence.draws[sceneCount],output))fail('native fullscreen output draw',evidence.draws[sceneCount]);
  return {sceneDrawCalls:sceneCount,outputDrawCalls:outputCount,sceneTriangles:4*n,outputTriangles:outputCount};
}
export function assertFrameTiming(row){
  const [u,s,f,c,t]=['updateMs','submitMs','nativeFenceWaitMs','submitToFenceMs','updateToFenceMs'].map(k=>row?.[k]);
  if(![u,s,f,c,t].every(Number.isFinite)||u<0||s<0||f<0||c<=0||t<=0||c+1e-6<s+f||Math.abs(t-u-c)>1e-6)
    fail('frame timing accounting',row);
}
