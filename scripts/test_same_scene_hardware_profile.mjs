// Pure test-only controls for an opt-in local Windows NVIDIA hardware lane.
// Fixture IDs and driver values are synthetic; no GPU, browser or timing run.
import assert from 'node:assert/strict';
import {test} from 'node:test';
import {createRequire} from 'node:module';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import * as gate from './same-scene-gate.mjs';
const {browserLaunchOptions}=createRequire(import.meta.url)('./browser-launch.cjs');
const PROFILE='hardware-nvidia-rtx5080-headful';
const env={TRIA_CHROMIUM_PROFILE:PROFILE,TRIA_EXPECT_BACKEND:'WebGPU'};
const csv='NVIDIA GeForce RTX 5080 Laptop GPU, 0x123410DE, 588.10\r\n';
const identity={adapterCount:1,name:'NVIDIA GeForce RTX 5080 Laptop GPU',deviceId:'1234',driverVersion:'588.10'};
const adapter={vendor:'nvidia',architecture:'blackwell',device:'0x1234',description:identity.name,isFallbackAdapter:false};
const profile={requestedProfile:PROFILE,mode:'headful-windows',args:[],browserVersion:'synthetic',hardware:identity};
const expected={width:800,height:600,samples:1,devicePixelRatio:1,profile};
const device=(changes={})=>({adapter:{...adapter},deviceId:1,configurationId:1,format:'bgra8unorm',
  features:['shader-f16','texture-compression-bc'],canvasPhysical:[800,600],canvasCss:[800,600],
  visible:true,devicePixelRatio:1,profile,...changes});
const capture=(changes={})=>({device:device(),screenshotPhysical:[800,600],sampleEvidence:{counts:[1],calls:2,unknown:0},...changes});
const denied=(fn,code)=>assert.throws(fn,e=>e instanceof gate.NotComparable&&(!code||e.code===code));
function requireNewPolicy(){
  assert.deepEqual([typeof gate.nvidiaHardwareLaunchOptions,typeof gate.parseNvidiaSmiInventory,typeof gate.assertHardwareComparisonRequest],
    ['function','function','function'],'explicit hardware-only comparison policy is required');
}

test('legacy Windows default and software Linux lane remain exact prior requested paths',()=>{
  const win=browserLaunchOptions('chromium','win32',{});
  assert.equal(win.profile,'default');assert.equal(win.mode,'headless');assert.equal(win.options.headless,true);
  assert.deepEqual(win.options.args,['--enable-unsafe-webgpu','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--use-gl=angle','--use-angle=swiftshader']);
  const soft=browserLaunchOptions('chromium','linux',{TRIA_CHROMIUM_PROFILE:'software-vulkan-headful',TRIA_VULKAN_ICD:'/fixture',DISPLAY:':99',TRIA_EXPECT_BACKEND:'WebGPU'},()=>true);
  assert.deepEqual(soft.options.args,['--enable-unsafe-webgpu','--enable-unsafe-swiftshader','--use-angle=vulkan','--enable-features=Vulkan','--use-vulkan=swiftshader','--ozone-platform=x11']);
  assert.equal(soft.mode,'headful-x11');
  // The generic browser launcher is never a hardware verification route.
  assert.throws(()=>browserLaunchOptions('chromium','win32',env),/Unknown Chromium profile/);
});

test('opt-in Windows stock headed launch declines inherited software or browser substitutes',()=>{
  requireNewPolicy();
  assert.equal(gate.nvidiaHardwareLaunchOptions('chromium','linux',{}),null);
  assert.equal(gate.nvidiaHardwareLaunchOptions('chromium','linux',{TRIA_CHROMIUM_PROFILE:'software-vulkan'}),null);
  assert.deepEqual(gate.nvidiaHardwareLaunchOptions('chromium','win32',env),
    {profile:PROFILE,mode:'headful-windows',options:{headless:false,args:[]}});
  for(const [browser,platform,extra] of [
    ['firefox','win32',{}],['chromium','linux',{}],['chromium','darwin',{}],
    ['chromium','win32',{TRIA_EXPECT_BACKEND:''}],['chromium','win32',{TRIA_EXPECT_BACKEND:'WebGPU|CPU'}],
    ...['CHROME_BIN','TRIA_VULKAN_ICD','VK_ICD_FILENAMES','VK_DRIVER_FILES','VK_LAYER_PATH','VK_LOADER_DRIVERS_SELECT','LIBGL_ALWAYS_SOFTWARE','GALLIUM_DRIVER','MESA_LOADER_DRIVER_OVERRIDE','ANGLE_DEFAULT_PLATFORM'].map(key=>['chromium','win32',{[key]:'override'}])
  ])assert.throws(()=>gate.nvidiaHardwareLaunchOptions(browser,platform,{...env,...extra}),/hardware|Windows|WebGPU|override/i);
});

test('physical lane requires verified official r188 archive selection; never CPU-only historical or Tria-only',()=>{
  requireNewPolicy();
  assert.doesNotThrow(()=>gate.assertHardwareComparisonRequest(env,{cpuOnly:false,threeArchive:null,threeReleaseArchive:'official.tgz'}));
  assert.doesNotThrow(()=>gate.assertHardwareComparisonRequest({}, {cpuOnly:true,threeReleaseArchive:null}));
  for(const options of [
    {cpuOnly:true,threeReleaseArchive:'official.tgz'},
    {cpuOnly:false,threeReleaseArchive:null,threeArchive:'historical.zip'},
    {cpuOnly:false,threeReleaseArchive:null,threeArchive:null},
    {cpuOnly:false,threeReleaseArchive:'official.tgz',threeArchive:'historical.zip'},
  ])assert.throws(()=>gate.assertHardwareComparisonRequest(env,options),/official|hardware/i);
  // CLI invalid requests exit before attempting GPU, archive reading or timing.
  const runner=fileURLToPath(new URL('./benchmark-render-paths.mjs',import.meta.url));
  for(const args of [[],['--cpu-only','--three-release-archive','nonexistent.tgz'],['--three-archive','nonexistent.zip']]){
    const r=spawnSync(process.execPath,[runner,...args],{env:{...process.env,...env},encoding:'utf8'});
    assert.equal(r.status,1);assert.match(r.stderr,/hardware.*official|official.*hardware/i);
  }
});

test('NVIDIA-SMI inventory exact single model and PCI vendor/device, no guessing or ambiguous rows',()=>{
  requireNewPolicy();
  assert.deepEqual(gate.parseNvidiaSmiInventory(csv),identity);
  assert.deepEqual(gate.parseNvidiaSmiInventory('NVIDIA GeForce RTX 5080, 0x432110DE, 588.10\n'),
    {...identity,name:'NVIDIA GeForce RTX 5080',deviceId:'4321'});
  for(const bad of ['',csv+csv, 'Warning: status\n'+csv,
    'NVIDIA GeForce RTX 5090, 0x123410DE, 588.10',
    'NVIDIA GeForce RTX 5080 Laptop GPU, 0x12348086, 588.10',
    'NVIDIA GeForce RTX 5080 Laptop GPU, N/A, 588.10',
    'NVIDIA GeForce RTX 5080 Laptop GPU, 0x000010DE, 588.10',
    'NVIDIA GeForce RTX 5080 Laptop GPU, 0xffff10DE, 588.10',
    'NVIDIA GeForce RTX 5080 Laptop GPU, 0x123410DE, N/A',
    'NVIDIA GeForce RTX 5080 Laptop GPU, 0x123410DE, 588.10, unexpected'
  ])assert.throws(()=>gate.parseNvidiaSmiInventory(bad),/NVIDIA|inventory|PCI|driver|adapter/i);
});

test('actual configured hardware adapter, matching route features and fixed capture gates are required',()=>{
  requireNewPolicy();
  assert.doesNotThrow(()=>gate.assertCapture(capture(),expected));
  assert.doesNotThrow(()=>gate.assertComparableDevices(device(),device({deviceId:2,configurationId:2}),expected));
  assert.doesNotThrow(()=>gate.assertStableDevice(device(),device(),expected));
  const padded={...adapter,vendor:'0x10de',device:'0x00001234',description:identity.name+' (0x00001234)'};
  assert.doesNotThrow(()=>gate.assertCapture(capture({device:device({adapter:padded})}),expected));
  denied(()=>gate.assertComparableDevices(device(),device({adapter:padded}),expected),'adapter_mismatch');
  for(const changed of [
    {isFallbackAdapter:true},{isFallbackAdapter:null},{vendor:'intel'},{vendor:'NVIDIA software'},
    {architecture:'swiftshader'},{architecture:'unknown'},{architecture:''},
    {device:''},{device:'unknown'},{device:'0x1235'},{device:'0x0000'},
    {description:''},{description:'NVIDIA GeForce RTX 5090'},{description:'NVIDIA GeForce RTX 5080'},{description:identity.name+' (SwiftShader)'},
    {description:identity.name+' (0x1235)'},{description:'Microsoft Basic Render Driver'},
  ])denied(()=>gate.assertCapture(capture({device:device({adapter:{...adapter,...changed}})}),expected));
  for(const p of [
    {...profile,mode:'headless'},{...profile,args:['--use-angle=swiftshader']},
    {...profile,args:['--ignore-gpu-blocklist']},{...profile,hardware:null},
    {...profile,hardware:{...identity,adapterCount:2}},
    {...profile,hardware:{...identity,deviceId:'4321'}},
    {...profile,hardware:{...identity,driverVersion:'N/A'}},
  ])denied(()=>gate.assertCapture(capture({device:device({profile:p})}),expected));
  denied(()=>gate.assertComparableDevices(device(),device({format:'rgba8unorm'}),expected),'configuration_mismatch');
  denied(()=>gate.assertComparableDevices(device(),device({features:['shader-f16']}),expected),'configuration_mismatch');
  denied(()=>gate.assertCapture(capture({device:device({features:['shader-f16','shader-f16']})}),expected),'configuration_unverified');
  denied(()=>gate.assertCapture(capture({device:device({format:'rgba16float'})}),expected),'configuration_unverified');
  denied(()=>gate.assertCapture(capture({sampleEvidence:{counts:[4],calls:2,unknown:0}}),expected),'sample_count');
  denied(()=>gate.assertCapture(capture({sampleEvidence:{counts:[1],calls:2,unknown:1}}),expected),'sample_count');
  denied(()=>gate.assertCapture(capture({screenshotPhysical:[1600,1200]}),expected),'physical_dimensions');
  denied(()=>gate.assertStableDevice(device(),device({configurationId:7}),expected),'device_changed');
  denied(()=>gate.assertStableDevice(device(),device({features:['shader-f16']}),expected),'device_changed');
  // No added cross-route feature constraint on the previously verified software gate.
  const softProfile={requestedProfile:'software-vulkan-headful',mode:'headful-x11',args:['--use-vulkan=swiftshader'],browserVersion:'synthetic'};
  const soft={vendor:'google',architecture:'swiftshader',device:'',description:'',isFallbackAdapter:true};
  const s=device({adapter:soft,profile:softProfile,features:['a']});
  assert.doesNotThrow(()=>gate.assertComparableDevices(s,{...s,features:['b']},{...expected,profile:softProfile}));
});

test('preflight hardware mismatch never enters timed callback; postflight mismatch suppresses samples',async()=>{
  requireNewPolicy();let measured=0;
  const pre=await gate.runGatedWorkload({preflight:()=>gate.assertComparableDevices(device(),device({features:[]}),expected),
    measure:()=>{measured++;return [1];},postflight:()=>{}});
  assert.equal(measured,0);assert.equal(pre.status,'NOT COMPARABLE');assert.equal(pre.timing,undefined);
  const post=await gate.runGatedWorkload({preflight:()=>gate.assertComparableDevices(device(),device(),expected),
    measure:()=>{measured++;return [1];},postflight:()=>gate.assertStableDevice(device(),device({features:[]}),expected)});
  assert.equal(measured,1);assert.equal(post.status,'NOT COMPARABLE');assert.equal(post.timing,undefined);
});
