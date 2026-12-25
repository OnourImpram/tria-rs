/** Actual browser route, no RAF render loop; only runner-requested updates/frames. */
import {WIDTH,HEIGHT,referenceCounters} from './same-scene.mjs';
import {hierarchyWorkload,groupPose,phaseTransforms} from './dynamic-hierarchy.mjs';
import {assertHierarchyState,assertHierarchyCounters,prepareReferenceContext} from './dynamic-hierarchy-state.mjs';
import {buildTriaHierarchy,updateTriaHierarchy,readTriaHierarchy,checkTriaFrame} from './dynamic-hierarchy-tria.mjs';
const el=id=>document.getElementById(id);
let triaModule,tria,renderer,three,reference,spec;
function show(route){for(const id of ['gpu','three'])el(id).hidden=id!==route;}
async function prepareTria(side){
  let t=performance.now();triaModule=await import('../dist/gpu.js');const jsImportMs=performance.now()-t;
  t=performance.now();await triaModule.initTria();const wasmInitMs=performance.now()-t;
  spec=hierarchyWorkload(side);t=performance.now();tria=buildTriaHierarchy(new triaModule.TriaEngine(WIDTH,HEIGHT),spec,'gpu');
  return {version:triaModule.version(),jsImportMs,wasmInitMs,sceneBuildMs:performance.now()-t};
}
async function openTria(){
  const t=performance.now();
  renderer=await triaModule.GpuRenderer.create(el('gpu'),{backend:'webgpu',samples:1,shadowMapSize:0,autoRestore:false});
  if(renderer.backend!=='webgpu'||renderer.fallbackReason||renderer.state!=='ready')throw Error('requested actual Tria WebGPU unavailable');
  return {label:renderer.label,backend:renderer.backend,rendererInitMs:performance.now()-t};
}
async function importThree(){
  const t=performance.now();three=await import('/reference-release/three.webgpu.js');
  const revision=String(three.REVISION);if(revision!=='188')throw Error('unexpected official runtime revision');
  return {revision,jsImportMs:performance.now()-t,wasmInitMs:null};
}
async function prepareThree(){
  let t=performance.now();
  const geometry=new three.BufferGeometry();geometry.setAttribute('position',new three.Float32BufferAttribute(spec.geometry.positions,3));geometry.setIndex(spec.geometry.indices);
  const material=new three.MeshBasicMaterial({color:0xffffff}),scene=new three.Scene(),scratch=new three.Object3D(),color=new three.Color();
  const groups=spec.groups.map(g=>{
    const group=new three.Group();group.name=g.name;
    const pose=groupPose(spec,g,0);group.position.fromArray(pose.position);group.quaternion.fromArray(pose.rotation);group.scale.fromArray(pose.scale);
    const mesh=new three.InstancedMesh(geometry,material,16);mesh.name=g.name+'/local-instances';
    g.leaves.forEach((l,i)=>{
      scratch.position.fromArray(l.center);scratch.quaternion.identity();scratch.scale.setScalar(l.scale);scratch.updateMatrix();
      mesh.setMatrixAt(i,scratch.matrix);color.setRGB(...spec.palette[l.material]);mesh.setColorAt(i,color);
    });
    mesh.instanceMatrix.needsUpdate=true;mesh.instanceColor.needsUpdate=true;
    group.add(mesh);scene.add(group);return {group,mesh};
  });
  const camera=new three.PerspectiveCamera(spec.camera.fovY*180/Math.PI,WIDTH/HEIGHT,spec.camera.near,spec.camera.far);
  camera.position.fromArray(spec.camera.eye);camera.up.fromArray(spec.camera.up);camera.lookAt(...spec.camera.target);
  const sceneBuildMs=performance.now()-t;t=performance.now();
  const gpu=new three.WebGPURenderer({canvas:el('three'),antialias:false,alpha:false});
  reference={geometry,material,groups,scene,camera,renderer:gpu,phase:0,tables:[0,1,2,3].map(p=>phaseTransforms(spec,p))};
  await gpu.init();
  if(!gpu.backend?.isWebGPUBackend)throw Error('official reference did not obtain actual WebGPU');
  gpu.setPixelRatio(1);gpu.setSize(WIDTH,HEIGHT,false);gpu.setClearColor(0,1);gpu.toneMapping=three.NoToneMapping;gpu.outputColorSpace=three.SRGBColorSpace;
  const canvasFormat=prepareReferenceContext(gpu,el('three'));
  return {sceneBuildMs,rendererInitMs:performance.now()-t,backend:'webgpu',canvasFormat};
}
function readThree(){
  const r=reference,geometry=r.geometry;
  const actualPosition=geometry.getAttribute('position'),actualIndex=geometry.index;
  if(actualPosition.count!==8||actualIndex.count!==12||
    !Array.from(actualPosition.array).every((v,i)=>v===Math.fround(spec.geometry.positions[i]))||
    !Array.from(actualIndex.array).every((v,i)=>v===spec.geometry.indices[i]))throw Error('official actual geometry changed');
  if(r.scene.children.length!==r.groups.length||r.scene.children.some((g,i)=>g!==r.groups[i].group))throw Error('official actual root inventory changed');
  const local=new three.Matrix4(),world=new three.Matrix4(),color=new three.Color();
  const state={route:'three',phase:r.phase,nodeCount:r.scene.children.length+r.groups.reduce((n,g)=>n+g.group.children.length,0),
    rootNames:r.scene.children.map(g=>g.name),geometry:{vertices:actualPosition.count,indices:actualIndex.count},groups:r.groups.map(({group,mesh},i)=>{
      if(group.parent!==r.scene||group.children.length!==1||group.children[0]!==mesh||mesh.parent!==group||!mesh.isInstancedMesh||
        mesh.count!==16||mesh.geometry!==r.geometry||mesh.material!==r.material||!group.visible||!mesh.visible||!group.matrixAutoUpdate)
        throw Error('official actual parent/instance ownership or visibility changed');
      const children=Array.from({length:mesh.count},(_,j)=>spec.groups[i].leaves[j].name);
      return {name:group.name,parent:group.parent===r.scene?null:group.parent?.name,
        position:group.position.toArray(),rotation:group.quaternion.toArray(),scale:group.scale.toArray(),world:group.matrixWorld.toArray(),children,
        leaves:children.map((name,j)=>{mesh.getMatrixAt(j,local);mesh.getColorAt(j,color);world.multiplyMatrices(mesh.matrixWorld,local);
          return {name,parent:mesh.parent.name,local:local.toArray(),world:world.toArray(),color:color.toArray()};})};
    })};
  assertHierarchyState(spec,r.phase,state);return state;
}
function update(route,phase){
  if(route==='gpu')return updateTriaHierarchy(tria,phase);
  const r=reference;if(phase!==(r.phase+1)%4)throw Error('official unexpected requested phase transition');
  const table=r.tables[phase];let count=0;
  for(let i=0;i<r.groups.length;i++){
    const g=r.groups[i].group,at=i*10;
    g.position.fromArray(table,at);g.quaternion.fromArray(table,at+3);g.scale.fromArray(table,at+7);count++;
  }
  r.phase=phase;return count;
}
function frameToken(route){return route==='gpu'?tria.engine.telemetry().frame_count:reference.renderer.info.render.calls;}
function state(route){return route==='gpu'?readTriaHierarchy(tria):readThree();}
function render(route){
  if(route==='gpu'){
    const stats=renderer.render(tria.engine);
    if(!stats||renderer.state!=='ready'||renderer.backend!=='webgpu')throw Error('Tria actual frame not drawn');
    return stats;
  }
  const {renderer:gpu,scene,camera,groups}=reference,n=spec.side**2,g=groups.length;
  if(!gpu.backend?.isWebGPUBackend||gpu.needsFrameBufferTarget!==true||gpu.outputColorSpace!==three.SRGBColorSpace||gpu.toneMapping!==three.NoToneMapping||gpu.getRenderTarget()!==null)
    throw Error('official WebGPU/output transform contract changed');
  const before=referenceCounters(gpu.info.render);gpu.render(scene,camera);const after=referenceCounters(gpu.info.render);
  const delta=Object.fromEntries(Object.keys(before).map(k=>[k,after[k]-before[k]]));
  return {instances:n,triangles:4*n,drawCalls:delta.drawCalls,sceneDrawCalls:g,outputDrawCalls:1,totalTriangles:delta.triangles,outputTriangles:1,
    referenceCounters:{before,after,delta}};
}
function checkFrame(route,old,stats){
  assertHierarchyCounters(spec,route,stats);
  if(route==='gpu')return {token:checkTriaFrame(tria,old).frame_count};
  const token=frameToken(route);
  if(token!==old+2)throw Error('official actual cumulative render call token did not advance');
  return {token};
}
function release(){
  if(reference){
    for(const {mesh} of reference.groups)mesh.dispose();
    reference.geometry.dispose();reference.material.dispose();reference.renderer.dispose();reference=undefined;
  }
  renderer?.free();renderer=undefined;tria?.engine.dispose();tria=undefined;
}
globalThis.dynamicBenchmark={prepareTria,openTria,importThree,prepareThree,show,update,frameToken,state,render,checkFrame,release};
addEventListener('pagehide',release,{once:true});
