/** Real public Tria hierarchy fixture adapter, shared by Node CPU and browser GPU. */
import {groupPose,phaseTransforms} from './dynamic-hierarchy.mjs';
import {assertHierarchyState} from './dynamic-hierarchy-state.mjs';
export function buildTriaHierarchy(engine,spec,route){
  engine.camera.lookAt(spec.camera);engine.setClearColor(spec.clear);
  engine.postProcess.setCinematic(false).set({toneMap:'linear',exposure:1});engine.setTime(0);
  const mesh=engine.geometries.create(spec.geometry);
  const materials=spec.palette.map(rgb=>engine.materials.create({baseColor:[...rgb,1],unlit:true}));
  const groups=spec.groups.map(g=>{
    const p=groupPose(spec,g,0),id=engine.scene.addGroup(g.name,{position:p.position,rotation:p.rotation,scale:p.scale});
    const leaves=g.leaves.map(l=>engine.scene.addMesh(l.name,mesh,materials[l.material],{parent:id,position:l.center,scale:[l.scale,l.scale,l.scale]}));
    return {id,leaves};
  });
  return {route,spec,engine,mesh,materials,groups,ids:Uint32Array.from(groups.map(g=>g.id)),tables:[0,1,2,3].map(p=>phaseTransforms(spec,p)),phase:0};
}
export function updateTriaHierarchy(ctx,phase){
  if(phase!==(ctx.phase+1)%4)throw Error('Tria unexpected requested phase transition');
  const count=ctx.engine.scene.updateTransformsBatch(ctx.ids,ctx.tables[phase]);
  if(count!==ctx.groups.length)throw Error('Tria native packed update did not update every parent');
  ctx.phase=phase;return count;
}
export function readTriaHierarchy(ctx){
  const {engine,spec,mesh,materials,groups,route,phase}=ctx,scene=engine.scene,info=engine.geometries.info(mesh);
  const name=id=>scene.getName(id);
  const state={route,phase,nodeCount:scene.ids().length,rootNames:scene.children().map(name),geometry:{vertices:info.vertices,indices:info.indices},groups:groups.map(g=>{
    const p=scene.getTransform(g.id),parent=scene.getParent(g.id),actualName=name(g.id);
    if(!scene.isVisible(g.id)||scene.getMaterials(g.id).length!==0)throw Error('Tria actual group identity/visibility changed');
    return {name:actualName,parent:parent===null?null:name(parent),position:Array.from(p.position),rotation:Array.from(p.rotation),scale:Array.from(p.scale),
      world:Array.from(scene.worldMatrix(g.id)),children:scene.children(g.id).map(name),leaves:g.leaves.map(id=>{
        const local=scene.getTransform(id),parent=scene.getParent(id),m=scene.getMaterials(id);
        if(!scene.isVisible(id)||m.length!==1||scene.children(id).length!==0)throw Error('Tria leaf identity/visibility changed');
        return {name:name(id),parent:parent===null?null:name(parent),local:{position:Array.from(local.position),rotation:Array.from(local.rotation),scale:Array.from(local.scale)},
          world:Array.from(scene.worldMatrix(id)),material:materials.indexOf(m[0])};
      })};
  })};
  assertHierarchyState(spec,phase,state);return state;
}
export function checkTriaFrame(ctx,oldFrame){
  const t=ctx.engine.telemetry(),n=ctx.spec.side**2;
  if(t.frame_count!==oldFrame+1||t.width!==ctx.spec.width||t.height!==ctx.spec.height||t.nodes!==n+ctx.groups.length||t.draws!==n||t.triangles!==4*n||
    t.physics_bodies!==0||t.active_particles!==0||t.splats!==0||t.shaders!==0)throw Error('Tria actual native frame/scene telemetry changed');
  return t;
}
