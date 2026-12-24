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
  return JSON.stringify([profile.requestedProfile,profile.mode,profile.browserVersion,...profile.args]);
}
function softwareRequested(profile){
  return profile.requestedProfile!=='default'||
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
