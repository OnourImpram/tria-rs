#!/usr/bin/env python3
"""Actual corrected API compile and complete R93/R92 raw evidence; no native execution."""
import hashlib,json,os,pathlib,re,sys
P=pathlib.Path('scripts/r93-displacement-corrected')
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import oracle
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
API='crates/tria-render/tests/r93_displacement_api.rs'
TARGET='r93_displacement_api'
OLD_PIN={'bytes':186557,'sha256':'f7035fb0699bca490ff8c2dfbe5987eb6ecadfa9b262227644972901df03e87b'}
PRIOR_PIN={'bytes':279844,'sha256':'88d99230d32d035101b2834cd8008e2ea962a71f5761f6b54f1ae7d93c8e0529'}
LEGACY='r93_legacy_independent_authored_displacement'
DESIRED='r93_desired_displaced_snapshot_and_queries'
ATOMIC='r93_desired_displacement_atomic_denials'
def need(v,why):
 if not v:raise AssertionError(why)
def strict(b):
 def obj(rows):
  d={}
  for k,v in rows:need(k not in d,'duplicate JSON '+k);d[k]=v
  return d
 return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def compile_green(stdout,stderr,rc,api,ws,profile):
 need(rc==b'0\n' and api.count(b'with_displacement_maps')==1,'actual exact API compile success')
 finished=[];errors=[];targets=[]
 for l in stdout.decode().splitlines():
  need(l.startswith('{'),'structured Cargo JSON')
  d=strict(l);reason=d.get('reason')
  if reason=='build-finished':finished.append(d['success'])
  if reason=='compiler-message'and d['message']['level']=='error':errors.append(d)
  if reason=='compiler-artifact'and d['target']['name']==TARGET:targets.append(d)
 need(finished==[True]and not errors and len(targets)==1,'exact API executable and actual successful build')
 row=targets[0];ws=pathlib.PurePosixPath(ws)
 need(ws.is_absolute()and '..'not in ws.parts and row['target']['src_path']==str(ws/API)and row['manifest_path']==str(ws/'crates/tria-render/Cargo.toml')and row['target']['kind']==['test'],'exact actual Cargo target source and manifest')
 # Cargo 1.101.0 emits this integration-test artifact in the target
 # profile's build/tria-render/<unit>/out directory, not deps. The
 # runner supplied this exact CARGO_TARGET_DIR under RUNNER_TEMP.
 temp=pathlib.PurePosixPath(os.environ['RUNNER_TEMP'])
 exe=pathlib.PurePosixPath(row['executable'])
 unit=re.fullmatch(re.escape(TARGET)+r'-([0-9a-f]{16})',exe.name)
 need(profile in ('debug','release') and temp.is_absolute() and '..' not in temp.parts and unit is not None,'exact Cargo runner root, profile and executable hash')
 expected=temp/'r93-displacement-corrected-target'/profile/'build'/'tria-render'/unit[1]/'out'/exe.name
 need(exe==expected and str(exe)==row['executable'] and row['filenames']==[str(exe)],'exact Cargo profile build/out executable and singleton filename')
 expected_target={'name':TARGET,'kind':['test'],'crate_types':['bin'],'src_path':str(ws/API),'edition':'2024','doc':False,'doctest':False,'test':True}
 expected_profile={'opt_level':'0' if profile=='debug' else '3','debuginfo':2 if profile=='debug' else 0,'debug_assertions':profile=='debug','overflow_checks':profile=='debug','test':True}
 need(row['target']==expected_target and row['profile']==expected_profile and row['package_id']=='path+file://'+str(ws/'crates/tria-render')+'#1.0.0' and row['features']==[] and row['fresh'] is False,'exact actual Cargo test target/profile/package metadata')
 e=stderr.decode()
 need('Running tests/'not in e and 'test result:'not in e and b'test result:'not in stdout and not re.search(r'(?m)^error(?:\[|:)',e),'compile-only green, not a desired runtime')
 return {'exit':0,'target':row['target'],'executable':row['executable'],'stdout':pair(stdout),'stderr':pair(stderr)}
def named(stdout,stderr,rc,name,target,expected,filtered):
 need(rc==b'0\n','actual healthy runtime exit '+name)
 e=stderr.decode()
 need(not re.search(r'(?m)^error(?:\[|:)|panicked at|FAILED',e) and e.count('Running tests/')==1 and e.count('Running tests/'+target+'.rs (')==1,'one selected healthy target '+target)
 rows=[l for l in stdout.decode().splitlines() if l]
 need(rows[:4]==['running 1 test','test '+name+' ... ok','successes:','---- '+name+' stdout ----'],'strict actual --show-output header '+name)
 need(rows[-3:-1]==['successes:','    '+name]and re.fullmatch(r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; '+str(filtered)+r' filtered out; finished in [0-9.]+s',rows[-1]) is not None,'actual named result and exact filter count '+name)
 need(rows[4:-3]==expected,'every ordered actual marker '+name)
 return rows[4:-3]
def wants():
 legacy=[f'R93_DISPLACEMENT_LEGACY case={n} workers={w} old_baked_raw=exact'for w in(1,4)for n in oracle.CASES]
 desired=[f'R93_DISPLACEMENT_DESIRED case={n} workers={w} geometry_pixels_queries=exact'for w in(1,4)for n in(*oracle.CASES,'empty')]
 atomic=[f'R93_DISPLACEMENT_DENIAL case={n} typed=exact atomic=exact'for n in oracle.DENIALS]+[f'R93_DISPLACEMENT_ATOMIC workers={w} source_geometry_pixels=exact'for w in(1,4)]
 need([len(legacy),len(desired),len(atomic)]==[50,52,48],'all frozen own markers')
 return legacy,desired,atomic
def synthetic_api_artifact(ws,profile):
 temp=pathlib.PurePosixPath(os.environ['RUNNER_TEMP'])
 unit='0123456789abcdef'
 exe=str(temp/'r93-displacement-corrected-target'/profile/'build'/'tria-render'/unit/'out'/(TARGET+'-'+unit))
 return {'reason':'compiler-artifact','target':{'name':TARGET,'kind':['test'],'crate_types':['bin'],'src_path':ws+'/'+API,'edition':'2024','doc':False,'doctest':False,'test':True},'manifest_path':ws+'/crates/tria-render/Cargo.toml','package_id':'path+file://'+ws+'/crates/tria-render#1.0.0','profile':{'opt_level':'0' if profile=='debug' else '3','debuginfo':2 if profile=='debug' else 0,'debug_assertions':profile=='debug','overflow_checks':profile=='debug','test':True},'features':[],'fresh':False,'filenames':[exe],'executable':exe}
def self_test():
 ws='/home/runner/work/tria-rs/tria-rs'
 api=b'pub fn probe(frame: &Frame) { let _ = frame.with_displacement_maps(&[]); }'
 artifact=synthetic_api_artifact(ws,'debug')
 done={'reason':'build-finished','success':True}
 pack=lambda rows:('\n'.join(json.dumps(x)for x in rows)+'\n').encode()
 compile_green(pack([artifact,done]),b'',b'0\n',api,ws,'debug')
 l,d,a=wants()
 def runtime(name,rows,filtered):
  return ('\n'.join(['running 1 test','test '+name+' ... ok','successes:','---- '+name+' stdout ----',*rows,'successes:','    '+name,f'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; {filtered} filtered out; finished in 0.00s'])+'\n').encode()
 se=b'     Running tests/r93_displacement_desired.rs (/tmp/test)\n'
 named(runtime(DESIRED,d,1),se,b'0\n',DESIRED,'r93_displacement_desired',d,1)
 named(runtime(ATOMIC,a,1),se,b'0\n',ATOMIC,'r93_displacement_desired',a,1)
 bad=[]
 def reject(n,f):
  try:f()
  except (AssertionError,KeyError,TypeError,ValueError):bad.append(n)
  else:raise AssertionError('synthetic negative accepted '+n)
 cg=lambda rows,err=b'',rc=b'0\n',profile='debug':compile_green(pack(rows),err,rc,api,ws,profile)
 reject('wrong-build',lambda:cg([artifact,{**done,'success':False}]))
 reject('missing-executable',lambda:cg([done]))
 reject('wrong-target',lambda:cg([{**artifact,'target':{**artifact['target'],'name':'other'}},done]))
 reject('wrong-source',lambda:cg([{**artifact,'target':{**artifact['target'],'src_path':'/tmp/forged.rs'}},done]))
 reject('wrong-manifest',lambda:cg([{**artifact,'manifest_path':ws+'/Cargo.toml'},done]))
 reject('wrong-profile',lambda:cg([artifact,done],profile='release'))
 reject('compile-not-runtime',lambda:cg([artifact,done],err=b'Running tests/\n'))
 reject('extra-compiler-error',lambda:cg([artifact,{'reason':'compiler-message','message':{'level':'error'}},done]))
 nd=lambda rows,filtered:named(runtime(DESIRED,rows,filtered),se,b'0\n',DESIRED,'r93_displacement_desired',d,1)
 reject('missing-desired-marker',lambda:nd(d[:-1],1))
 reject('extra-desired-marker',lambda:nd(d+['extra'],1))
 reject('old-not-desired',lambda:nd(l,1))
 reject('denial-not-desired',lambda:nd(a,1))
 reject('wrong-filter-count',lambda:nd(d,0))
 need(len(bad)==13,'all 13 pure parser negatives')
 print('R93_DISPLACEMENT_CORRECTED_PARSER_PURE_PASS negatives=13 actual_runtime=false')
def path_repair_self_test():
 # Additional pure negatives for the exact newly interpreted path grammar.
 ws='/home/runner/work/tria-rs/tria-rs';api=b'frame.with_displacement_maps(&[])'
 done={'reason':'build-finished','success':True}
 pack=lambda a:('\n'.join(json.dumps(x)for x in (a,done))+'\n').encode()
 for profile in ('debug','release'):
  compile_green(pack(synthetic_api_artifact(ws,profile)),b'',b'0\n',api,ws,profile)
 a=synthetic_api_artifact(ws,'debug');exe=a['executable']
 def change_path(v):return {**a,'executable':v,'filenames':[v]}
 changes=[
  ('wrong-target-root',change_path(exe.replace('r93-displacement-corrected-target','other-target'))),
  ('wrong-profile-path',change_path(exe.replace('/debug/','/release/'))),
  ('wrong-build-crate',change_path(exe.replace('/build/tria-render/','/build/other/'))),
  ('wrong-unit',change_path(exe.replace('/0123456789abcdef/','/0123456789abcdef0/'))),
  ('unit-filename-mismatch',change_path(exe.replace(TARGET+'-0123456789abcdef',TARGET+'-1123456789abcdef'))),
  ('wrong-output-directory',change_path(exe.replace('/out/','/deps/'))),
  ('extra-filename',{**a,'filenames':[exe,exe+'.other']}),
  ('wrong-package',{**a,'package_id':a['package_id'].replace('tria-render','other')}),
  ('wrong-profile-metadata',{**a,'profile':{**a['profile'],'debug_assertions':False}}),
  ('wrong-test-metadata',{**a,'target':{**a['target'],'test':False}}),
 ]
 rejected=[]
 for name,bad in changes:
  try:compile_green(pack(bad),b'',b'0\n',api,ws,'debug')
  except (AssertionError,KeyError,TypeError,ValueError):rejected.append(name)
  else:raise AssertionError('malformed executable or metadata accepted '+name)
 need(len(rejected)==10,'exact ten repair-specific negatives')
 print('R93_DISPLACEMENT_ARCHIVED_CARGO_PATH_REPAIR_PURE_PASS negatives=10 actual_runtime=false')
def main(E):
 def read(n):return (E/n).read_bytes()
 def lit(n,b):need(read(n)==b,'literal '+n)
 lit('parser-pure.log',b'R93_DISPLACEMENT_CORRECTED_PARSER_PURE_PASS negatives=13 actual_runtime=false\n')
 lit('pure-oracle.json',(P/'expected.json').read_bytes())
 need(strict(read('pure-oracle.json'))==oracle.self_test(),'exact frozen analytic oracle')
 oldb=(P/'prior-r93-old.json').read_bytes();priorb=(P/'prior-r92.json').read_bytes()
 need(pair(oldb)==OLD_PIN and pair(priorb)==PRIOR_PIN,'exact admitted original old and adjacent compact pins')
 old=strict(oldb);prior=strict(priorb)
 need(old['schema']=='tria-r93-cpu-displacement-old-admitted-compact-v1'and (old['run'],old['job'],old['artifact'])==(52502667841,162428590128,18136308097)and old['terminal']=='SUCCESS'and old['members']==2170 and old['manifestMembers']==2169 and old['archive']=={'bytes':666149,'sha256':'87f209099203109818cd3a478fca21156d756fb91a3245a95fa17a0c7887e7ab'}and old['independentReceipt']=={'bytes':1024599,'sha256':'5359e8668aa07074c94889f3dbee4af8a2b0b537968ccce3e59b371795266519'}and old['actualR93DesiredNotRun']is True and old['currentRawCount']==600 and old['currentRawBytes']==7166880 and old['priorR92']==pair(priorb)and old['priorR92RawLiteral']==1520 and old['priorR92MarkersPerProfile']==382,'exact admitted actual old; no desired runtime')
 need(all(q['exit']==101 and q['code']=='E0599'and (q['primarySpan']['byte_start'],q['primarySpan']['byte_end'],q['primarySpan']['line_start'])==(196,218,6)for q in old['oldCompiler'].values())and set(old['oldCompiler'])=={'debug','release'},'old genuine failed compile separately preserved')
 need(prior['schema']=='tria-r93-retained-r92-current-actual-compact-v1'and (prior['run'],prior['job'],prior['artifact'])==(52484151986,162366078842,18127883977)and prior['crcMembers']==3131 and prior['manifestMembers']==3130 and prior['currentRawCount']==1520 and prior['currentRawBytes']==24903680 and prior['soleSourceRepair']['literalInverse']is True and prior['priorHistoricalR91NotRerun']is True,'exact previously admitted R92 actual')
 observed={}
 for profile in ('debug','release'):
  legacy=oracle.observed(E/'primary'/profile,'legacy');desired=oracle.observed(E/'desired'/profile,'desired')
  oracle.join(E/'primary'/profile,E/'desired'/profile)
  need(len(legacy)==300 and len(desired)==162,'all current own 462 raw per profile')
  for n,v in legacy.items():need(pair(read('primary/'+profile+'/'+n))==old['oldRaw']['primary/'+profile+'/'+n],'old actual legacy geometry and attachment literal '+n)
  observed[profile]={'legacy':legacy,'desired':desired}
 need(observed['debug']==observed['release']and len(old['oldRaw'])==600 and set(old['oldRaw'])=={f'primary/{p}/{n}'for p,v in observed.items()for n in v['legacy']},'all current profile raw parity and600 prior original paths')
 raw=prior['currentRaw'];rr=E/'retained-r92'
 need(len(raw)==1520 and set(raw)=={p.relative_to(rr).as_posix()for p in rr.rglob('*')if p.is_file()}and sum(v['bytes']for v in raw.values())==24903680,'all adjacent current exact raw')
 for n,v in raw.items():need(pair((rr/n).read_bytes())==v,'adjacent R92 actual literal '+n)
 cmds=['fetch\tcargo +1.101.0 fetch --locked --manifest-path crates/tria-render/Cargo.toml '];markers={};compiler={};capture={'fetch.'+e for e in ('exit','stdout','stderr')}
 l,d,a=wants()
 for p in ('debug','release'):
  cmd='cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml'+(' --release'if p=='release'else '')
  phases=[('api',TARGET,None,None,0),('legacy','r93_displacement_legacy',LEGACY,l,0),('desired','r93_displacement_desired',DESIRED,d,1),('atomic','r93_displacement_desired',ATOMIC,a,1),('r92-legacy','r92_ibl_occlusion_legacy','r92_legacy_scalar_ibl_occlusion_and_baked_controls',prior['actualMarkers'][p]['legacy'],0),('r92-desired','r92_ibl_occlusion_desired','r92_desired_ibl_occlusion_and_atomic_admission',prior['actualMarkers'][p]['desired'],0)]
  markers[p]={}
  for phase,target,name,want,filtered in phases:
   label=p+'/'+phase
   suffix=' --no-run --message-format=json'if phase=='api'else ' -- '+name+' --exact --show-output --test-threads=1'
   cmds.append(label+'\t'+cmd+' --test '+target+suffix+' ')
   capture.update(label+'.'+e for e in ('exit','stdout','stderr'))
   if phase=='api':compiler[p]=compile_green(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),pathlib.Path(API).read_bytes(),os.environ['GITHUB_WORKSPACE'],p)
   else:
    need(len(want)=={'legacy':50,'desired':52,'atomic':48,'r92-legacy':141,'r92-desired':241}[phase],'exact marker count '+phase)
    markers[p][name]=named(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),name,target,want,filtered)
    if phase in ('legacy','r92-legacy','r92-desired'):
     need(markers[p][name]==old['oldMarkers'][p][name],'exact old actual retained marker stream')
 need(markers['debug']==markers['release']and sum(map(len,markers['debug'].values()))==532 and len(cmds)==13 and len(capture)==39,'complete532 markers/profile and13 actual commands')
 lit('commands.txt',('\n'.join(cmds)+'\n').encode());lit('fetch.exit',b'0\n');lit('runner.exit',b'0\n');lit('status-after.txt',b'')
 names=('helper-pins.sha256','base-source.sha256','canonical-source.sha256','historical-source.sha256','preformat-source.sha256','normalized-source.sha256','preformat-changes.json','formatter-origin.json','official-source.json','prior-r93-old.json','prior-r92.json')
 for n in names:lit(n,(P/n).read_bytes())
 checks=[]
 for line in read('helper-pins.sha256').decode().splitlines():
  h,n=line.split('  ',1);need(H(pathlib.Path(n).read_bytes())==h,'exact owner helper file '+n);checks.append(n+': OK')
 lit('helper-check.txt',('\n'.join(checks)+'\n').encode())
 off=strict(read('official-source.json'));need(off['tar']==old['officialInner'],'exact previous current official tar')
 lit('official-source-replay.txt',(json.dumps({'tar':off['tar'],'modules':off['modules']},sort_keys=True,separators=(',',':'))+'\n').encode())
 lit('source-check-after.json',read('source-check-before.json'));src=strict(read('source-check-before.json'));host=strict(read('host.json'))
 need(src['schema']=='tria-r93-cpu-displacement-corrected-source-v1'and (src['baseRows'],src['canonicalRows'],src['preformatRows'],src['normalizedRows'])==(359,365,366,366)and src['priorOldHelper']==old['helper'] and src['helper']['commit']==host['GITHUB_SHA'] and src['canonical']==old['canonical']and src['allCurrentGitAndDiskExact']is True and src['formatterOrigin']==pair(read('formatter-origin.json'))and src['normalizedSource']==pair(read('normalized-source.sha256')),'exact actual normalized source before/after')
 need(host['GITHUB_JOB']=='r93-displacement-corrected'and host['RUNNER_OS']=='Linux'and host['RUNNER_ARCH']=='X64'and int(host['GITHUB_RUN_ID'])>52502667841 and int(host['GITHUB_RUN_ATTEMPT'])>0,'genuine new hosted job')
 need(read('rustc.txt').startswith(b'rustc 1.101.0 ')and read('cargo.txt').startswith(b'cargo 1.101.0 '),'actual pinned toolchain')
 metadata=set(names)|{'helper-check.txt','source-check-before.json','source-check-after.json','official-source-replay.txt','pure-oracle.json','parser-pure.log','host.json','rustc.txt','cargo.txt','commands.txt','status-after.txt','runner.exit','verified.json','verify.stderr'}
 rawpaths={f'primary/{p}/{n}'for p,v in observed.items()for n in v['legacy']}|{f'desired/{p}/{n}'for p,v in observed.items()for n in v['desired']}|{'retained-r92/'+n for n in raw}
 paths={p.relative_to(E).as_posix()for p in E.rglob('*')if p.is_file()}
 need(len(metadata)==25 and len(rawpaths)==2444 and paths==metadata|capture|rawpaths and len(paths)==2508 and all(not p.is_symlink()for p in E.rglob('*')),'complete artifact prefinal inventory2508')
 print(json.dumps({'schema':'tria-r93-cpu-displacement-corrected-actual-v1','source':src,'host':host,'actualApiBothGreenCompileOnly':True,'actualLegacyBothGreen':True,'actualDesiredAndAtomicBothGreen':True,'actualR93LegacyRawLiteral':600,'actualDesiredRaw':324,'actualTypedDenials':92,'actualR92BothLegacyDesiredGreen':True,'actualR92RawLiteral':1520,'actualMarkersPerProfile':532,'priorR93Old':{k:v for k,v in old.items()if k not in ('oldRaw','oldMarkers','oldCaptures')},'priorR93OldCompact':pair(oldb),'priorR92':{k:v for k,v in prior.items()if k not in ('currentRaw','actualMarkers')},'priorR92Compact':pair(priorb),'observed':observed,'compilerGreen':compiler,'markers':markers,'capturePins':{n:pair(read(n))for n in sorted(capture)},'commands':pair(read('commands.txt')),'artifactExpectedMembers':2510},sort_keys=True,indent=2))
if __name__=='__main__':
 if sys.argv[1:]==['--self-test']:self_test()
 elif sys.argv[1:]==['--path-repair-self-test']:path_repair_self_test()
 else:main(pathlib.Path(sys.argv[1]))
