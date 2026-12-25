#!/usr/bin/env node
// R40 exact public consumer declarations, no application/renderer execution.
const assert=require("node:assert/strict");
const {readFileSync,writeFileSync,mkdirSync,readdirSync,realpathSync}=require("node:fs");
const {resolve,basename}=require("node:path");
const {spawnSync}=require("node:child_process");
const {REFERENCE,digest,verifyPackage}=require("./r40-videoframe-package.cjs");
const MODES={bundler:{module:"ESNext",moduleResolution:"Bundler"},nodenext:{module:"NodeNext",moduleResolution:"NodeNext"}};
const header=[
  'import { TriaEngine as CpuEngine } from "@tria-rs/web";',
  'import { TriaEngine as AssetEngine } from "@tria-rs/web/gpu";',
  "declare const cpu: CpuEngine;",
  "declare const asset: AssetEngine;",
];
const sources={
  existing:[...header,"declare const video: HTMLVideoElement;","declare const offscreen: OffscreenCanvas;",
    "declare const bitmap: ImageBitmap;","declare const data: ImageData;","declare const ctx: CanvasRenderingContext2D;",
    "declare const frame: VideoFrame;","ctx.drawImage(frame, 0, 0);",
    ...["video","offscreen","bitmap","data"].flatMap(v=>["cpu","asset"].flatMap(e=>[e+".textures.create("+v+");",e+".textures.update(0, "+v+");"])),""].join("\n"),
  target:[...header,"declare const frame: VideoFrame;","declare const ctx: CanvasRenderingContext2D;","ctx.drawImage(frame, 0, 0);",
    "cpu.textures.create(frame);","cpu.textures.update(0, frame);","asset.textures.create(frame);","asset.textures.update(0, frame);",""].join("\n"),
  invalid:[...header,"const fake = { width: 2, height: 2 };",
    "cpu.textures.create(fake);","cpu.textures.update(0, fake);","asset.textures.create(fake);","asset.textures.update(0, fake);",""].join("\n"),
};
const filename=k=>"r40-videoframe-type-"+k+".ts";
function diagnostics(log){
  return log.split(/\r?\n/).filter(l=>/\berror TS\d+:/.test(l)).map(l=>{
    const m=/^(.+)\((\d+),(\d+)\): error TS(\d+): (.*)$/.exec(l);
    return m?{file:basename(m[1]),line:+m[2],column:+m[3],code:+m[4],message:m[5]}:{unparsed:l};
  });
}
function resolution(log,root) {
  const rows=[...log.matchAll(/Module name '(@tria-rs\/web(?:\/gpu)?)' was successfully resolved to '([^']+)'/g)];
  const wanted={"@tria-rs/web":"dist/index.d.ts","@tria-rs/web/gpu":"dist/gpu.d.ts"};
  assert.equal(rows.length,2,"exact two public declaration resolutions");
  for(const [specifier,member]of Object.entries(wanted)) {
    const matches=rows.filter(r=>r[1]===specifier);
    assert.equal(matches.length,1);assert.equal(realpathSync(matches[0][2]),realpathSync(resolve(root,member)),"not a source/foreign resolution");
  }
  return rows.map(r=>({specifier:r[1],member:wanted[r[1]]}));
}
function exactErrors(row,kind) {
  const token=kind==="target"?"frame":"fake",lines=kind==="target"?[8,9,10,11]:[6,7,8,9];
  if(row.exit!==2||row.diagnostics.length!==4)return false;
  return row.diagnostics.every((d,i)=>d.file===filename(kind)&&d.code===2345&&d.line===lines[i]&&
    d.column===sources[kind].split("\n")[lines[i]-1].lastIndexOf(token)+1&&
    (kind==="target"?d.message==="Argument of type 'VideoFrame' is not assignable to parameter of type 'ImageSource'.":
      d.message==="Argument of type '{ width: number; height: number; }' is not assignable to parameter of type 'ImageSource'."));
}
function clean(row){return row.exit===0&&row.diagnostics.length===0;}
function main(){
  for(const k of ["TRIA_R40_TYPE_PROJECT","TRIA_R40_TSC","TRIA_R40_TYPE_EVIDENCE_DIR","TRIA_PACKAGE_DIR","TRIA_R40_PACKAGE_REPORT"])assert.ok(process.env[k],k+" required");
  const project=realpathSync(process.env.TRIA_R40_TYPE_PROJECT),compiler=realpathSync(process.env.TRIA_R40_TSC),
    evidence=resolve(process.env.TRIA_R40_TYPE_EVIDENCE_DIR),installed=realpathSync(resolve(project,"node_modules/@tria-rs/web"));
  mkdirSync(evidence);assert.equal(readdirSync(evidence).length,0);
  assert.equal(realpathSync(process.env.TRIA_PACKAGE_DIR),installed);
  const out={schema:1,scope:"Actual type-only installed public SDK consumers, strict Bundler/NodeNext and direct ambient DOM VideoFrame draw control. No application runtime.",status:"INCONCLUSIVE",classification:"inconclusive",pass:false,complete:false,cases:[],errors:[]};
  try{
    assert.equal(JSON.parse(readFileSync(resolve(project,"package.json"),"utf8")).type,"module");
    out.package=verifyPackage(installed,process.env.TRIA_R40_PACKAGE_REPORT);
    const ver=spawnSync(process.execPath,[compiler,"--version"],{encoding:"utf8",timeout:10000});
    assert.equal(ver.error,undefined);assert.equal(ver.status,0);assert.equal(ver.signal,null);assert.equal(ver.stdout.trim(),"Version 6.0.2");
    out.compiler=ver.stdout.trim();out.node=process.version;
    for(const [kind,source]of Object.entries(sources)){
      writeFileSync(resolve(project,filename(kind)),source,{flag:"wx"});
      writeFileSync(resolve(evidence,filename(kind)),source,{flag:"wx"});
    }
    const states=[];
    for(const [mode,moduleOptions]of Object.entries(MODES)){
      const rows=[];
      for(const kind of Object.keys(sources)){
        const config={compilerOptions:{target:"ES2022",lib:["ES2022","DOM","ESNext.Disposable"],...moduleOptions,
          strict:true,skipLibCheck:false,noEmit:true,types:[]},include:[filename(kind)]};
        const configName="r40-"+mode+"-"+kind+".tsconfig.json",name=mode+"-"+kind;
        const bytes=JSON.stringify(config,null,2)+"\n";
        writeFileSync(resolve(project,configName),bytes,{flag:"wx"});writeFileSync(resolve(evidence,configName),bytes,{flag:"wx"});
        const result=spawnSync(process.execPath,[compiler,"--project",resolve(project,configName),"--traceResolution","--pretty","false"],
          {cwd:project,encoding:"utf8",timeout:45000,maxBuffer:32*1024*1024});
        const stdout=result.stdout||"",stderr=result.stderr||"";
        writeFileSync(resolve(evidence,name+".stdout.log"),stdout,{flag:"wx"});
        writeFileSync(resolve(evidence,name+".stderr.log"),stderr,{flag:"wx"});
        assert.equal(result.error,undefined);assert.equal(result.signal,null);assert.equal(stderr,"");
        const row={mode,kind,sourceSha256:digest(Buffer.from(sources[kind])),configSha256:digest(Buffer.from(bytes)),
          stdoutSha256:digest(Buffer.from(stdout)),stderrSha256:digest(Buffer.from(stderr)),exit:result.status,
          diagnostics:diagnostics(stdout),resolutions:resolution(stdout,installed)};
        rows.push(row);out.cases.push(row);console.log("R40_VIDEOFRAME_TYPE_CASE "+JSON.stringify(row));
      }
      const [existing,target,invalid]=rows;
      assert.ok(clean(existing),"existing complete declarations and genuine ambient CanvasImageSource control failed");
      assert.ok(exactErrors(invalid,"invalid"),"unrelated invalid structural control no longer exact");
      if(clean(target))states.push("no_gap_observed");
      else if(exactErrors(target,"target"))states.push("confirmed_guarded_red");
      else throw Error("inconclusive VideoFrame target diagnostics");
    }
    out.packageAfter=verifyPackage(installed,process.env.TRIA_R40_PACKAGE_REPORT);
    assert.deepEqual(out.packageAfter,out.package);
    assert.equal(states.length,2);assert.equal(states[0],states[1],"mixed target type result");
    out.classification=states[0];out.pass=out.classification==="no_gap_observed";out.complete=true;
    out.status=out.pass?"DIRECT_VIDEOFRAME_TYPES_SUPPORTED":"OBSERVED_DIRECT_VIDEOFRAME_TYPE_EXCLUSION";
  }catch(e){out.errors.push({name:String(e?.name),message:String(e?.message??e)});}
  writeFileSync(resolve(evidence,"report.json"),JSON.stringify(out,null,2)+"\n",{flag:"wx"});
  console.log(JSON.stringify({status:out.status,classification:out.classification,pass:out.pass,complete:out.complete,cases:out.cases.length}));
  process.exitCode=out.classification==="no_gap_observed"?0:out.classification==="confirmed_guarded_red"?1:2;
}
try{main();}catch(e){console.error(e);process.exitCode=2;}
