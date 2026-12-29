#!/usr/bin/env python3
"""Strict actual old R92 API red + complete healthy images + exact adjacent R91 proof."""
import base64,hashlib,json,os,pathlib,re,sys
sys.path.insert(0,str(pathlib.Path('scripts/r92-ibl-occlusion').resolve()))
import oracle
P=pathlib.Path('scripts/r92-ibl-occlusion-old')
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
METHOD='render_with_ibl_occlusion'
API='crates/tria-render/tests/r92_ibl_occlusion_api.rs'
API_PIN={"bytes":308,"sha256":"82a518819d476e8525309950de4135f8298ab55cbe0c0fe0eb62a960f0de3bbf"}
TARGET='r92_ibl_occlusion_api'
PRIOR_PIN={"bytes":339658,"sha256":"2f52d08ba6429e09414f0cefea5141174d6ceab28865b9c3b60199417effe058"}
def need(v,why):
 if not v:raise AssertionError(why)
def strict(b):
 def obj(rows):
  d={}
  for k,v in rows:need(k not in d,'duplicate JSON '+k);d[k]=v
  return d
 return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def compile_red(stdout,stderr,rc,api,workspace):
 need(rc==b'101\n'and pair(api)==API_PIN,'actual expected red exit and exact sentinel source')
 line=api.decode().splitlines()[5];start=api.index(METHOD.encode());end=start+len(METHOD);col=line.index(METHOD)+1
 need((start,end,col)==(264,289,20) and line=='    let _ = target.render_with_ibl_occlusion(frame, &[], 1);','exact method span source')
 errors=[];finished=[];artifacts=[]
 for l in stdout.decode().splitlines():
  need(l.startswith('{'),'only structured Cargo compiler output')
  d=strict(l)
  if d.get('reason')=='build-finished':finished.append(d['success'])
  if d.get('reason')=='compiler-artifact':artifacts.append(d['target']['name'])
  if d.get('reason')=='compiler-message'and d['message']['level']=='error':errors.append(d)
 need(finished==[False]and TARGET not in artifacts and len(errors)==1,'one structured old missing-method error and no executable')
 d=errors[0];m=d['message']; workspace=pathlib.PurePosixPath(workspace)
 need(workspace.is_absolute()and '..'not in workspace.parts,'exact absolute Cargo workspace')
 need(d['target']['src_path']==str(workspace/API)and d['manifest_path']==str(workspace/'crates/tria-render/Cargo.toml'),'exact Cargo target source and owning manifest')
 need(d['target']['name']==TARGET and d['target']['kind']==['test'] and m['code']['code']=='E0599' and m['message']==f'no method named \x60{METHOD}\x60 found for mutable reference \x60&mut SoftwareFramebuffer\x60 in the current scope','sole exact E0599 new method missing')
 spans=[s for s in m['spans']if s['is_primary']]
 need(len(spans)==1,'one primary exact method')
 s=spans[0]
 need(s['file_name'] in (API,'tests/r92_ibl_occlusion_api.rs'),'exact workspace- or crate-relative fixture path')
 need((s['byte_start'],s['byte_end'],s['line_start'],s['line_end'],s['column_start'],s['column_end'])==(start,end,6,6,col,col+len(METHOD)),'actual exact method byte/line/column span')
 need(s['text']==[{'text':line,'highlight_start':col,'highlight_end':col+len(METHOD)}] and s['expansion']is None,'exact unclipped structured source text')
 err=stderr.decode()
 need('test result:'not in err and b'test result:'not in stdout and 'Running tests/'not in err,'old api compile only, no runtime')
 # Structured errors above are exhaustive. Cargo emits its own final failure status.
 need(err.count('could not compile \x60tria-render\x60 (test "r92_ibl_occlusion_api") due to 1 previous error')==1,'actual Cargo sole failure summary')
 return {'exit':101,'code':'E0599','primarySpan':s,'stdout':pair(stdout),'stderr':pair(stderr)}
def named(stdout,stderr,rc,name,target,expected):
 need(rc==b'0\n','actual named runtime exit '+name)
 e=stderr.decode()
 need(not re.search(r'(?m)^error(?:\[|:)|panicked at|FAILED',e) and e.count('Running tests/')==1 and e.count('Running tests/'+target+'.rs (')==1,'one selected healthy cargo target '+target)
 # --show-output is pinned in the command receipt; isolate exact harness
 # ordering instead of silently filtering malformed or unknown log rows.
 rows=[l for l in stdout.decode().splitlines()if l]
 need(rows[:4]==['running 1 test','test '+name+' ... ok','successes:','---- '+name+' stdout ----'],'strict show-output header '+name)
 need(rows[-3:-1]==['successes:','    '+name]and re.fullmatch(r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s',rows[-1])is not None,'strict actual success summary '+name)
 need(rows[4:-3]==expected,'every exact ordered actual marker '+name)
 return rows[4:-3]
def want_old():
 rows=[]
 for w in (1,4):
  for n in oracle.CASES:
   rows.append(f'R92_IBL_OCCLUSION_LEGACY case=legacy-{n} workers={w} attachments=exact')
   if not oracle.persp(n):rows.append(f'R92_IBL_OCCLUSION_LEGACY case=legacy-baked-{n} workers={w} attachments=exact')
   if n in ('diffuse-quarter','spec-grazing-smooth'):rows.append(f'R92_IBL_OCCLUSION_LEGACY case=legacy-physical-baked-{n} workers={w} attachments=exact')
  for n in ('no-ibl','invalid-camera'):
   rows.append(f'R92_IBL_OCCLUSION_LEGACY case=legacy-{n} workers={w} attachments=exact')
 rows.append('R92_IBL_OCCLUSION_LEGACY_TERMINAL cases=34 baked=32 physical_baked=2 changed=24 neutral=10 controls=2 raw_buffers=280')
 need(len(rows)==141,'frozen 141 actual own markers')
 return rows
def self_test():
 # Explicit synthetic parser controls: never represented as provider/runtime.
 api="//! Separate compile-only witness for the additive native indirect AO operation.\nuse tria_render::{Frame, SoftwareFramebuffer};\n\n/// This method is absent on the exact old product.\npub fn probe(target: &mut SoftwareFramebuffer, frame: &Frame) {\n    let _ = target.render_with_ibl_occlusion(frame, &[], 1);\n}\n".encode()
 line=api.decode().splitlines()[5]
 workspace='/home/runner/work/tria-rs/tria-rs'
 primary={'is_primary':True,'file_name':'tests/r92_ibl_occlusion_api.rs','byte_start':264,'byte_end':289,'line_start':6,'line_end':6,'column_start':20,'column_end':45,'text':[{'text':line,'highlight_start':20,'highlight_end':45}],'expansion':None}
 msg={'reason':'compiler-message','target':{'name':TARGET,'kind':['test'],'src_path':workspace+'/'+API},'manifest_path':workspace+'/crates/tria-render/Cargo.toml','message':{'level':'error','code':{'code':'E0599'},'message':f'no method named \x60{METHOD}\x60 found for mutable reference \x60&mut SoftwareFramebuffer\x60 in the current scope','spans':[primary]}}
 done={'reason':'build-finished','success':False}
 pack=lambda rows:('\n'.join(json.dumps(x)for x in rows)+'\n').encode()
 err=b'error: could not compile \x60tria-render\x60 (test "r92_ibl_occlusion_api") due to 1 previous error\n'
 compile_red(pack([msg,done]),err,b'101\n',api,workspace)
 compile_red(pack([{**msg,'message':{**msg['message'],'spans':[{**primary,'file_name':API}]}},done]),err,b'101\n',api,workspace)
 names='r92_legacy_scalar_ibl_occlusion_and_baked_controls';target='r92_ibl_occlusion_legacy';wanted=want_old()
 log=lambda r:('\n'.join(['running 1 test','test '+names+' ... ok','successes:','---- '+names+' stdout ----',*r,'successes:','    '+names,'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s'])+'\n').encode()
 en=('     Running tests/'+target+'.rs (/tmp/test)\n').encode()
 named(log(wanted),en,b'0\n',names,target,wanted)
 bad=[]
 def reject(label,f):
  try:f()
  except (AssertionError,KeyError,ValueError):bad.append(label)
  else:raise AssertionError('synthetic negative incorrectly accepted '+label)
 reject('compile-wrong-code',lambda:compile_red(pack([{**msg,'message':{**msg['message'],'code':{'code':'E0432'}}},done]),err,b'101\n',api,workspace))
 reject('compile-other-error',lambda:compile_red(pack([msg,msg,done]),err,b'101\n',api,workspace))
 reject('compile-wrong-span',lambda:compile_red(pack([{**msg,'message':{**msg['message'],'spans':[{**primary,'column_start':21}]}},done]),err,b'101\n',api,workspace))
 reject('compile-unrelated-path',lambda:compile_red(pack([{**msg,'message':{**msg['message'],'spans':[{**primary,'file_name':'other/tests/r92_ibl_occlusion_api.rs'}]}},done]),err,b'101\n',api,workspace))
 reject('compile-wrong-target-path',lambda:compile_red(pack([{**msg,'target':{**msg['target'],'src_path':workspace+'/not-tria/'+API}},done]),err,b'101\n',api,workspace))
 reject('compile-wrong-manifest-path',lambda:compile_red(pack([{**msg,'manifest_path':workspace+'/Cargo.toml'},done]),err,b'101\n',api,workspace))
 reject('compile-wrong-text',lambda:compile_red(pack([{**msg,'message':{**msg['message'],'spans':[{**primary,'text':[{'text':line[:-1],'highlight_start':20,'highlight_end':45}]}]}},done]),err,b'101\n',api,workspace))
 reject('compile-actual-green',lambda:compile_red(pack([msg,{**done,'success':True}]),err,b'101\n',api,workspace))
 reject('runtime-missing-marker',lambda:named(log(wanted[:-1]),en,b'0\n',names,target,wanted))
 reject('runtime-extra-marker',lambda:named(log([*wanted,'unexpected']),en,b'0\n',names,target,wanted))
 reject('runtime-nocapture-attachment',lambda:named(log(wanted).replace(('test '+names+' ... ok').encode(),('test '+names+' ... '+wanted[0]).encode()),en,b'0\n',names,target,wanted))
 need(len(bad)==11,'eleven synthetic negatives')
 print('R92_IBL_OCCLUSION_PARSER_PURE_PASS negatives=11 actual_runtime=false')
def main(E):
 def read(n):return (E/n).read_bytes()
 def lit(n,b):need(read(n)==b,'actual literal '+n)
 lit('parser-pure.log',b'R92_IBL_OCCLUSION_PARSER_PURE_PASS negatives=11 actual_runtime=false\n')
 expected=strict(pathlib.Path('scripts/r92-ibl-occlusion/expected.json').read_bytes());model=oracle.self_test();actual=strict(read('pure-oracle.json'))
 need(actual==model and set(expected)==set(model),'exact independent frozen model')
 for k,r in model.items():
  need(r.keys()==expected[k].keys() and all(v==expected[k][n] if n!='margin'else v>.006 and abs(v-expected[k][n])<1e-10 for n,v in r.items()),'literal frozen chart '+k)
 observed=oracle.verify(E/'primary')
 need(observed['actualOldRaw']==560 and observed['actualDesiredRaw']==0 and observed['allActualProfilesWorkersExact'] and observed['analyticModel']==model,'all 560 old raw, no desired call')
 prior_bytes=(P/'prior-r91.json').read_bytes();need(pair(prior_bytes)==PRIOR_PIN,'prior actual corrected compact literal')
 prior=strict(prior_bytes)
 need(prior['schema']=='tria-r92-retained-r91-admitted-corrected-scope-v1' and (prior['run'],prior['job'],prior['artifact'])==(52457578184,162278576473,18118950015) and prior['scopeConclusion']=='success' and prior['priorTypedAtomicDenials']==324 and prior['priorRawCount']==1552 and prior['crcMembers']==3066 and prior['manifestMembers']==3065 and prior['normalized']=='0fcb0f198f3a6fd2eff02341a44e7ed19f1e5ebb' and prior['priorR91OldBoth101']is True,'prior independent admitted exact actual R91')
 need(prior['independentReceipt']=={'bytes':589369,'sha256':'e2eda439627706481dc90f7b16b4e490fd6d944da10ca48b799ec5d80b5acf29'}and prior['priorR91OldLiteral']['independentReceipt']=={'bytes':410719,'sha256':'5e6b91faad260e0521e362bbb7c54bba9a23c6a0c23625a6f1d96258d5e043a7'}and prior['priorR90Historical']['independentReceipt']=={'bytes':649782,'sha256':'bcb76144df3bb283dbf931c578e4b60c1a9eb865abc2719c49d71f930c48e976'}and prior['priorR90LiteralInBothOldAndCorrected']is prior['priorR90NoFurtherRuntime']is True,'preserved old R91 and historical R90 admitted scopes without redundant runtime')
 retained=prior['raw'];rr=E/'retained-r91'
 need(set(retained)=={p.relative_to(rr).as_posix()for p in rr.rglob('*')if p.is_file()}and len(retained)==1552,'all current actual adjacent raw paths, no extras')
 for n,v in retained.items():need(pair((rr/n).read_bytes())==v,'complete current R91 raw literal prior '+n)
 need(sum(v['bytes']for v in retained.values())==25427968,'exact adjacent R91 raw bytes')
 cmds=['fetch\tcargo +1.101.0 fetch --locked --manifest-path crates/tria-render/Cargo.toml '];markers={};compiler={}
 for p in ('debug','release'):
  cmd='cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml'+(' --release'if p=='release'else '')
  phases=[
   ('api','r92_ibl_occlusion_api',None,None),
   ('legacy','r92_ibl_occlusion_legacy','r92_legacy_scalar_ibl_occlusion_and_baked_controls',want_old()),
   ('r91-legacy','r91_diffuse_roughness_legacy','r91_legacy_diffuse_and_independent_baked_controls',prior['markers'][p]['r91_legacy_diffuse_and_independent_baked_controls']),
   ('r91-desired','r91_diffuse_roughness_desired','r91_desired_diffuse_roughness_and_atomic_admission',prior['markers'][p]['r91_desired_diffuse_roughness_and_atomic_admission'])]
  markers[p]={}
  for phase,target,name,expected in phases:
   label=p+'/'+phase
   suffix=' --no-run --message-format=json'if phase=='api'else ' -- '+name+' --exact --show-output --test-threads=1'
   cmds.append(label+'\t'+cmd+' --test '+target+suffix+' ')
   if phase=='api':
    compiler[p]=compile_red(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),pathlib.Path(API).read_bytes(),os.environ['GITHUB_WORKSPACE'])
   else:
    if phase=='r91-legacy':need(len(expected)==147,'prior exact R91 legacy147 markers')
    if phase=='r91-desired':need(len(expected)==243,'prior exact R91 desired243 markers')
    markers[p][name]=named(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),name,target,expected)
 need(markers['debug']==markers['release'] and sum(map(len,markers['debug'].values()))==531,'all current exact 141 own +390 adjacent markers/profile')
 lit('commands.txt',('\n'.join(cmds)+'\n').encode());lit('fetch.exit',b'0\n');lit('runner.exit',b'0\n');lit('status-after.txt',b'')
 for n in ('base-source.sha256','source.sha256','fixture-pins.json','cross-owner-pins.json','helper-pins.sha256','official-source.json','prior-r91.json'):lit(n,(P/n).read_bytes())
 rows=[]
 for l in read('helper-pins.sha256').decode().splitlines():
  h,n=l.split('  ',1);need(H(pathlib.Path(n).read_bytes())==h,'exact current helper '+n);rows.append(n+': OK')
 lit('helper-check.txt',('\n'.join(rows)+'\n').encode())
 lit('official-source-replay.txt',base64.b64decode((P/'official-source-replay.b64').read_bytes().strip(),validate=True))
 lit('source-check-after.json',read('source-check-before.json'))
 src=strict(read('source-check-before.json'));host=strict(read('host.json'));cross=strict(read('cross-owner-pins.json'))
 need(src['schema']=='tria-r92-ibl-occlusion-old-source-v1'and src['baseRows']==351 and src['canonicalRows']==355+len(cross) and src['ownFixtureRows']==6 and src['ownFocusedRows']==4 and src['crossOwnerRows']==len(cross)and src['crossOwnerSource']==cross and src['allCurrentGitAndDiskExact']is True and src['priorSourceAllLiteral']is True and src['helper']['commit']==host['GITHUB_SHA'] and src['baseSource']==pair(read('base-source.sha256')) and src['canonicalSource']==pair(read('source.sha256'))and src['fixturePins']==pair(read('fixture-pins.json'))and src['crossOwnerPins']==pair(read('cross-owner-pins.json')),'exact actual source before/after')
 need(host['GITHUB_JOB']=='r92-ibl-occlusion-old'and host['RUNNER_OS']=='Linux'and host['RUNNER_ARCH']=='X64'and int(host['GITHUB_RUN_ID'])>52457578184 and int(host['GITHUB_RUN_ATTEMPT'])>0,'new exact hosted job')
 need(read('rustc.txt').startswith(b'rustc 1.101.0 ')and read('cargo.txt').startswith(b'cargo 1.101.0 '),'actual native toolchain')
 metadata={'helper-pins.sha256','helper-check.txt','base-source.sha256','source.sha256','fixture-pins.json','cross-owner-pins.json','official-source.json','prior-r91.json','source-check-before.json','source-check-after.json','official-source-replay.txt','pure-oracle.json','parser-pure.log','host.json','rustc.txt','cargo.txt','commands.txt','status-after.txt','runner.exit','verified.json','verify.stderr'}
 capture={'fetch.'+e for e in ('exit','stdout','stderr')}|{f'{p}/{phase}.{e}'for p in ('debug','release')for phase in ('api','legacy','r91-legacy','r91-desired')for e in ('exit','stdout','stderr')}
 raw={'primary/'+n for n in observed['actualOldRawSha256']}|{'retained-r91/'+n for n in retained}
 paths={p.relative_to(E).as_posix()for p in E.rglob('*')if p.is_file()}
 need(len(metadata)==21 and len(capture)==27 and len(raw)==2112 and paths==metadata|capture|raw and len(paths)==2160,'complete actual unfinalized inventory')
 need(all(not p.is_symlink()for p in E.rglob('*')),'no symlink evidence')
 print(json.dumps({'schema':'tria-r92-ibl-occlusion-old-actual-v1','source':src,'host':host,'actualOldApiBothRed':True,'actualLegacyBothGreen':True,'actualR92DesiredNotRun':True,'actualAdjacentR91BothLegacyAndDesiredGreen':True,'actualR91RawLiteral':1552,'actualR91MarkersPerProfile':390,'priorR91':{k:v for k,v in prior.items()if k not in ('raw','markers')},'priorCompactReceipt':pair(prior_bytes),'observed':observed,'compilerRed':compiler,'markers':markers,'capturePins':{n:pair(read(n))for n in sorted(capture)},'commands':pair(read('commands.txt')),'artifactExpectedMembers':2162},sort_keys=True,indent=2))
if __name__=='__main__':
 if sys.argv[1:]==['--self-test']:self_test()
 else:main(pathlib.Path(sys.argv[1]))
