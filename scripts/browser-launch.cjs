// Explicit launch modes. Keep the default local/other-platform behavior and
// the existing software headless profile; the Xvfb lane never retries with
// another browser, backend or presentation mode.
const assert=require('node:assert/strict');
const {statSync}=require('node:fs');
const VULKAN_HEADLESS=[
  '--enable-unsafe-webgpu','--enable-unsafe-swiftshader','--use-angle=vulkan',
  '--enable-features=Vulkan','--use-vulkan=swiftshader','--disable-vulkan-surface',
];
const VULKAN_HEADFUL=[
  '--enable-unsafe-webgpu','--enable-unsafe-swiftshader','--use-angle=vulkan',
  '--enable-features=Vulkan','--use-vulkan=swiftshader','--ozone-platform=x11',
];
function browserLaunchOptions(browserName,platform,env,isFile=path=>statSync(path).isFile()){
  const profile=env.TRIA_CHROMIUM_PROFILE||'default';
  assert(['chromium','firefox','webkit'].includes(browserName),'Unsupported TRIA_BROWSER='+browserName);
  assert(['default','software-vulkan','software-vulkan-headful'].includes(profile),'Unknown Chromium profile: '+profile);
  const options={headless:true,executablePath:browserName==='chromium'?(env.CHROME_BIN||undefined):undefined};
  let mode='headless';
  if(browserName==='chromium'){
    if(platform==='win32'){
      options.channel='chromium';
      options.args=['--enable-unsafe-webgpu','--enable-unsafe-swiftshader','--ignore-gpu-blocklist',
        '--use-gl=angle','--use-angle=swiftshader'];
    }else options.args=[...VULKAN_HEADLESS];
  }else if(browserName==='firefox'){
    options.firefoxUserPrefs={'webgl.force-enabled':true};
  }
  if(profile!=='default'){
    assert(browserName==='chromium'&&platform==='linux',profile+' needs Linux Chromium');
    const icd=env.TRIA_VULKAN_ICD||env.VK_ICD_FILENAMES;
    assert(icd,'Set TRIA_VULKAN_ICD to the software Vulkan ICD JSON file');
    assert(isFile(icd),'Vulkan ICD file does not exist');
    options.env={...env,VK_ICD_FILENAMES:icd,VK_DRIVER_FILES:icd};
    options.args=[...VULKAN_HEADLESS];
    if(profile==='software-vulkan-headful'){
      assert(env.DISPLAY,'Headful software Vulkan needs a real X11 DISPLAY (run under Xvfb in CI)');
      assert(!env.CHROME_BIN,'Headful software Vulkan uses Playwright full Chromium; unset CHROME_BIN/headless shell');
      assert(env.TRIA_EXPECT_BACKEND==='WebGPU','Headful software Vulkan requires TRIA_EXPECT_BACKEND=WebGPU');
      options.headless=false;
      options.args=[...VULKAN_HEADFUL];
      mode='headful-x11';
    }
  }
  return {profile,mode,options};
}
// SDK feature probes default to both existing backend-specific headless paths.
// Headed WebGPU is an explicit single-backend hosted contract, never a fallback.
function sdkFeatureBackends(value){
  if(value===undefined)return ['webgpu','webgl2'];
  assert(['webgpu','webgl2'].includes(value),'Invalid TRIA_SDK_FEATURE_BACKEND: '+value);
  return [value];
}
function sdkFeatureLaunchOptions(backend,platform,env,isFile){
  assert(['webgpu','webgl2'].includes(backend),'Unsupported SDK feature backend: '+backend);
  const requested=env.TRIA_SDK_FEATURE_WEBGPU_PROFILE;
  if(requested!==undefined){
    assert(requested==='software-vulkan-headful','Unknown SDK feature WebGPU profile: '+requested);
    assert(backend==='webgpu'&&env.TRIA_SDK_FEATURE_BACKEND==='webgpu',
      'Headed SDK feature profile requires explicit TRIA_SDK_FEATURE_BACKEND=webgpu');
    return browserLaunchOptions('chromium',platform,{...env,TRIA_CHROMIUM_PROFILE:requested},isFile);
  }
  const flags=backend==='webgpu'?[...VULKAN_HEADLESS]:[
    '--enable-unsafe-webgpu','--enable-unsafe-swiftshader','--ignore-gpu-blocklist',
    '--use-gl=angle','--use-angle=swiftshader'];
  return {profile:'default',mode:'headless',options:{
    headless:true,executablePath:env.CHROME_BIN||undefined,args:flags}};
}
// Standalone native fence/lifecycle controls: require an explicitly
// selected headed software-Vulkan path for the two WebGPU cases on
// affected hosted Chromium. Preserve the original WebGL2 and default
// paths. No retry, fallback, alternative renderer or screenshot oracle.
function nativeFenceLaunchOptions(control,platform,env,isFile){
  assert(['configured-device','configuration-observer','webgl2'].includes(control),
    'Unsupported native fence control: '+control);
  const requested=env.TRIA_NATIVE_FENCE_WEBGPU_PROFILE;
  if(requested!==undefined){
    assert(requested==='software-vulkan-headful','Unknown native fence WebGPU profile: '+requested);
    if(control!=='webgl2')
      return browserLaunchOptions('chromium',platform,{...env,TRIA_CHROMIUM_PROFILE:requested},isFile);
  }
  const flags=control==='webgl2'?[
    '--enable-unsafe-webgpu','--enable-unsafe-swiftshader','--ignore-gpu-blocklist',
    '--use-gl=angle','--use-angle=swiftshader']:[...VULKAN_HEADLESS];
  return {profile:'default',mode:'headless',options:{
    headless:true,executablePath:env.CHROME_BIN||undefined,args:flags}};
}
module.exports={browserLaunchOptions,VULKAN_HEADLESS,VULKAN_HEADFUL,sdkFeatureBackends,sdkFeatureLaunchOptions,nativeFenceLaunchOptions};
