const {test}=require('node:test');
const assert=require('node:assert/strict');
const {browserLaunchOptions,VULKAN_HEADLESS,VULKAN_HEADFUL,sdkFeatureBackends,sdkFeatureLaunchOptions}=require('./browser-launch.cjs');
const base={TRIA_CHROMIUM_PROFILE:'software-vulkan-headful',TRIA_VULKAN_ICD:'/fixture/lavapipe.json',
  TRIA_EXPECT_BACKEND:'WebGPU',DISPLAY:':99'};
const choose=(name='chromium',platform='linux',env=base,isFile=()=>true)=>browserLaunchOptions(name,platform,env,isFile);
test('explicit headful uses full Chromium and X11 surface, not the headless shell path',()=>{
  const result=choose();
  assert.equal(result.profile,'software-vulkan-headful');
  assert.equal(result.mode,'headful-x11');
  assert.equal(result.options.headless,false);
  assert.equal(result.options.executablePath,undefined);
  assert.equal(result.options.env.VK_ICD_FILENAMES,base.TRIA_VULKAN_ICD);
  assert.equal(result.options.env.VK_DRIVER_FILES,base.TRIA_VULKAN_ICD);
  assert.deepEqual(result.options.args,VULKAN_HEADFUL);
  assert(result.options.args.includes('--ozone-platform=x11'));
  assert(!result.options.args.includes('--disable-vulkan-surface'));
});
test('headful profile never silently falls back or accepts a shell override',()=>{
  for(const [name,platform,env,predicate,pattern] of [
    ['firefox','linux',base,()=>true,/needs Linux Chromium/],
    ['chromium','darwin',base,()=>true,/needs Linux Chromium/],
    ['chromium','linux',{...base,DISPLAY:''},()=>true,/DISPLAY/],
    ['chromium','linux',{...base,CHROME_BIN:'/headless-shell'},()=>true,/unset CHROME_BIN/],
    ['chromium','linux',{...base,TRIA_EXPECT_BACKEND:''},()=>true,/TRIA_EXPECT_BACKEND=WebGPU/],
    ['chromium','linux',{...base,TRIA_EXPECT_BACKEND:'WebGPU|CPU'},()=>true,/TRIA_EXPECT_BACKEND=WebGPU/],
    ['chromium','linux',{...base,TRIA_VULKAN_ICD:''},()=>true,/TRIA_VULKAN_ICD/],
    ['chromium','linux',base,()=>false,/does not exist/],
    ['chromium','linux',{...base,TRIA_CHROMIUM_PROFILE:'unknown'},()=>true,/Unknown Chromium profile/],
  ])assert.throws(()=>choose(name,platform,env,predicate),pattern);
});
test('known local software headless and default other-platform paths stay unchanged',()=>{
  const headless=choose('chromium','linux',{...base,TRIA_CHROMIUM_PROFILE:'software-vulkan',CHROME_BIN:'/headless-shell'});
  assert.equal(headless.mode,'headless');
  assert.equal(headless.options.headless,true);
  assert.equal(headless.options.executablePath,'/headless-shell');
  assert.deepEqual(headless.options.args,VULKAN_HEADLESS);
  assert(headless.options.args.includes('--disable-vulkan-surface'));
  const win=choose('chromium','win32',{});
  assert.equal(win.options.channel,'chromium');
  assert(win.options.args.includes('--use-angle=swiftshader'));
  assert.equal(win.options.headless,true);
  const firefox=choose('firefox','linux',{});
  assert.equal(firefox.options.firefoxUserPrefs['webgl.force-enabled'],true);
  const webkit=choose('webkit','darwin',{});
  assert.equal(webkit.options.headless,true);
  assert.equal(webkit.options.args,undefined);
});

test('both hosted headed steps clear any inherited CHROME_BIN before launching',()=>{
  const workflow=require('node:fs').readFileSync(require('node:path').resolve(__dirname,'../.github/workflows/ci.yml'),'utf8');
  const steps=workflow.split(/\r?\n      - (?=name:|run:|uses:|id:|shell:)/);
  const headed=steps.filter(step=>/^\s+TRIA_CHROMIUM_PROFILE:\s*software-vulkan-headful\s*$/m.test(step));
  assert.equal(headed.length,2);
  for(const step of headed){
    const clear=step.search(/^\s+unset CHROME_BIN\s*$/m);
    const invoke=step.search(/^\s+xvfb-run\s/m);
    assert(clear>=0&&invoke>clear,'Headed CI must clear the ambient browser binary before Xvfb launches');
  }
});

test('SDK feature selection defaults to both exact legacy backend launches',()=>{
  assert.deepEqual(sdkFeatureBackends(undefined),['webgpu','webgl2']);
  assert.deepEqual(sdkFeatureBackends('webgpu'),['webgpu']);
  assert.deepEqual(sdkFeatureBackends('webgl2'),['webgl2']);
  for(const invalid of ['', 'auto', 'WebGPU', 'none'])assert.throws(()=>sdkFeatureBackends(invalid),/Invalid TRIA_SDK_FEATURE_BACKEND/);
  const env={CHROME_BIN:'/ambient-chrome',TRIA_CHROMIUM_PROFILE:'software-vulkan'};
  const gpu=sdkFeatureLaunchOptions('webgpu','linux',env);
  const gl=sdkFeatureLaunchOptions('webgl2','linux',env);
  assert.deepEqual(gpu.options.args,VULKAN_HEADLESS);
  assert.deepEqual(gl.options.args,['--enable-unsafe-webgpu','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--use-gl=angle','--use-angle=swiftshader']);
  for(const launch of [gpu,gl]){
    assert.equal(launch.options.executablePath,env.CHROME_BIN);
    assert.equal(launch.options.headless,true);
  }
});
test('SDK explicit headed WebGPU reuses exact proven presentation profile',()=>{
  const env={...base,TRIA_SDK_FEATURE_BACKEND:'webgpu',TRIA_SDK_FEATURE_WEBGPU_PROFILE:'software-vulkan-headful'};
  const launch=sdkFeatureLaunchOptions('webgpu','linux',env,()=>true);
  assert.equal(launch.mode,'headful-x11');
  assert.equal(launch.options.headless,false);
  assert.deepEqual(launch.options.args,VULKAN_HEADFUL);
  assert.equal(launch.options.env.VK_ICD_FILENAMES,base.TRIA_VULKAN_ICD);
  assert.throws(()=>sdkFeatureLaunchOptions('webgpu','linux',{...env,CHROME_BIN:'/ambient'},()=>true),/unset CHROME_BIN/);
  assert.throws(()=>sdkFeatureLaunchOptions('webgl2','linux',{...env,TRIA_SDK_FEATURE_BACKEND:'webgl2'},()=>true),/explicit TRIA_SDK_FEATURE_BACKEND=webgpu/);
  assert.throws(()=>sdkFeatureLaunchOptions('webgpu','linux',{...env,TRIA_SDK_FEATURE_BACKEND:undefined},()=>true),/explicit TRIA_SDK_FEATURE_BACKEND=webgpu/);
});
test('hosted SDK feature step executes both required explicit backend paths',()=>{
  const workflow=require('node:fs').readFileSync(require('node:path').resolve(__dirname,'../.github/workflows/ci.yml'),'utf8');
  const step=workflow.split(/\r?\n      - (?=name:|run:|uses:|id:|shell:)/)
    .find(s=>s.includes('Browser SDK runtime contracts and picking'));
  assert(step);
  const contract=step.indexOf('node scripts/verify-web-sdk-contracts.cjs');
  const gpu=step.indexOf('TRIA_SDK_FEATURE_BACKEND=webgpu TRIA_SDK_FEATURE_WEBGPU_PROFILE=software-vulkan-headful');
  const clear=step.indexOf('unset CHROME_BIN');
  const headed=step.search(/xvfb-run[^\n]+node scripts\/verify-web-sdk-features\.cjs/);
  const gl=step.search(/TRIA_SDK_FEATURE_BACKEND=webgl2[^\n]+node scripts\/verify-web-sdk-features\.cjs/);
  assert(contract>=0&&gpu>contract&&clear>gpu&&headed>clear&&gl>headed);
  assert(step.includes('TRIA_EXPECT_BACKEND=WebGPU TRIA_VULKAN_ICD="$icd"'));
  assert(step.includes('|| gpu=$?')&&step.includes('|| gl=$?')&&step.includes('if ((gpu != 0 || gl != 0)); then exit 1; fi'));
});
