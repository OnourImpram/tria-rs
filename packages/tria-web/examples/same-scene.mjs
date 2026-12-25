/** Same authored geometry and display settings, not an engine ranking. */
export const WIDTH=800, HEIGHT=600, SIDES=[16,32,64];
export const CAMERA=Object.freeze({eye:[0,0,3],target:[0,0,0],up:[0,1,0],fovY:Math.fround(Math.PI/3),near:Math.fround(.1),far:10});
export const PALETTE=[[.12,.42,.92],[.92,.34,.12],[.12,.7,.48],[.78,.68,.95]].map(rgb=>rgb.map(Math.fround));
const VERTICES=[-.5,-.5,-.5,.5,-.5,-.5,.5,.5,-.5,-.5,.5,-.5,-.5,-.5,.5,.5,-.5,.5,.5,.5,.5,-.5,.5,.5];
const INDICES=[4,5,6,4,6,7,0,3,2,0,2,1,0,4,7,0,7,3,1,2,6,1,6,5,3,7,6,3,6,2,0,1,5,0,5,4];
export const VISUAL_CONTRACT=Object.freeze({coverageMin:.08,coverageMax:.25,paletteChannelTolerance:2,maskIouMin:.97,unionRgbMaeMax:5});
export function workload(side=16){
  if(!SIDES.includes(side))throw Error(`side must be one of ${SIDES.join(', ')}`);
  const cell=2/side,size=Math.fround(cell*.72),instances=[];
  for(let row=0;row<side;row++)for(let col=0;col<side;col++){
    instances.push({name:`tile-${row}-${col}`,position:[Math.fround(-1+(col+.5)*cell),Math.fround(1-(row+.5)*cell),Math.fround(((row+col)%3-1)*cell*.08)],scale:[size,size,size],material:(row+2*col)%PALETTE.length});
  }
  return {schema:1,side,width:WIDTH,height:HEIGHT,camera:CAMERA,clear:[0,0,0,1],geometry:{positions:VERTICES,indices:INDICES},palette:PALETTE,instances,submittedTriangles:12*instances.length,settings:{opaque:true,unlit:true,samples:1,shadows:false,postEffects:false,toneMap:'linear'}};
}
export function populate(engine,spec){
  engine.camera.lookAt(spec.camera);engine.setClearColor(spec.clear);
  engine.postProcess.setCinematic(false).set({toneMap:'linear',exposure:1});engine.setTime(0);
  const mesh=engine.geometries.create(spec.geometry),materials=spec.palette.map(rgb=>engine.materials.create({baseColor:[...rgb,1],unlit:true}));
  for(const tile of spec.instances)engine.scene.addMesh(tile.name,mesh,materials[tile.material],{position:tile.position,scale:tile.scale});
  const info=engine.geometries.info(mesh);if(info.vertices!==8||info.indices!==36)throw Error('unexpected topology');
  return engine;
}
export function srgbByte(linear){return Math.round(255*(linear<=.0031308?12.92*linear:1.055*linear**(1/2.4)-.055));}
export function probes(spec){
  const n=spec.side,selected=[[0,0],[0,n-1],[n-1,0],[n-1,n-1],[n/2,n/2],[n/2-1,n/2],[n/2,n/2-1]],tangent=Math.tan(spec.camera.fovY/2);
  return selected.map(([row,col])=>{const tile=spec.instances[row*n+col],[x,y,z]=tile.position,w=spec.camera.eye[2]-z-tile.scale[2]/2;
    return {name:tile.name,x:Math.floor((.5+.5*x/(w*tangent*(spec.width/spec.height)))*spec.width),y:Math.floor((.5-.5*y/(w*tangent))*spec.height),rgb:spec.palette[tile.material].map(srgbByte)};});
}
const nonblack=(p,i)=>p[i]!==0||p[i+1]!==0||p[i+2]!==0;
const rgbError=(p,i,rgb)=>Math.max(...rgb.map((v,k)=>Math.abs(p[i+k]-v)));
export function inspectPicture(spec,rgba){
  if(rgba.length!==spec.width*spec.height*4)throw Error('wrong RGBA byte count');
  const palette=spec.palette.map(rgb=>rgb.map(srgbByte)),counts=palette.map(()=>0);let foreground=0,other=0,nonOpaque=0;
  for(let i=0;i<rgba.length;i+=4){if(rgba[i+3]!==255)nonOpaque++;if(!nonblack(rgba,i))continue;foreground++;const match=palette.findIndex(rgb=>rgbError(rgba,i,rgb)<=VISUAL_CONTRACT.paletteChannelTolerance);if(match<0)other++;else counts[match]++;}
  const coverage=foreground/(spec.width*spec.height),sampled=probes(spec).map(p=>{const i=4*(p.y*spec.width+p.x);return {...p,actual:Array.from(rgba.subarray(i,i+4)),maxError:rgbError(rgba,i,p.rgb)};});
  const result={foreground,coverage,paletteCounts:counts,otherColorPixels:other,nonOpaque,samples:sampled};
  if(coverage<VISUAL_CONTRACT.coverageMin||coverage>VISUAL_CONTRACT.coverageMax||counts.some(n=>n<foreground*.1)||other!==0||nonOpaque!==0||sampled.some(p=>p.maxError>VISUAL_CONTRACT.paletteChannelTolerance||p.actual[3]!==255))throw Error('visual fixture control failed: '+JSON.stringify(result));
  return result;
}
export function comparePictures(a,b){
  if(a.length!==b.length||a.length%4!==0)throw Error('RGBA sizes disagree');let union=0,intersection=0,delta=0;
  for(let i=0;i<a.length;i+=4){const x=nonblack(a,i),y=nonblack(b,i);if(x||y){union++;if(x&&y)intersection++;for(let k=0;k<3;k++)delta+=Math.abs(a[i+k]-b[i+k]);}}
  if(!union)throw Error('both frames blank');const result={union,intersection,maskIou:intersection/union,unionRgbMae:delta/(3*union)};
  if(result.maskIou<VISUAL_CONTRACT.maskIouMin||result.unionRgbMae>VISUAL_CONTRACT.unionRgbMaeMax)throw Error('paired visual contract failed: '+JSON.stringify(result));return result;
}
export function checkTelemetry(spec,stats,gpu=false){const count=spec.instances.length;if((gpu?stats.instances:stats.draws)!==count||stats.triangles!==spec.submittedTriangles||(!gpu&&stats.nodes!==count)||(gpu&&(stats.shadowDrawCalls!==0||stats.residentMeshes!==1)))throw Error('same-scene count contract failed: '+JSON.stringify(stats));}

// Only the exact official r188 comparator uses this counter contract. Its
// required linear-to-sRGB presentation is an additional fullscreen triangle,
// not an authored scene primitive. The renderer's calls counter is cumulative;
// frame counters may also already contain work. Always compare synchronous
// before/after counters without resetting or disabling any native rendering.
const REFERENCE_COUNTERS=['calls','frameCalls','drawCalls','triangles','points','lines'];
export function referenceCounters(render){return Object.fromEntries(REFERENCE_COUNTERS.map(key=>[key,render[key]]));}
export function officialReferenceStats(spec,geometry,instances,outputColorTransform,before,after){
  const sceneTriangles=spec.submittedTriangles;
  if(geometry?.vertices!==8||geometry?.indices!==36||geometry.vertices!==spec.geometry.positions.length/3||
     geometry.indices!==spec.geometry.indices.length||instances!==spec.instances.length||sceneTriangles!==instances*12||outputColorTransform!==true)
    throw Error('official reference geometry/output contract failed: '+JSON.stringify({geometry,instances,sceneTriangles,outputColorTransform}));
  const delta=Object.fromEntries(REFERENCE_COUNTERS.map(key=>[key,after?.[key]-before?.[key]]));
  const required={calls:2,frameCalls:2,drawCalls:2,triangles:sceneTriangles+1,points:0,lines:0};
  if(REFERENCE_COUNTERS.some(key=>!Number.isSafeInteger(before?.[key])||before[key]<0||!Number.isSafeInteger(after?.[key])||delta[key]!==required[key]))
    throw Error('official reference counters failed: '+JSON.stringify({before,after,delta,required}));
  return {instances,triangles:sceneTriangles,drawCalls:delta.drawCalls,sceneDrawCalls:1,outputDrawCalls:1,
    outputTriangles:1,totalTriangles:delta.triangles,geometry,outputColorTransform,referenceCounters:{before,after,delta}};
}

// Independent untimed browser-native draw receipt. The actual indexed and
// non-indexed draw arguments and pipeline identity must prove the split; an
// arithmetic subtraction from Three.js's own counter alone is insufficient.
export function inspectOfficialReferenceDraws(spec,stats,evidence,deviceId){
  const n=spec.instances.length,scene=spec.submittedTriangles;
  const common={topology:'triangle-list',samples:1,deviceId};
  const expected=[{method:'drawIndexed',count:36,instances:n,first:0,baseVertex:0,firstInstance:0,...common},
    {method:'draw',count:3,instances:1,first:0,firstInstance:0,...common}];
  const exact=(a,b)=>a&&Object.keys(a).length===Object.keys(b).length&&Object.entries(b).every(([key,value])=>a[key]===value);
  if(!Number.isSafeInteger(deviceId)||deviceId<=0||evidence?.unknown!==0||evidence?.draws?.length!==2||
     !expected.every((row,i)=>exact(evidence.draws[i],row))||stats?.instances!==n||stats?.triangles!==scene||
     stats?.totalTriangles!==scene+1||stats?.outputTriangles!==1||stats?.drawCalls!==2||stats?.sceneDrawCalls!==1||stats?.outputDrawCalls!==1)
    throw Error('official reference native draws failed: '+JSON.stringify({expected,evidence,stats}));
  return {sceneTriangles:scene,outputTriangles:1,totalTriangles:scene+1,sceneDrawCalls:1,outputDrawCalls:1};
}
