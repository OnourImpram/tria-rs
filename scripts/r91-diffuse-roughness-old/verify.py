#!/usr/bin/env python3
"""Strict actual old R91 API red + healthy full images + exact current adjacent R90 proof."""
import base64,hashlib,json,os,pathlib,re,sys
import oracle
P=pathlib.Path('scripts/r91-diffuse-roughness-old')
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
METHOD='render_with_diffuse_roughness'
API='crates/tria-render/tests/r91_diffuse_roughness_api.rs'
API_PIN={"bytes":310,"sha256":"2336f2c2fa2cf57ad1ad2e2c4aedf51adacb71acf2183b7882a80f4321e4bac9"}
TARGET='r91_diffuse_roughness_api'
PRIOR_PIN={"bytes":310197,"sha256":"cbb4e01021661f6d474af8abddb8511c539fe1ac9f81bea74dde1140eb670806"}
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
 need((start,end,col)==(262,291,20) and line=='    let _ = target.render_with_diffuse_roughness(frame, &[], 1);','exact method span source')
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
 need(s['file_name'] in (API,'tests/r91_diffuse_roughness_api.rs'),'exact workspace- or crate-relative fixture path')
 need((s['byte_start'],s['byte_end'],s['line_start'],s['line_end'],s['column_start'],s['column_end'])==(start,end,6,6,col,col+len(METHOD)),'actual exact method byte/line/column span')
 need(s['text']==[{'text':line,'highlight_start':col,'highlight_end':col+len(METHOD)}] and s['expansion']is None,'exact unclipped structured source text')
 err=stderr.decode()
 need('test result:'not in err and b'test result:'not in stdout and 'Running tests/'not in err,'old api compile only, no runtime')
 # Structured errors above are exhaustive. Cargo emits its own final failure status.
 need(err.count('could not compile \x60tria-render\x60 (test "r91_diffuse_roughness_api") due to 1 previous error')==1,'actual Cargo sole failure summary')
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
   rows.append(f'R91_DIFFUSE_ROUGHNESS_LEGACY case=legacy-{n} workers={w} attachments=exact')
   if not oracle.persp(n):rows.append(f'R91_DIFFUSE_ROUGHNESS_LEGACY case=legacy-baked-{n} workers={w} attachments=exact')
  for n in ('standard-lambert','ordinary-ibl','invalid-camera'):
   rows.append(f'R91_DIFFUSE_ROUGHNESS_LEGACY case=legacy-{n} workers={w} attachments=exact')
 rows.append('R91_DIFFUSE_ROUGHNESS_LEGACY_TERMINAL cases=36 baked=34 changed=31 neutral=5 controls=3 constructors=4 uv=2 raw_buffers=292')
 need(len(rows)==147,'frozen 147 own markers')
 return rows
def self_test():
 # Explicit synthetic parser controls: never represented as provider/runtime.
 api="//! Separate additive API compile sentinel, no desired public type imports.\nuse tria_render::{Frame, SoftwareFramebuffer};\n\n/// Compile-only probe of the new exact native method.\npub fn probe(target: &mut SoftwareFramebuffer, frame: &Frame) {\n    let _ = target.render_with_diffuse_roughness(frame, &[], 1);\n}\n".encode()
 line=api.decode().splitlines()[5]
 workspace='/home/runner/work/tria-rs/tria-rs'
 primary={'is_primary':True,'file_name':'tests/r91_diffuse_roughness_api.rs','byte_start':262,'byte_end':291,'line_start':6,'line_end':6,'column_start':20,'column_end':49,'text':[{'text':line,'highlight_start':20,'highlight_end':49}],'expansion':None}
 msg={'reason':'compiler-message','target':{'name':TARGET,'kind':['test'],'src_path':workspace+'/'+API},'manifest_path':workspace+'/crates/tria-render/Cargo.toml','message':{'level':'error','code':{'code':'E0599'},'message':f'no method named \x60{METHOD}\x60 found for mutable reference \x60&mut SoftwareFramebuffer\x60 in the current scope','spans':[primary]}}
 done={'reason':'build-finished','success':False}
 pack=lambda rows:('\n'.join(json.dumps(x)for x in rows)+'\n').encode()
 err=b'error: could not compile \x60tria-render\x60 (test "r91_diffuse_roughness_api") due to 1 previous error\n'
 compile_red(pack([msg,done]),err,b'101\n',api,workspace)
 compile_red(pack([{**msg,'message':{**msg['message'],'spans':[{**primary,'file_name':API}]}},done]),err,b'101\n',api,workspace)
 names='r91_legacy_diffuse_and_independent_baked_controls';target='r91_diffuse_roughness_legacy';wanted=want_old()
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
 reject('compile-unrelated-path',lambda:compile_red(pack([{**msg,'message':{**msg['message'],'spans':[{**primary,'file_name':'other/tests/r91_diffuse_roughness_api.rs'}]}},done]),err,b'101\n',api,workspace))
 reject('compile-wrong-target-path',lambda:compile_red(pack([{**msg,'target':{**msg['target'],'src_path':workspace+'/not-tria/'+API}},done]),err,b'101\n',api,workspace))
 reject('compile-wrong-manifest-path',lambda:compile_red(pack([{**msg,'manifest_path':workspace+'/Cargo.toml'},done]),err,b'101\n',api,workspace))
 reject('compile-wrong-text',lambda:compile_red(pack([{**msg,'message':{**msg['message'],'spans':[{**primary,'text':[{'text':line[:-1],'highlight_start':20,'highlight_end':49}]}]}},done]),err,b'101\n',api,workspace))
 reject('compile-actual-green',lambda:compile_red(pack([msg,{**done,'success':True}]),err,b'101\n',api,workspace))
 reject('runtime-missing-marker',lambda:named(log(wanted[:-1]),en,b'0\n',names,target,wanted))
 reject('runtime-extra-marker',lambda:named(log([*wanted,'unexpected']),en,b'0\n',names,target,wanted))
 reject('runtime-nocapture-attachment',lambda:named(log(wanted).replace(('test '+names+' ... ok').encode(),('test '+names+' ... '+wanted[0]).encode()),en,b'0\n',names,target,wanted))
 need(len(bad)==11,'eleven synthetic negatives')
 print('R91_DIFFUSE_ROUGHNESS_PARSER_PURE_PASS negatives=11 actual_runtime=false')
def main(E):
 def read(n):return (E/n).read_bytes()
 def lit(n,b):need(read(n)==b,'actual literal '+n)
 lit('parser-pure.log',b'R91_DIFFUSE_ROUGHNESS_PARSER_PURE_PASS negatives=11 actual_runtime=false\n')
 expected=strict((P/'oracle-expected.json').read_bytes());model=oracle.self_test();actual=strict(read('pure-oracle.json'))
 need(actual==model and set(expected)==set(model),'exact independent frozen model')
 for k,r in model.items():
  need(r.keys()==expected[k].keys() and all(v==expected[k][n] if n!='margin'else v>.001 and abs(v-expected[k][n])<1e-10 for n,v in r.items()),'literal frozen chart '+k)
 observed=oracle.verify(E/'primary')
 need(observed['actualOldRaw']==584 and observed['actualDesiredRaw']==0 and observed['allActualProfilesWorkersExact'] and observed['analyticModel']==model,'actual all 584 own old raw; no actual desired call')
 prior_bytes=(P/'prior-r90.json').read_bytes();need(pair(prior_bytes)==PRIOR_PIN,'prior actual corrected scope compact digest')
 prior=strict(prior_bytes)
 need(prior['schema']=='tria-r91-retained-r90-admitted-corrected-scope-v1' and (prior['run'],prior['job'],prior['artifact'])==(52436246849,162208073105,18108842029) and prior['priorScopedActualConclusion']=='success' and prior['priorOriginalOldFailurePreserved'] is True and prior['priorTypedAtomicDenials']==108 and prior['priorRawCount']==1456 and prior['crcMembers']==1503 and prior['manifestMembers']==1502 and prior['normalized']=='76c710779c18ab2c6422e6368e3d9e380597da2f','exact previously admitted scoped origin, original R90 old failure kept')
 retained=prior['raw'];rr=E/'retained-r90'
 need(set(retained)=={p.relative_to(rr).as_posix()for p in rr.rglob('*')if p.is_file()}and len(retained)==1456,'all current actual adjacent raw paths, no extras')
 for n,v in retained.items():need(pair((rr/n).read_bytes())==v,'complete current R90 raw literal prior '+n)
 need(sum(v['bytes']for v in retained.values())==24003712,'exact R90 raw bytes')
 cmds=['fetch\tcargo +1.101.0 fetch --locked --manifest-path crates/tria-render/Cargo.toml '];markers={};compiler={}
 for p in ('debug','release'):
  cmd='cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml'+(' --release'if p=='release'else '')
  phases=[
   ('api','r91_diffuse_roughness_api',None,None),
   ('legacy','r91_diffuse_roughness_legacy','r91_legacy_diffuse_and_independent_baked_controls',want_old()),
   ('r90-legacy','r90_screen_absorption_legacy','r90_legacy_screen_refraction_and_baked_absorption_controls',prior['markers'][p]['r90_legacy_screen_refraction_and_baked_absorption_controls']),
   ('r90-desired','r90_screen_absorption_desired','r90_desired_screen_refraction_absorption_and_atomic_admission',prior['markers'][p]['r90_desired_screen_refraction_absorption_and_atomic_admission'])]
  markers[p]={}
  for phase,target,name,expected in phases:
   label=p+'/'+phase
   suffix=' --no-run --message-format=json'if phase=='api'else ' -- '+name+' --exact --show-output --test-threads=1'
   cmds.append(label+'\t'+cmd+' --test '+target+suffix+' ')
   if phase=='api':
    compiler[p]=compile_red(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),pathlib.Path(API).read_bytes(),os.environ['GITHUB_WORKSPACE'])
   else:
    if phase=='r90-legacy':need(len(expected)==113,'prior exact R90 legacy markers')
    if phase=='r90-desired':need(len(expected)==169,'prior exact R90 desired markers')
    markers[p][name]=named(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),name,target,expected)
 need(markers['debug']==markers['release'] and sum(map(len,markers['debug'].values()))==429,'all current exact 147 own + 282 adjacent markers/profile')
 lit('commands.txt',('\n'.join(cmds)+'\n').encode());lit('fetch.exit',b'0\n');lit('runner.exit',b'0\n');lit('status-after.txt',b'')
 for n in ('base-source.sha256','source.sha256','helper-pins.sha256','official-source.json','prior-r90.json'):lit(n,(P/n).read_bytes())
 rows=[]
 for l in read('helper-pins.sha256').decode().splitlines():
  h,n=l.split('  ',1);need(H(pathlib.Path(n).read_bytes())==h,'exact current helper '+n);rows.append(n+': OK')
 lit('helper-check.txt',('\n'.join(rows)+'\n').encode())
 lit('official-source-replay.txt',base64.b64decode((P/'official-source-replay.b64').read_bytes().strip(),validate=True))
 lit('source-check-after.json',read('source-check-before.json'))
 src=strict(read('source-check-before.json'));host=strict(read('host.json'))
 need(src['schema']=='tria-r91-diffuse-roughness-old-source-v1'and src['baseRows']==345 and src['canonicalRows']==350 and src['fixtureRows']==4 and src['crossOwnerRows']==1 and src['crossOwnerSource']=={'crates/tria-geometry/tests/r91_ply_connectivity.rs':'07493fc655edec0e5be2d9b445c573148307d3b92a359ec44a8a23e1320fde8d'} and src['allCurrentGitAndDiskExact']is True and src['priorSourceAllLiteral']is True and src['helper']['commit']==host['GITHUB_SHA'] and src['baseSource']==pair(read('base-source.sha256')) and src['canonicalSource']==pair(read('source.sha256')),'exact hosted direct source before and after')
 need(host['GITHUB_JOB']=='r91-diffuse-roughness-old'and host['RUNNER_OS']=='Linux'and host['RUNNER_ARCH']=='X64'and int(host['GITHUB_RUN_ID'])>52436246849 and int(host['GITHUB_RUN_ATTEMPT'])>0,'new exact hosted job')
 need(read('rustc.txt').startswith(b'rustc 1.101.0 ')and read('cargo.txt').startswith(b'cargo 1.101.0 '),'exact native toolchain')
 metadata={'helper-pins.sha256','helper-check.txt','base-source.sha256','source.sha256','official-source.json','prior-r90.json','source-check-before.json','source-check-after.json','official-source-replay.txt','pure-oracle.json','parser-pure.log','host.json','rustc.txt','cargo.txt','commands.txt','status-after.txt','runner.exit','verified.json','verify.stderr'}
 capture={'fetch.'+e for e in ('exit','stdout','stderr')}|{f'{p}/{phase}.{e}'for p in ('debug','release')for phase in ('api','legacy','r90-legacy','r90-desired')for e in ('exit','stdout','stderr')}
 raw={'primary/'+n for n in observed['actualOldRawSha256']}|{'retained-r90/'+n for n in retained}
 paths={p.relative_to(E).as_posix()for p in E.rglob('*')if p.is_file()}
 need(len(metadata)==19 and len(capture)==27 and len(raw)==2040 and paths==metadata|capture|raw and len(paths)==2086,'complete actual unfinalized inventory')
 need(all(not p.is_symlink()for p in E.rglob('*')),'no symlink evidence')
 print(json.dumps({'schema':'tria-r91-diffuse-roughness-old-actual-v1','source':src,'host':host,'actualOldApiBothRed':True,'actualLegacyBothGreen':True,'actualR91DesiredNotRun':True,'actualAdjacentR90BothLegacyAndDesiredGreen':True,'actualR90RawLiteral':1456,'actualR90MarkersPerProfile':282,'priorR90':{k:v for k,v in prior.items()if k not in ('raw','markers')},'priorCompactReceipt':pair(prior_bytes),'observed':observed,'compilerRed':compiler,'markers':markers,'capturePins':{n:pair(read(n))for n in sorted(capture)},'commands':pair(read('commands.txt')),'artifactExpectedMembers':2088},sort_keys=True,indent=2))
if __name__=='__main__':
 if sys.argv[1:]==['--self-test']:self_test()
 else:main(pathlib.Path(sys.argv[1]))
