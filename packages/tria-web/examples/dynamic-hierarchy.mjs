/** Original planar hierarchy workload and pure independent pixel-center oracle.
 * No SDK import, browser, reference engine, timing or renderer execution here.
 */
import {WIDTH,HEIGHT,CAMERA,PALETTE,srgbByte,comparePictures} from './same-scene.mjs';
const f32=Math.fround;
const SQRT_HALF=f32(Math.SQRT1_2);
const ROTATIONS=[[0,0,0,1],[0,0,SQRT_HALF,SQRT_HALF],[0,0,1,0],[0,0,SQRT_HALF,-SQRT_HALF]];
const CUT=f32(-.1);
const OUTLINE=[[-.5,-.5],[.5,-.5],[.5,CUT],[CUT,CUT],[CUT,.5],[-.5,.5]];
const POSITIONS=[-.5,-.5,0,CUT,-.5,0,CUT,.5,0,-.5,.5,0,CUT,-.5,0,.5,-.5,0,.5,CUT,0,CUT,CUT,0];
const INDICES=[0,1,2,0,2,3,4,5,6,4,6,7];
const GATE=Object.freeze({edgeBandPixels:.04,paletteTolerance:2});
export function hierarchyWorkload(side){
  if(side!==16&&side!==32)throw Error('dynamic hierarchy side must be 16 or 32');
  const cell=2/side,groupsPerAxis=side/4,groups=[],scale=f32(.8*cell);
  for(let gy=0;gy<groupsPerAxis;gy++)for(let gx=0;gx<groupsPerAxis;gx++){
    const group={name:'group-'+gx+'-'+gy,gx,gy,center:[f32(-1+(gx+.5)*4*cell),f32(1-(gy+.5)*4*cell),0],leaves:[]};
    for(let ly=0;ly<4;ly++)for(let lx=0;lx<4;lx++){
      group.leaves.push({name:'glyph-'+gx+'-'+gy+'-'+lx+'-'+ly,lx,ly,center:[f32((lx-1.5)*cell),f32((1.5-ly)*cell),0],
        scale,material:(gx+2*gy+ly+2*lx)%PALETTE.length});
    }
    groups.push(group);
  }
  return {schema:1,side,width:WIDTH,height:HEIGHT,camera:CAMERA,clear:[0,0,0,1],palette:PALETTE,
    geometry:{positions:POSITIONS,indices:INDICES},groups,cell,groupsPerAxis,submittedTriangles:side*side*4,
    settings:{opaque:true,unlit:true,samples:1,shadows:false,postEffects:false,toneMap:'linear'},gate:GATE};
}
function phaseCheck(phase){if(!Number.isInteger(phase)||phase<0||phase>3)throw Error('expected one of four authored phases');}
export function groupPose(spec,group,phase){
  phaseCheck(phase);const k=(phase+group.gx+2*group.gy)%4;
  return {quarterTurn:k,position:[f32(group.center[0]+(phase%2===0?-1:1)*spec.cell/16),group.center[1],0],
    rotation:ROTATIONS[k].slice(),scale:[1,1,1]};
}
export function phaseTransforms(spec,phase){
  phaseCheck(phase);const out=new Float32Array(spec.groups.length*10);
  spec.groups.forEach((g,i)=>{const p=groupPose(spec,g,phase);out.set([...p.position,...p.rotation,...p.scale],10*i);});
  return out;
}
// Deliberately analytic integer quarter turns rather than borrowing either
// engine's quaternion/matrix code.
function rotate(k,x,y){
  if(k===0)return [x,y];if(k===1)return [-y,x];if(k===2)return [-x,-y];return [y,-x];
}
export function leafWorldMatrix(spec,group,leaf,phase){
  const p=groupPose(spec,group,phase),s=leaf.scale,[x,y]=rotate(p.quarterTurn,...leaf.center);
  const [xx,xy]=rotate(p.quarterTurn,s,0),[yx,yy]=rotate(p.quarterTurn,0,s);
  return [xx||0,xy||0,0,0,yx||0,yy||0,0,0,0,0,s,0,p.position[0]+x,p.position[1]+y,0,1];
}
function worldToPixel(spec,x,y){
  const pixelsPerUnit=spec.height/(2*spec.camera.eye[2]*Math.tan(spec.camera.fovY/2));
  return [spec.width*.5+x*pixelsPerUnit,spec.height*.5-y*pixelsPerUnit,pixelsPerUnit];
}
function inside(x,y){
  return x>=-.5&&x<.5&&y>=-.5&&y<.5&&(x<CUT||y<CUT);
}
function segmentDistance(x,y,a,b){
  const dx=b[0]-a[0],dy=b[1]-a[1];
  const t=Math.max(0,Math.min(1,((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy)));
  return Math.hypot(x-a[0]-t*dx,y-a[1]-t*dy);
}
function nearBoundary(x,y,limit){
  for(let i=0;i<OUTLINE.length;i++)if(segmentDistance(x,y,OUTLINE[i],OUTLINE[(i+1)%OUTLINE.length])<=limit)return true;
  return false;
}
export function analyticHierarchy(spec,phase){
  phaseCheck(phase);
  const classes=new Uint8Array(spec.width*spec.height),allowed=new Uint8Array(classes.length).fill(1),claimed=new Uint8Array(classes.length);
  const palette=spec.palette.map(rgb=>rgb.map(srgbByte)),paletteCounts=palette.map(()=>0);
  const band=spec.gate.edgeBandPixels;
  for(const group of spec.groups){
    const pose=groupPose(spec,group,phase),inverse=(4-pose.quarterTurn)%4;
    for(const leaf of group.leaves){
      const world=leafWorldMatrix(spec,group,leaf,phase),[cx,cy,ppu]=worldToPixel(spec,world[12],world[13]),extent=leaf.scale*ppu,half=extent*.5;
      for(let y=Math.max(0,Math.floor(cy-half-band));y<Math.min(spec.height,Math.ceil(cy+half+band));y++)
        for(let x=Math.max(0,Math.floor(cx-half-band));x<Math.min(spec.width,Math.ceil(cx+half+band));x++){
          const [lx,ly]=rotate(inverse,(x+.5-cx)/extent,-(y+.5-cy)/extent),filled=inside(lx,ly),edge=nearBoundary(lx,ly,band/extent);
          if(!filled&&!edge)continue;
          const i=y*spec.width+x,c=leaf.material+1;
          // A distinct authored glyph must never touch either this glyph's
          // ideal pixel or its tiny edge-uncertainty band.
          if(claimed[i])throw Error('analytic glyph/edge overlap');
          claimed[i]=1;
          if(filled){classes[i]=c;paletteCounts[c-1]++;}
          allowed[i]=(1<<c)|(edge?1:0);
        }
    }
  }
  const foreground=paletteCounts.reduce((a,b)=>a+b,0),edgePixels=allowed.reduce((n,b)=>n+Number(!!(b&(b-1))),0);
  if(foreground<=0||edgePixels>=foreground*.08)throw Error('vacuous or overly broad analytic boundary');
  return {side:spec.side,phase,width:spec.width,height:spec.height,classes,allowed,palette,paletteCounts,foreground,edgePixels};
}
export function oracleRgba(oracle){
  const out=new Uint8Array(oracle.classes.length*4);
  for(let i=0;i<oracle.classes.length;i++){
    const c=oracle.classes[i];if(c)out.set(oracle.palette[c-1],i*4);out[i*4+3]=255;
  }
  return out;
}
export function hierarchyProbes(spec,phase,oracle=analyticHierarchy(spec,phase)){
  const g=spec.groupsPerAxis;
  const groups=[spec.groups[0],spec.groups[g-1],spec.groups[(g-1)*g],spec.groups[(g/2)*g+g/2]];
  const leaves=[0,3,12,15],probes=[];
  for(let j=0;j<groups.length;j++){
    const group=groups[j],leaf=group.leaves[leaves[j]],pose=groupPose(spec,group,phase),world=leafWorldMatrix(spec,group,leaf,phase);
    for(const [kind,lx,ly] of [['vertical',-.3,.3],['horizontal',.3,-.3],['notch',.3,.3]]){
      const [rx,ry]=rotate(pose.quarterTurn,lx*leaf.scale,ly*leaf.scale),[px,py]=worldToPixel(spec,world[12]+rx,world[13]+ry);
      const x=Math.floor(px),y=Math.floor(py),i=y*spec.width+x,c=kind==='notch'?0:leaf.material+1;
      if(oracle.classes[i]!==c||oracle.allowed[i]!==(1<<c))throw Error('analytic probe falls on wrong class or boundary');
      probes.push({node:leaf.name,kind,x,y,expectedClass:c,rgb:c?oracle.palette[c-1]:[0,0,0]});
    }
  }
  return probes;
}
function classify(p,off,palette,tolerance){
  const r=p[off],g=p[off+1],b=p[off+2];
  if(p[off+3]!==255)return -1;
  if(r===0&&g===0&&b===0)return 0;
  let found=-1;
  for(let i=0;i<palette.length;i++){
    const q=palette[i];if(Math.max(Math.abs(r-q[0]),Math.abs(g-q[1]),Math.abs(b-q[2]))<=tolerance){
      if(found!==-1)return -1;found=i+1;
    }
  }
  return found;
}
export function inspectHierarchyPicture(spec,phase,rgba,oracle=analyticHierarchy(spec,phase)){
  if(oracle.side!==spec.side||oracle.phase!==phase||rgba.length!==spec.width*spec.height*4)throw Error('incorrect analytic phase or RGBA size');
  let actualForeground=0,boundaryDifferences=0;
  const classes=oracle.palette.map(()=>0);
  for(let i=0;i<oracle.classes.length;i++){
    const c=classify(rgba,i*4,oracle.palette,spec.gate.paletteTolerance);
    if(c<0||!(oracle.allowed[i]&(1<<c)))throw Error('analytic hierarchy pixel failed: '+JSON.stringify({phase,x:i%spec.width,y:Math.floor(i/spec.width),actual:c,ideal:oracle.classes[i],allowed:oracle.allowed[i]}));
    if(c>0){actualForeground++;classes[c-1]++;}
    if(c!==oracle.classes[i])boundaryDifferences++;
  }
  const probes=hierarchyProbes(spec,phase,oracle).map(p=>({...p,actual:Array.from(rgba.subarray(4*(p.y*spec.width+p.x),4*(p.y*spec.width+p.x)+4))}));
  // Preserve the earlier strict same-scene mask/RGB contract as a second
  // independent check; no broad acceptance from an edge allowance alone.
  const pairedOracle=comparePictures(oracleRgba(oracle),rgba);
  return {phase,actualForeground,paletteCounts:classes,idealForeground:oracle.foreground,edgePixels:oracle.edgePixels,boundaryDifferences,pairedOracle,probes};
}
