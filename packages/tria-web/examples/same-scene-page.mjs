import {WIDTH,HEIGHT,workload,populate,inspectPicture,checkTelemetry,referenceCounters,officialReferenceStats} from './same-scene.mjs';
const el=id=>document.getElementById(id),bench=new URLSearchParams(location.search).has('benchmark');
let renderer,engine,spec,reference,triaModule,threeModule,triaReady=false;
function show(route){for(const id of ['cpu','gpu','three'])el(id+'-panel').hidden=id!==route;}
async function prepareTria(side){let jsImportMs=0,wasmInitMs=0;const moduleReused=!!triaModule;if(!triaModule){let t=performance.now();triaModule=await import('../dist/gpu.js');jsImportMs=performance.now()-t;}if(!triaReady){const t=performance.now();await triaModule.initTria();wasmInitMs=performance.now()-t;triaReady=true;}spec=workload(side);engine?.dispose();engine=undefined;const t=performance.now();engine=new triaModule.TriaEngine(WIDTH,HEIGHT);populate(engine,spec);return {version:triaModule.version(),jsImportMs,wasmInitMs,moduleReused,wasmInitScope:'SDK init (fetch, compile and instantiate)',sceneBuildMs:performance.now()-t};}
async function openTria(){if(renderer)return {label:renderer.label,backend:renderer.backend,reused:true,rendererInitMs:0};const t=performance.now();renderer=await triaModule.GpuRenderer.create(el('gpu'),{backend:'webgpu',samples:1,shadowMapSize:0,autoRestore:false});if(renderer.backend!=='webgpu'||renderer.fallbackReason||renderer.state!=='ready')throw Error('requested WebGPU unavailable');return {label:renderer.label,backend:renderer.backend,reused:false,rendererInitMs:performance.now()-t};}
function renderTria(){const stats=renderer.render(engine);if(!stats||renderer.state!=='ready'||renderer.backend!=='webgpu')throw Error('WebGPU frame not drawn');checkTelemetry(spec,stats,true);return stats;}
function disposeReference(){if(!reference)return;for(const item of [reference.mesh,reference.geometry,reference.material,reference.renderer])item.dispose();reference=undefined;}
// Only the benchmark runner invokes these after verifying the selected archive.
// The official release import is observed and verified before scene setup.
async function importThree(lane='historical'){
  if(lane!=='historical'&&lane!=='official-release-r188')throw Error('unknown reference lane');
  const official=lane==='official-release-r188',t=performance.now(),moduleReused=!!threeModule;
  const three=threeModule??=await import(official?'/reference-release/three.webgpu.js':'/reference/three.webgpu.js');
  const jsImportMs=moduleReused?0:performance.now()-t,revision=String(three.REVISION);
  if(revision!==(official?'188':'188dev'))throw Error('unexpected Three.js revision '+revision);
  return {revision,jsImportMs,moduleReused,wasmInitMs:null,wasmInitScope:'not invoked for the JavaScript reference'};
}
async function prepareThree(side,lane='historical'){disposeReference();const imported=await importThree(lane),three=threeModule,fixture=workload(side);let t=performance.now();const geometry=new three.BufferGeometry();geometry.setAttribute('position',new three.Float32BufferAttribute(fixture.geometry.positions,3));geometry.setIndex(fixture.geometry.indices);const material=new three.MeshBasicMaterial({color:0xffffff}),mesh=new three.InstancedMesh(geometry,material,fixture.instances.length),object=new three.Object3D(),color=new three.Color();for(let i=0;i<fixture.instances.length;i++){const tile=fixture.instances[i];object.position.fromArray(tile.position);object.scale.fromArray(tile.scale);object.updateMatrix();mesh.setMatrixAt(i,object.matrix);color.setRGB(...fixture.palette[tile.material]);mesh.setColorAt(i,color);}const scene=new three.Scene();scene.add(mesh);const camera=new three.PerspectiveCamera(fixture.camera.fovY*180/Math.PI,WIDTH/HEIGHT,fixture.camera.near,fixture.camera.far);camera.position.fromArray(fixture.camera.eye);camera.up.fromArray(fixture.camera.up);camera.lookAt(...fixture.camera.target);const sceneBuildMs=performance.now()-t;t=performance.now();const gpu=new three.WebGPURenderer({canvas:el('three'),antialias:false,alpha:false});reference={geometry,material,mesh,scene,camera,renderer:gpu,fixture,lane};await gpu.init();if(!gpu.backend?.isWebGPUBackend)throw Error('Three.js did not obtain WebGPU (no fallback accepted)');gpu.setPixelRatio(1);gpu.setSize(WIDTH,HEIGHT,false);gpu.setClearColor(0,1);gpu.toneMapping=three.NoToneMapping;gpu.outputColorSpace=three.SRGBColorSpace;return {...imported,sceneBuildMs,rendererInitMs:performance.now()-t,backend:'webgpu'};}
function renderThree(){
  const {renderer:gpu,scene,camera,fixture,lane,mesh,geometry,material}=reference;
  if(!gpu.backend?.isWebGPUBackend)throw Error('not a WebGPU reference frame');
  if(lane==='official-release-r188'){
    if(scene.children.length!==1||scene.children[0]!==mesh||mesh.isInstancedMesh!==true||mesh.geometry!==geometry||mesh.material!==material)
      throw Error('official reference geometry identity changed');
    const actualGeometry={vertices:geometry.getAttribute('position')?.count,indices:geometry.index?.count};
    const outputColorTransform=gpu.needsFrameBufferTarget===true&&gpu.outputColorSpace===threeModule.SRGBColorSpace&&
      gpu.toneMapping===threeModule.NoToneMapping&&gpu.getRenderTarget()===null;
    const before=referenceCounters(gpu.info.render);
    gpu.render(scene,camera);
    return officialReferenceStats(fixture,actualGeometry,mesh.count,outputColorTransform,before,referenceCounters(gpu.info.render));
  }
  // Preserve the historical archive's distinct original counter contract.
  gpu.render(scene,camera);const {calls,triangles}=gpu.info.render;
  if(triangles!==fixture.submittedTriangles)throw Error('reference triangle count failed: '+JSON.stringify({calls,triangles}));
  return {drawCalls:calls,triangles,instances:fixture.instances.length};
}
function release(){disposeReference();renderer?.free();renderer=undefined;engine?.dispose();engine=undefined;}
async function displayScene(){el('run').disabled=true;el('side').disabled=true;el('status').textContent='Rendering the authored scene…';try{await prepareTria(Number(el('side').value));const pixels=engine.renderCpu(),visual=inspectPicture(spec,pixels);checkTelemetry(spec,engine.telemetry());el('cpu').getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(pixels),WIDTH,HEIGHT),0,0);el('cpu-meta').textContent=`${spec.instances.length.toLocaleString()} cubes · ${spec.submittedTriangles.toLocaleString()} triangles · ${(visual.coverage*100).toFixed(2)}% coverage · CPU controls passed`;el('cpu-panel').hidden=false;try{const info=await openTria(),stats=renderTria();el('gpu-meta').textContent=`${info.label} · ${stats.instances.toLocaleString()} instances · ${stats.triangles.toLocaleString()} triangles`;el('status').textContent='CPU image controls passed; WebGPU frame submitted. '+(spec.side===64?'4,096 is a stress workload: measured edge mismatches failed the strict CPU/WebGPU pairing. ':'')+'Benchmark command checks actual fenced pixels.';el('gpu-panel').hidden=false;}catch(error){el('gpu-panel').hidden=true;el('status').textContent='CPU controls passed. WebGPU NOT RUN / failed: '+error.message;}}catch(error){el('status').textContent='Scene failed: '+error.message;el('cpu-panel').hidden=true;el('gpu-panel').hidden=true;}finally{el('run').disabled=false;el('side').disabled=false;}}
if(bench){document.body.classList.add('benchmark');globalThis.sameSceneBenchmark={prepareTria,openTria,importThree,prepareThree,renderTria,renderThree,show,release};}else{el('run').addEventListener('click',displayScene);await displayScene();}addEventListener('pagehide',release,{once:true});
