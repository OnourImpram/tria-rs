// Cold direct terrain diagnostic. No production source/HTML modifications,
// no alternate backend, and no retries beyond the original bounded capture.
const assert=require('node:assert/strict');
const fs=require('node:fs'),http=require('node:http'),path=require('node:path'),crypto=require('node:crypto');
const {webkit}=require('playwright');
const {inspectStudioCanvas,assertBackend}=require('./browser-evidence.cjs');
const {installStudioGpuFence,installStudioFreeTracing}=require('./studio-gpu-fence.cjs');
const {browserLaunchOptions}=require('./browser-launch.cjs');
const diagnostic=require('./passive.cjs');
const out=path.resolve(process.argv[2]);
fs.mkdirSync(out,{recursive:true});
const html=fs.readFileSync('dist/Tria-Studio.html');
const hash=crypto.createHash('sha256').update(html).digest('hex');
assert.equal(hash,'1a2c048d6f9633bb965cbc93c43595164fc6c08118da26ad799c9134f8c0515c');
const expectedBackend=/^WebGPU · 4× MSAA$/;
(async()=>{
  const server=http.createServer((req,res)=>{res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'});res.end(html)});
  await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(0,'127.0.0.1',resolve)});
  let browser,page;
  const rows=[],errors=[],external=[];
  try{
    const launch=browserLaunchOptions('webkit',process.platform,process.env);
    assert.equal(process.platform,'darwin');assert.equal(process.arch,'arm64');
    assert.equal(launch.profile,'default');assert.equal(launch.mode,'headless');
    browser=await webkit.launch(launch.options);
    assert.equal(browser.version(),'26.5');
    const context=await browser.newContext({viewport:{width:1360,height:840},reducedMotion:'reduce'});
    page=await context.newPage();page.setDefaultTimeout(60000);
    page.on('pageerror',e=>{errors.push(e.message);console.error(e)});
    page.on('console',m=>{if(m.type()==='error')errors.push(m.text());console.error(m.text().slice(0,500))});
    page.on('request',r=>{const u=r.url();if(/^https?:/.test(u)&&!u.startsWith('http://127.0.0.1:'))external.push(u)});
    await installStudioGpuFence(page);await diagnostic.install(page);
    await page.goto('http://127.0.0.1:'+server.address().port+'/Tria-Studio.html?scene=terrain-lod-octree');
    // Cold boot has no gallery count assumption. Require scene index and
    // completed published frame, and fail explicit backend fallback.
    await page.waitForFunction(()=>['gpu','cpu'].some(id=>{
      const c=document.getElementById(id);return c&&!c.hidden&&c.dataset.renderedScene==='9';
    }));
    await installStudioFreeTracing(page);
    assertBackend(await page.locator('#backend').innerText(),expectedBackend,null,9);
    const capture=async(mode,name)=>{
      const label=await page.locator('#backend').innerText();assertBackend(label,expectedBackend,null,9);
      const result=await inspectStudioCanvas(page,page.locator('#gpu'),path.join(out,name+'.png'),9,label,[]);
      assertBackend(await page.locator('#backend').innerText(),expectedBackend,label,9);
      const telemetry=await page.evaluate(()=>({lod:JSON.parse(studio.lod_info_json()),frame:JSON.parse(studio.telemetry_json()),
        selected:document.getElementById('lod-mode').value,reportedSerial:Number(document.getElementById('gpu').dataset.renderSerial)}));
      assert.equal(telemetry.lod.mode,mode);assert.equal(telemetry.selected,String(mode));
      assert.equal(telemetry.reportedSerial,result.renderSerial);
      assert.equal(result.gpuFence.kind,'webgpu');assert.equal(result.canvasState.scene,'9');
      assert(telemetry.frame.triangles>0&&telemetry.frame.instances>0);
      diagnostic.assertNoLoss(await diagnostic.capture(page));
      rows.push({mode,name,telemetry,pixels:result});
      fs.writeFileSync(path.join(out,'observed-phases.json'),JSON.stringify(rows,null,2)+'\n');
    };
    await capture(0,'cold-auto');
    await page.locator('#lod-mode').scrollIntoViewIfNeeded();
    await page.selectOption('#lod-mode','3');await capture(3,'cold-force2');
    await page.selectOption('#lod-mode','0');await capture(0,'cold-auto-restored');
    assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
    fs.writeFileSync(path.join(out,'cold-report.json'),JSON.stringify({status:'PASS',scope:'diagnostic cold terrain only',htmlSha256:hash,browser:browser.version(),rows,errors,external},null,2)+'\n');
  }catch(e){
    fs.writeFileSync(path.join(out,'cold-failure.json'),JSON.stringify({status:'FAIL',htmlSha256:hash,error:String(e?.stack??e),rows,errors,external},null,2)+'\n');
    throw e;
  }finally{
    if(page)await diagnostic.save(page,path.join(out,'terrain-trace.json'));
    try{if(browser)await browser.close()}finally{server.close()}
  }
})().catch(e=>{console.error(e);process.exitCode=1});
