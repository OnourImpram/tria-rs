#!/usr/bin/env python3
"""R88 corrected Studio source, one fresh Pages build, and exact old/current raw join."""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1
import argparse,json,os,re,sys,subprocess

D='scripts/r88-studio-clip-preview-corrected-host'
SOURCE=D+'/source-pins.json'
OLD=D+'/old-controls.json'
M='e5ab42d05b891e39f356ba754d6b190f7b034cad';MT='692c4c20b5714f2a889e74ec76c55338cfce6603'
OLD_CANON='aa6745582393a57601a5a215efc0b27f58df373a';OLD_CT='81a3644cbd13ceb0e0b00961fcdef7059f8646f3'
OLD_HELPER='246c56639c9040018415219f203e41f2070e6739'
FORMATTED_V1={'commit':'e2c06144ba5352bed430f815bce0973006345aa9','tree':'36abc6cbb59cd410586a1f6a809098649fa220cb'}
NORMALIZED_V2={'commit':'057f9d254e72b9b4ea7118c803394faff1006c6f','tree':'68e2e3d61130dc0e9fb95c6d756e0aca0169fd2c'}
FAILED_FRESH='scripts/r88-corrected-root/fresh-v1-failure.json'
FAILED_PIN={'bytes':4446,'sha256':'36d37e5994003d10daaf47be5e19706842bf9ad5fe083f101b3d95f6705ac0ed'}
CANON_V2='8973931060e66f2ab0b95d0a00552d02863a542f';CANON_V2_TREE='8dc3055c1b3f0f7d8c9f4d961db5d4ddbedff396'
GPU_CALIBRATION_V2={
 'crates/tria-wgpu/tests/r88_gpu_depth_resolve_support/mod.rs':({'bytes':24798,'sha256':'f74c341da31eeeb34ede6402025fcd8bcac832f2c85e9965c2dc62df17690e81'},{'bytes':26073,'sha256':'c26f94542b949beb01059898f77c58ef34172ded1b13447f764a05d97617f132'}),
 'scripts/r88-gpu-depth-resolve/verify.py':({'bytes':15859,'sha256':'e02a6c9b0c45b344c4574298f373a3c17ee5d3d2096ddc86751a05fccde2d2ea'},{'bytes':25193,'sha256':'6ae171a5d8ae83e79ad0e0ec11a940ae32eb3e552fb126c6b483d91bd29a7739'}),
}
NATIVE=('short-zero','short-turn','short-return','long-zero','long-loop-sampled','long-turn','long-mid','long-return','ref-repeat-mid','ref-hold-mid','ref-hold-end','ref-repeat-turn','ref-short-hold','short-mid','static','single')
COMMON=['builtin','builtin-animated','initial','long-zero','long-mid','long-return','short-late','single','none','fresh']
DESIRED=['builtin-deny','builtin-animated-deny','repeat-mid','hold-mid','wrong-clip','out-of-range','wrong-expected','no-op','invalid-mode','invalid-expected','negative-clip','fractional-clip','oversize-clip','nan-clip','infinite-clip','short-hold','stale-clip','long-hold-return','back-ping-mid','hold-end','repeat-end','back-ping-end','short-hold-late','none-deny']
WIRES=['r88-no-clips.glb','r88-one-clip.glb','r88-two-clips.glb']
NAMES_NATIVE={'native/'+f'native-{n}.{s}' for n in NATIVE for s in ('rgba','json')}|{'native/'+n for n in WIRES}|{'native/oracle.json','native/native-static.glb'}
NAMES_BROWSER_OLD={f'raw/{v}-{n}.{s}' for v in ('desktop','mobile')for n in COMMON for s in ('rgba','json')}|{f'raw/{v}-none.glb'for v in ('desktop','mobile')}
NAMES_BROWSER={f'raw/{v}-{n}.{s}' for v in ('desktop','mobile')for n in COMMON+DESIRED for s in ('rgba','json')}|{f'raw/{v}-{n}.glb'for v in ('desktop','mobile')for n in ('none','none-deny')}
META={'source-preflight.json','prior-old-controls.json','rustc.txt','cargo.txt','node.txt','npm.txt','wasm-bindgen.txt','pages.build.stdout','pages.build.stderr','pages.build.exit','studio-pages.build.json','Tria-Studio.html','pages-files.json','expected-host.json','origin.json','native.stdout','native.stderr','native.exit','native-origin.json','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','old-controls-join.json','postflight.json','runner.exit'}
assert len(NAMES_NATIVE)==37 and len(NAMES_BROWSER_OLD)==42 and len(NAMES_BROWSER)==140 and len(META)==29
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
ENV={**os.environ,'GIT_NO_LAZY_FETCH':'1'}
def need(ok,msg):
 if not ok:raise AssertionError(msg)
def strict(b):
 def pairs(xs):
  d={}
  for k,v in xs:need(k not in d,'duplicate JSON '+k);d[k]=v
  return d
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in()).throw(ValueError(x)))
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env=ENV)
def read(path):
 need(path.is_file() and not path.is_symlink() and path.resolve()==path,'regular exact file '+str(path));return path.read_bytes()
def save(path,d):
 with path.open('x',encoding='utf-8')as f:json.dump(d,f,sort_keys=True,indent=2);f.write('\n')
def identity(r,sha,tree,parents):
 need(re.fullmatch('[0-9a-f]{40}',sha) and re.fullmatch('[0-9a-f]{40}',tree),'bound actual source SHA')
 b=git(r,'cat-file','commit',sha);head=b.split(b'\n\n',1)[0].splitlines()
 need(head[0]==b'tree '+tree.encode() and [x.decode()[7:]for x in head if x.startswith(b'parent ')]==parents and sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==sha,'raw exact ordered parent '+sha)
def listed(r):return set(git(r,'ls-files','-z').decode().rstrip('\0').split('\0'))
def source(r,clean):
 src=read(r/SOURCE);p=strict(src);ob=read(r/OLD);old=strict(ob)
 need(src==git(r,'show','HEAD:'+SOURCE) and ob==git(r,'show','HEAD:'+OLD) and pair(ob)==p['oldControls'],'exact tracked owner controls')
 need(p['schema']=='tria-r88-studio-clip-preview-corrected-source-v1' and p['acceptedMain']=={'commit':M,'tree':MT} and old['schema']=='tria-r88-studio-clip-preview-admitted-old-v1','scope source exact')
 h,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();n,f,c=(p[k]for k in ('normalized','preformat','canonical'))
 need(h==os.environ['GITHUB_SHA'],'actual helper checkout');identity(r,h,t,[n['commit']])
 need(n==NORMALIZED_V2 and p['formattedV1']==FORMATTED_V1 and p['priorFailedFresh']==FAILED_PIN,'exact normalized V2 doc-only recovery and failed original pin')
 identity(r,n['commit'],n['tree'],[FORMATTED_V1['commit']]);identity(r,FORMATTED_V1['commit'],FORMATTED_V1['tree'],[f['commit']]);identity(r,f['commit'],f['tree'],[c['commit']])
 doc='crates/tria-wgpu/tests/r88_gpu_depth_resolve_api.rs';comment=b'/// Type-check the explicit Full4 minimum-depth capture signature.\n'
 before=git(r,'show',FORMATTED_V1['commit']+':'+doc);after=git(r,'show',n['commit']+':'+doc)
 need(git(r,'diff','--name-status','--no-renames',FORMATTED_V1['commit'],n['commit'])==('M\t'+doc+'\n').encode() and pair(before)=={'bytes':437,'sha256':'7e76933d336b732b78458e6e137c8e5e4e0edc4acb2ff8e99d4a47576d657272'} and pair(after)=={'bytes':504,'sha256':'f29286ff7f453bb1d48fc3042c64349de345d4a300a0bef91d70b925a6025da0'} and after.count(comment)==1 and after.replace(comment,b'',1)==before,'exact literal doc repair outside complete Studio input closure')
 fail_raw=read(r/FAILED_FRESH);failed=strict(fail_raw)
 need(pair(fail_raw)==FAILED_PIN and fail_raw==git(r,'show','HEAD:'+FAILED_FRESH) and failed['actualSuccess'] is False and failed['studio']['noActualStudioObservation'] is True and failed['studio']['noStudioOriginal'] is True and failed['web']['actualNewWebBuild'] is False,'prior genuine V1 failure retained; no prior Studio runtime exists')
 need(c=={'commit':CANON_V2,'tree':CANON_V2_TREE},'effective exact calibrated test-only canonical V2')
 identity(r,CANON_V2,CANON_V2_TREE,[OLD_CANON]);identity(r,OLD_CANON,OLD_CT,[M])
 need(git(r,'diff','--name-status','--no-renames',OLD_CANON,CANON_V2).decode().splitlines()==['M\t'+name for name in GPU_CALIBRATION_V2],'only two calibrated GPU fixture paths differ from V1')
 for name,(before,after) in GPU_CALIBRATION_V2.items():
  need(pair(git(r,'show',OLD_CANON+':'+name))==before and pair(git(r,'show',CANON_V2+':'+name))==after,'exact approved earlier/current GPU fixture bytes '+name)
 need(git(r,'rev-parse',M+'^{tree}').decode().strip()==MT,'exact accepted main')
 if clean:need(not git(r,'status','--porcelain','--untracked-files=no'),'no tracked source change before Web producer')
 need(old['source']['helper']==OLD_HELPER and old['source']['canonical']==OLD_CANON and old['source']['canonicalTree']==OLD_CT and old['source']['acceptedMain']==M,'exact admitted earlier old source')
 need(old['provider']['run']==52366770775 and old['provider']['job']==161972336406 and old['provider']['artifact']==18078774008 and old['independentReceipt']=={'bytes':30888,'sha256':'96fb862497150b11987e342f7f9d134deabcf817b9cfb5f6cc41d7fee65ced8a'},'exact prior actual independent admission')
 need(len(old['all99Members'])==99 and set(old['retainedRaw'])==NAMES_NATIVE|NAMES_BROWSER_OLD and all(old['all99Members'][x]==v for x,v in old['retainedRaw'].items()),'prior whole99 and retained79 pins')
 for name,rec in old['frozenCanonicalFiles'].items():
  need(pair(git(r,'show',c['commit']+':'+name))==rec,'effective test-only canonical retains exact Studio fixture/product bytes '+name)
 for name,rec in p['ownerFiles'].items():
  b=read(r/name);need(pair(b)==rec and b==git(r,'show',FORMATTED_V1['commit']+':'+name)==git(r,'show',n['commit']+':'+name)==git(r,'show','HEAD:'+name),'exact normalized V1 and V2 owner file '+name)
 sys.path.insert(0,str(r/'scripts'))
 from artifact_inputs import input_snapshot
 inputs=input_snapshot(r,listed(r),'studio')
 need(inputs==p['studioInputs'],'complete normalized Studio compiler closure')
 for name,d in inputs['files'].items():
  b=read(r/name);need(H(b)==d and b==git(r,'show',FORMATTED_V1['commit']+':'+name)==git(r,'show',n['commit']+':'+name)==git(r,'show','HEAD:'+name),'exact V1 and V2 current source closure '+name)
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB']
 need(run>old['provider']['run'] and attempt>0 and job=='fresh-web','actual single shared fresh host')
 host={'commit':h,'tree':t,'buildCommit':h,'buildTree':t,'runId':run,'attempt':attempt,'job':job}
 return {'schema':'tria-r88-studio-corrected-source-preflight-v1','host':host,'normalized':n,'formattedV1':FORMATTED_V1,'priorFailedFresh':FAILED_PIN,'preformat':f,'canonical':c,'acceptedMain':p['acceptedMain'],'studioInputCount':len(inputs['files']),'studioInputSha256':inputs['sha256'],'ownerFiles':p['ownerFiles'],'sourcePin':pair(src),'oldControlsPin':pair(ob),'oldActualIndependentlyAdmitted':True,'allStudioSourceBytesExact':True},p,old,ob
def pre(r,e):
 info,p,old,ob=source(r,True);save(e/'source-preflight.json',info)
 with (e/'prior-old-controls.json').open('xb')as f:f.write(ob)
def binding(r,pages,e):
 info,p,old,ob=source(r,True)
 need(strict(read(e/'source-preflight.json'))==info and read(e/'prior-old-controls.json')==ob,'same source before and after sole fresh Pages build')
 from artifact_inputs import verify_binding
 from build_pages import collect_pages_static,validate_landing,verify_output
 from package import project,validate_studio,STUDIO
 names={n for n,_ in project(r)};need(read(e/'pages.build.exit')==b'0\n','actual one builder zero')
 bb=read(e/'studio-pages.build.json');record=strict(bb);studio=pages/'studio/index.html';sb=read(studio)
 verify_binding(r,names,'studio',record,{STUDIO:studio})
 static=collect_pages_static(r,names);verify_output(static,pages,validate_landing(static))
 need(len(static)==35 and record['mode']=='fresh_build' and record['inputs']==p['studioInputs'],'fresh actual immutable source binding')
 embedded=validate_studio(studio);need(embedded==record['embedded_wasm_sha256'],'literal actual embedded WASM')
 rows={x.relative_to(pages).as_posix():pair(read(x))for x in sorted(pages.rglob('*')) if x.is_file()}
 need(len(rows)==37 and rows['.nojekyll']==pair(b'') and all(rows[n]==pair(b)for n,b in static.items()),'actual all37 Pages source/static/Studio bytes')
 built={**pair(sb),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':embedded,'inputCount':len(record['inputs']['files']),'inputSha256':record['inputs']['sha256']}
 out=read(e/'pages.build.stdout').decode();last=out.rfind('\n{');need(last>=0,'actual build receipt stdout')
 receipt=strict(out[last+1:]);need(receipt=={'files':37,'static_files':35,'studio_bytes':built['bytes'],'studio_sha256':built['sha256'],'studio_embedded_wasm_sha256':embedded,'studio_binding_sha256':H(bb)},'actual sole fresh build receipt exact')
 host=info['host'];origin={'schema':'tria-r88-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'compileOrigin':{k:host[k]for k in ('runId','attempt','job')},'studio':built}
 save(e/'expected-host.json',host);save(e/'origin.json',origin)
 save(e/'pages-files.json',{'schema':'tria-r88-studio-corrected-pages-files-v1','host':host,'files':rows,'studio':built,'buildReceipt':receipt,'oneFreshBuild':True})
 with (e/'Tria-Studio.html').open('xb')as f:f.write(sb)
def collect_raw(e):
 dirs=[e/'native',e/'raw'];out={}
 for d in dirs:
  need(d.is_dir() and not d.is_symlink() and d.resolve()==d,'current raw directory')
  for x in d.iterdir():out[x.relative_to(e).as_posix()]=pair(read(x))
 need(set(out)==NAMES_NATIVE|NAMES_BROWSER and len(out)==177,'exact current 37 native +140 browser raw')
 return out
def corrected_receipt(e,info):
 need(read(e/'native.exit')==b'0\n' and read(e/'actual.exit')==b'0\n' and read(e/'guard.exit')==b'0\n' and not read(e/'actual.stderr') and not read(e/'guard.stderr'),'actual native/browser/strict observer zero, no errors')
 h=strict(read(e/'expected-host.json'));o=strict(read(e/'origin.json'));raw=read(e/'actual.json');a=strict(raw);receipt=strict(read(e/'receipt.json'))
 need(h==info['host'] and {k:receipt['source'][k]for k in h}==h and {k:a['source'][k]for k in h}==h,'same actual fresh source identity')
 need(receipt['classification']=='observed_local_clip_preview_policies' and receipt['allExact'] is True and receipt['actualTargetLanes']==2 and receipt['browserEvidenceFiles']==140 and receipt['noJs']==2 and receipt['raw']==pair(raw),'exact corrected frozen guard receipt')
 need(a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and a['playwright']=='1.62.1','actual genuine desired browser')
 need(receipt['native']=={'files':37,'completeCpuRgba':16,'completeNativeSceneJson':16,'nativeReferenceOnly':True,'manualMotionSameClockAndCamera':True,'samePosePixelReferences':True,'defaultPingPongUnchanged':True,'exactUnrelatedDocumentAndBindings':True,'animatedStaticExportDenied':True,'zeroClipStaticExport':True},'exact native default/manual independent reference result')
 need([v['view']for v in receipt['views']]==['desktop','mobile'] and len(receipt['views'])==2,'genuine both desired viewport lanes')
 for v,view in zip(receipt['views'],('desktop','mobile'),strict=True):
  need(v=={'view':view,'actualTarget':True,'completeRows':34,'rawFiles':70,'actualTypedDenials':15,'actualTrustedPolicyChanges':7,'defaultPingPongRetained':True,'sameClockAllThreeModes':True,'clipSwitchAndFreshReset':True,'staticAndSingleRetained':True,'animatedStaticExportDenied':True,'inactivePreviewHidden':True,'noClipInspectorTabToSpeedActual':True,'noClipNavigationNoRender':True},'actual scoped current route '+view)
 need(o['schema']=='tria-r88-studio-build-origin-v1' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:h[k]for k in ('runId','attempt','job')} and o['source']=={'commit':h['commit'],'tree':h['tree']} and receipt['studio']==a['source']['built']==o['studio'],'actual current fresh origin join')
 page=strict(read(e/'pages-files.json'));need(page['host']==h and page['oneFreshBuild'] is True and page['studio']==o['studio'] and len(page['files'])==37 and page['files']['studio/index.html']==pair(read(e/'Tria-Studio.html')) and o['studio']['bindingSha256']==H(read(e/'studio-pages.build.json')),'archive actual fresh output joins')
 return receipt
def old_join(e,old):
 current=collect_raw(e);prior=old['retainedRaw']
 need(set(prior)==NAMES_NATIVE|NAMES_BROWSER_OLD and len(prior)==79 and all(current[x]==v for x,v in prior.items()),'all79 complete old raw exact, no pixel tolerance')
 new=set(current)-set(prior);need(new==NAMES_BROWSER-NAMES_BROWSER_OLD and len(new)==98,'only intended desired additional raw paths')
 return {'schema':'tria-r88-studio-corrected-old-controls-join-v1','priorOriginal':old['provider'],'priorIndependentReceipt':old['independentReceipt'],'currentRawFiles':177,'literalRetainedNative':37,'literalRetainedBrowser':42,'literalRetainedTotal':79,'newBrowserRaw':98,'allRetainedLiteral':True,'noTolerance':True,'currentRaw':current,'newRaw':{n:current[n]for n in sorted(new)}}
def post(r,e):
 info,p,old,ob=source(r,True);need(strict(read(e/'source-preflight.json'))==info and read(e/'prior-old-controls.json')==ob,'same immutable source post-observation')
 rec=corrected_receipt(e,info);join=old_join(e,old)
 save(e/'old-controls-join.json',join)
 save(e/'postflight.json',{'schema':'tria-r88-studio-corrected-postflight-v1','source':info,'observedReceipt':pair(read(e/'receipt.json')),'oldJoin':pair(read(e/'old-controls-join.json')),'browserRaw':rec['browserEvidenceFiles'],'allRetainedLiteral':True,'sameSourceAndFreshStudio':True})
def hard(r,e):
 info,p,old,ob=source(r,False)
 need(strict(read(e/'source-preflight.json'))==info and read(e/'prior-old-controls.json')==ob,'Studio source exact after shared Web producer')
 rec=corrected_receipt(e,info);need(strict(read(e/'old-controls-join.json'))==old_join(e,old),'same all79 old and current177 join')
 postflight=strict(read(e/'postflight.json'))
 need(postflight=={'schema':'tria-r88-studio-corrected-postflight-v1','source':info,'observedReceipt':pair(read(e/'receipt.json')),'oldJoin':pair(read(e/'old-controls-join.json')),'browserRaw':140,'allRetainedLiteral':True,'sameSourceAndFreshStudio':True},'exact completed postflight')
 need(read(e/'runner.exit')==b'0\n','actual complete observer zero')
 expected=NAMES_NATIVE|NAMES_BROWSER|META|{'SHA256SUMS'}
 actual={x.relative_to(e).as_posix():x for x in e.rglob('*')if x.is_file() or x.is_symlink()}
 need(set(actual)==expected and len(actual)==207,'exact full corrected artifact inventory 207')
 lines=read(e/'SHA256SUMS').decode().splitlines();sums={}
 for line in lines:
  m=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_.\-/]+)',line);need(m is not None and m[2]not in sums,'unique full manifest row');sums[m[2]]=m[1]
 need(set(sums)==expected-{'SHA256SUMS'} and list(sums)==sorted(sums) and len(sums)==206 and all(H(read(actual[n]))==v for n,v in sums.items()),'actual whole206 digest rows')
 print('R88_STUDIO_CORRECTED_HARD_PASS native=37 browser=140 retained=79 new=98 manifest=206 archive=207')
def main():
 a=argparse.ArgumentParser();a.add_argument('mode',choices=['pre','binding','post','hard']);a.add_argument('--root',type=Path,required=True);a.add_argument('--evidence',type=Path,required=True);a.add_argument('--pages',type=Path)
 x=a.parse_args();r=x.root.resolve();e=x.evidence.resolve()
 if x.mode=='pre':pre(r,e)
 elif x.mode=='binding':need(x.pages is not None,'actual Pages path');binding(r,x.pages.resolve(),e)
 elif x.mode=='post':post(r,e)
 else:hard(r,e)
if __name__=='__main__':main()
