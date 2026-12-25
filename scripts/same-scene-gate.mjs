// Pure same-scene acceptance policy. No browser or renderer dependency.
import {inspectPicture,comparePictures} from '../packages/tria-web/examples/same-scene.mjs';

export class NotComparable extends Error {
  constructor(code,message,diagnostic=null){super(message);this.name='NotComparable';this.code=code;this.diagnostic=diagnostic;}
}
const reject=(code,message,diagnostic)=>{throw new NotComparable(code,message,diagnostic);};
const sameSize=(a,w,h)=>Array.isArray(a)&&a.length===2&&a[0]===w&&a[1]===h;
const nonempty=v=>typeof v==='string'&&v.trim().length>0;
const positiveInt=v=>Number.isSafeInteger(v)&&v>0;
const ADAPTER_KEYS=['vendor','architecture','device','description','isFallbackAdapter'];

// Optional local physical-device validation is deliberately confined to the
// same-scene official reference harness, never the generic/browser CI launcher.
export const NVIDIA_HARDWARE_PROFILE='hardware-nvidia-rtx5080-headful';
const NVIDIA_MODE='headful-windows';
const NVIDIA_MODELS=new Set(['NVIDIA GeForce RTX 5080','NVIDIA GeForce RTX 5080 Laptop GPU']);
const NVIDIA_DRIVER=/^\d+(?:\.\d+){1,3}$/;
const NVIDIA_PCI=/^(?!0000$|ffff$)[a-f0-9]{4}$/;
const SOFTWARE_ENV=[
  'CHROME_BIN','TRIA_VULKAN_ICD','VK_ICD_FILENAMES','VK_DRIVER_FILES','VK_LAYER_PATH',
  'VK_LOADER_DRIVERS_SELECT','VK_LOADER_DRIVERS_DISABLE','LIBGL_ALWAYS_SOFTWARE',
  'GALLIUM_DRIVER','MESA_LOADER_DRIVER_OVERRIDE','ANGLE_DEFAULT_PLATFORM',
];
export const isNvidiaHardwareProfile=value=>value===NVIDIA_HARDWARE_PROFILE;
export function nvidiaHardwareLaunchOptions(browserName,platform,env){
  if(!isNvidiaHardwareProfile(env.TRIA_CHROMIUM_PROFILE))return null;
  if(browserName!=='chromium'||platform!=='win32')
    throw Error('NVIDIA hardware profile requires Windows Chromium');
  if(env.TRIA_EXPECT_BACKEND!=='WebGPU')
    throw Error('NVIDIA hardware profile requires explicit TRIA_EXPECT_BACKEND=WebGPU');
  const overrides=SOFTWARE_ENV.filter(key=>env[key]!==undefined&&env[key]!=='');
  if(overrides.length)throw Error('NVIDIA hardware profile requires unset browser/driver overrides: '+overrides.join(', '));
  // Bundled full Chromium, stock headed flags. No unsafe WebGPU, ignore
  // blocklist, executable override, software ANGLE/Vulkan or retry path.
  return {profile:NVIDIA_HARDWARE_PROFILE,mode:NVIDIA_MODE,options:{headless:false,args:[]}};
}
export function assertHardwareComparisonRequest(env,options){
  if(!isNvidiaHardwareProfile(env.TRIA_CHROMIUM_PROFILE))return;
  if(!options||options.cpuOnly||options.threeArchive||!nonempty(options.threeReleaseArchive))
    throw Error('NVIDIA hardware comparison requires only the official r188 --three-release-archive (not CPU-only or historical)');
}
// The future local runner queries exactly name, combined PCI device/vendor ID,
// and driver version from the installed standard NVIDIA-SMI utility. One
// NVIDIA device only prevents choosing between duplicate physical models.
export function parseNvidiaSmiInventory(stdout){
  if(typeof stdout!=='string')throw Error('NVIDIA inventory is not text');
  const lines=stdout.trim().split(/\r?\n/);
  if(lines.length!==1)throw Error('NVIDIA hardware inventory must identify exactly one adapter');
  const fields=lines[0].split(',').map(v=>v.trim());
  const [name,pci,driverVersion]=fields;
  if(fields.length!==3||!NVIDIA_MODELS.has(name))
    throw Error('NVIDIA inventory must identify an RTX 5080 or RTX 5080 Laptop GPU');
  const match=/^0x([a-f\d]{4})10de$/i.exec(pci),deviceId=match?.[1].toLowerCase();
  if(!deviceId||!NVIDIA_PCI.test(deviceId))throw Error('NVIDIA inventory has no unambiguous PCI device/vendor ID');
  if(!NVIDIA_DRIVER.test(driverVersion))throw Error('NVIDIA inventory has no identifiable driver version');
  return {adapterCount:1,name,deviceId,driverVersion};
}
function hardwareProfileIdentity(profile){
  const h=profile.hardware;
  if(profile.mode!==NVIDIA_MODE||profile.args.length!==0||!h||h.adapterCount!==1||
    !NVIDIA_MODELS.has(h.name)||typeof h.deviceId!=='string'||!NVIDIA_PCI.test(h.deviceId)||
    typeof h.driverVersion!=='string'||!NVIDIA_DRIVER.test(h.driverVersion))
    reject('profile_mismatch','Missing exact single RTX 5080 NVIDIA-SMI receipt or stock headed profile',profile);
  return [h.adapterCount,h.name,h.deviceId,h.driverVersion];
}
function pciDeviceId(value){
  // GPUAdapterInfo.device is vendor-specific. Require an explicit hex
  // PCI value, never interpret a decimal/opaque identifier as PCI.
  if(typeof value!=='string')return null;
  const match=/^0x(?:0000)?([a-f\d]{4})$/i.exec(value),id=match?.[1].toLowerCase();
  return id&&NVIDIA_PCI.test(id)?id:null;
}
function checkNvidiaAdapter(adapter,hardware){
  const model=hardware.name.toLowerCase(),description=adapter.description.trim().toLowerCase();
  const suffix=/^(.*?) \((0x[a-f\d]{4,8})\)$/i.exec(description);
  const sameName=description===model||
    (suffix?.[1]===model&&pciDeviceId(suffix[2])===hardware.deviceId);
  if(adapter.isFallbackAdapter!==false||
    !['nvidia','0x10de'].includes(adapter.vendor.toLowerCase())||
    adapter.architecture.toLowerCase()!=='blackwell'||
    pciDeviceId(adapter.device)!==hardware.deviceId||!sameName)
    reject('adapter_unverified','Actual configured-device adapter is not the unambiguous local non-fallback NVIDIA RTX 5080 identity',{adapter,hardware});
}

function adapterIdentity(adapter){
  if(!adapter||!nonempty(adapter.vendor)||!nonempty(adapter.architecture)||typeof adapter.device!=='string'||
    typeof adapter.description!=='string'||typeof adapter.isFallbackAdapter!=='boolean'||
    (!adapter.isFallbackAdapter&&!nonempty(adapter.device)&&!nonempty(adapter.description)))
    reject('adapter_unverified','Insufficient actual adapter identity; no comparable GPU timing',adapter??null);
  return JSON.stringify(ADAPTER_KEYS.map(key=>adapter[key]));
}
function profileIdentity(profile){
  if(!profile||!nonempty(profile.requestedProfile)||!nonempty(profile.mode)||!nonempty(profile.browserVersion)||
     !Array.isArray(profile.args)||profile.args.some(arg=>typeof arg!=='string'))
    reject('profile_mismatch','Missing actual browser launch provenance',profile??null);
  const tuple=[profile.requestedProfile,profile.mode,profile.browserVersion,...profile.args];
  if(isNvidiaHardwareProfile(profile.requestedProfile))tuple.push(...hardwareProfileIdentity(profile));
  return JSON.stringify(tuple);
}
function softwareRequested(profile){
  return (profile.requestedProfile!=='default'&&!isNvidiaHardwareProfile(profile.requestedProfile))||
    profile.args.some(a=>a==='--use-vulkan=swiftshader'||a==='--use-angle=swiftshader');
}
function validateDevice(device,expected){
  if(!device||!sameSize(device.canvasPhysical,expected.width,expected.height)||
    !sameSize(device.canvasCss,expected.width,expected.height)||
    device.devicePixelRatio!==expected.devicePixelRatio||device.visible!==true)
    reject('physical_dimensions','Actual physical/CSS dimensions, device pixel ratio or visibility disagree',device??null);
  const adapter=adapterIdentity(device.adapter);
  if(profileIdentity(device.profile)!==profileIdentity(expected.profile)||
    (softwareRequested(expected.profile)&&device.adapter.isFallbackAdapter!==true))
    reject('profile_mismatch','Actual adapter or launch metadata does not satisfy requested browser profile',{expected:expected.profile,actual:device.profile,adapter:device.adapter});
  if(!positiveInt(device.deviceId)||!positiveInt(device.configurationId)||!nonempty(device.format)||
    !Array.isArray(device.features)||device.features.some(f=>typeof f!=='string'))
    reject('configuration_unverified','No verified configured-device identity/format',device);
  if(isNvidiaHardwareProfile(expected.profile.requestedProfile)){
    checkNvidiaAdapter(device.adapter,expected.profile.hardware);
    if(!['rgba8unorm','bgra8unorm'].includes(device.format)||
       new Set(device.features).size!==device.features.length||device.features.some(f=>!nonempty(f)))
      reject('configuration_unverified','Hardware canvas format or device feature evidence is not exact',device);
  }
  return adapter;
}
export function assertCapture(capture,expected){
  validateDevice(capture?.device,expected);
  if(!sameSize(capture.screenshotPhysical,expected.width,expected.height))
    reject('physical_dimensions','Actual decoded screenshot dimensions disagree',capture.screenshotPhysical);
  const samples=capture.sampleEvidence;
  if(!samples||!positiveInt(samples.calls)||samples.unknown!==0||!Array.isArray(samples.counts)||
     samples.counts.length!==1||samples.counts[0]!==expected.samples)
    reject('sample_count','Actual used render pipeline samples are unknown or disagree',samples??null);
}
export function assertComparableDevices(a,b,expected){
  if(validateDevice(a,expected)!==validateDevice(b,expected))
    reject('adapter_mismatch','Browser paths do not have matching surfaced actual adapter identity',{a:a.adapter,b:b.adapter});
  if(a.format!==b.format)
    reject('configuration_mismatch','Canvas view formats differ',{a:a.format,b:b.format});
  if(isNvidiaHardwareProfile(expected.profile.requestedProfile)&&
     JSON.stringify([...a.features].sort())!==JSON.stringify([...b.features].sort()))
    reject('configuration_mismatch','Hardware route device feature sets differ',{a:a.features,b:b.features});
}
export function assertStableDevice(before,actual,expected){
  if(actual&&('physicalBefore' in actual||'dprBefore' in actual)&&
    (!sameSize(actual.physicalBefore,expected.width,expected.height)||actual.dprBefore!==expected.devicePixelRatio))
    reject('physical_dimensions','Actual viewport changed before a measured render',actual);
  if(validateDevice(before,expected)!==validateDevice(actual,expected)||
    before.deviceId!==actual.deviceId||before.configurationId!==actual.configurationId||before.format!==actual.format||
    JSON.stringify(before.features)!==JSON.stringify(actual.features))
    reject('device_changed','Actual device/configuration changed within the route',{before,actual});
}
function diagnostic(error){
  const message=String(error?.message??error);
  for(const prefix of ['visual fixture control failed: ','paired visual contract failed: ']){
    if(message.startsWith(prefix)){try{return JSON.parse(message.slice(prefix.length));}catch{return null;}}
  }
  return null;
}
export function checkPicture(fixture,cpu,rgba,reference=null){
  try{
    const visual=inspectPicture(fixture,rgba),pairedCpu=comparePictures(cpu,rgba);
    const pairedTriaWebGpu=reference===null?null:comparePictures(reference,rgba);
    return {visual,pairedCpu,pairedTriaWebGpu};
  }catch(error){reject('visual_contract',String(error?.message??error),diagnostic(error));}
}
export function assertSamePicture(before,after){
  if(typeof before!=='string'||typeof after!=='string'||!(/^[a-f0-9]{64}$/).test(before)||!(/^[a-f0-9]{64}$/).test(after)||before!==after)reject('image_changed','Post-trial composited RGBA changed from untimed precheck',{before,after});
}
// Preflight and postflight may store diagnostic captures. The measure callback's
// data remains private here until both succeed. A rejected route cannot return
// raw samples, summaries or first-pass timing. Unexpected runtime errors propagate.
export async function runGatedWorkload({preflight,measure,postflight}){
  try{
    const before=await preflight();
    const timing=await measure(before);
    const after=await postflight(before);
    return {status:'VERIFIED',before,after,timing};
  }catch(error){
    if(!(error instanceof NotComparable))throw error;
    return {status:'NOT COMPARABLE',code:error.code,reason:error.message,diagnostic:error.diagnostic};
  }
}
