// Helper-only corrected provenance adapter. Real keyboard/view/target oracle
// remains exactly the frozen old fixture; this wrapper does not alter it.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process');
const H=b=>createHash('sha256').update(b).digest('hex');
const HEX=/^[a-f0-9]{64}$/,GIT=/^[a-f0-9]{40}$/;
const A='0ee78676809bbe507e9ff48d6924e01a017a0df1',AT='f948f958f91e5d276e5efb52dd2dd5108f98a4da';
const TEMPLATE='9c0de6bf75005602086768fc8b7fd4347271686d263a77344dd22b72e7e8de1a';
async function main(){
  assert.equal(process.argv.length,8,'Usage: node run-corrected-hierarchy.cjs SOURCE PREVIEW PIN APPROVED APPROVED_SHA BINDING');
  const source=fs.realpathSync(process.argv[2]),preview=fs.realpathSync(process.argv[3]);
  const cfg=JSON.parse(fs.readFileSync(process.argv[4])),approvedRaw=fs.readFileSync(process.argv[5]),expected=process.argv[6];
  const q=JSON.parse(approvedRaw),bindingRaw=fs.readFileSync(process.argv[7]),binding=JSON.parse(bindingRaw);
  assert(HEX.test(expected)&&H(approvedRaw)===expected&&cfg.approvedSha256===expected&&cfg.mode==='hosted-corrected-build'&&!Object.hasOwn(cfg,'providerArtifact'));
  assert.equal(cfg.acceptedMain,A);assert.equal(cfg.acceptedTree,AT);assert.equal(cfg.templateSha256,TEMPLATE);
  assert.equal(q.productCommit,cfg.productCommit);assert.equal(q.productTree,cfg.productTree);assert.equal(q.deltaSha256,cfg.studioDeltaSha256);
  assert.equal(q.studioInputCount,cfg.studioInputCount);assert.equal(q.studioInputSha256,cfg.studioInputSha256);
  assert([cfg.sourceCommit,cfg.sourceTree,cfg.productCommit,cfg.productTree].every(x=>GIT.test(x)));
  const git=(...v)=>execFileSync('git',['-C',source,...v]).toString().trim();
  assert.equal(git('rev-parse','HEAD'),cfg.sourceCommit);assert.equal(cfg.sourceCommit,process.env.GITHUB_SHA);
  assert.equal(git('rev-parse','HEAD^{tree}'),cfg.sourceTree);assert.equal(git('rev-parse','HEAD^'),cfg.productCommit);
  assert.equal(git('rev-parse',cfg.productCommit+'^{tree}'),cfg.productTree);
  assert.equal(cfg.buildRunId,Number(process.env.GITHUB_RUN_ID));assert.equal(cfg.buildRunAttempt,Number(process.env.GITHUB_RUN_ATTEMPT));assert.equal(cfg.buildJobName,process.env.GITHUB_JOB);
  assert(Number.isSafeInteger(cfg.buildRunId)&&cfg.buildRunId>0&&Number.isSafeInteger(cfg.buildRunAttempt)&&cfg.buildRunAttempt>0);
  assert.equal(H(fs.readFileSync(path.join(source,'apps/studio/index.html'))),TEMPLATE);
  assert.equal(binding.kind,'studio');assert.equal(binding.schema,'tria-build-input-binding-v1');assert.equal(binding.mode,'fresh_build');
  assert.equal(H(bindingRaw),cfg.studioBindingSha256);assert.equal(Object.keys(binding.inputs.files).length,cfg.studioInputCount);
  assert.deepEqual(binding.inputs,q.productInputs);assert.equal(binding.inputs.sha256,cfg.studioInputSha256);
  const built=fs.realpathSync(path.join(preview,'studio/index.html'));assert.equal(built,path.join(preview,'studio/index.html'));
  const html=fs.readFileSync(built);assert.equal(html.length,cfg.studioBytes);assert.equal(H(html),cfg.studioSha256);assert(html.length<=8*1024*1024);
  assert.deepEqual(binding.outputs,{'dist/Tria-Studio.html':cfg.studioSha256});assert.equal(binding.embedded_wasm_sha256,cfg.embeddedWasmSha256);
  const m=html.toString('utf8').match(/const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)/);assert(m);
  const wasm=require('node:zlib').gunzipSync(Buffer.from(m[1],'base64'),{maxOutputLength:64*1024*1024});
  assert.equal(wasm.subarray(0,8).toString('hex'),'0061736d01000000');assert.equal(H(wasm),cfg.embeddedWasmSha256);
  const fixture=path.join(source,'scripts/r64-studio-hierarchy/hierarchy-keyboard-browser.cjs');
  assert.equal(H(fs.readFileSync(fixture)),'175d56bf8c47b15d7f0f40c54842a8f8f88732cedfe71c580147da7846fcebc7');
  const {view,target}=require(fixture);
  const pwPath=require.resolve('playwright',{paths:[source,__dirname]});
  const {chromium}=require(pwPath),version=require(require.resolve('playwright/package.json',{paths:[source,__dirname]})).version;
  assert.equal(version,'1.62.1');
  const server=http.createServer((req,res)=>{
    const u=new URL(req.url,'http://127.0.0.1');
    if(['/tria-rs/studio/','/tria-rs/studio/index.html'].includes(u.pathname)){res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}).end(html);return}
    if(['/favicon.ico','/tria-rs/favicon.ico','/tria-rs/studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}
    res.writeHead(404).end();
  });
  await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});
  const origin='http://127.0.0.1:'+server.address().port;let browser;
  try{
    browser=await chromium.launch({headless:true});
    const signals={errors:[],external:[],http:[]};
    const out={schema:'tria-r64-studio-hierarchy-keyboard-v1',scope:'Actual built Studio CPU WASM hierarchy keyboard and focus only',
      source:cfg,playwright:version,browser:browser.version(),views:[],signals};
    for(const [label,w,h] of [['desktop',1440,900],['mobile',390,844]])out.views.push(await view(browser,origin+'/tria-rs/',origin,label,w,h,signals));
    assert.deepEqual(signals,{errors:[],external:[],http:[]},'Browser fixture is not healthy');
    out.targetPassed=out.views.every(target);process.stdout.write(JSON.stringify(out,null,2)+'\n');process.exitCode=out.targetPassed?0:1;
  } finally {if(browser)await browser.close();await new Promise(ok=>server.close(ok))}
}
if(require.main===module)main().catch(e=>{console.error('R64_HIERARCHY_CORRECTED_SETUP_OR_CONTROL_FAILURE',e);process.exitCode=2});
