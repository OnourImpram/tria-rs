#!/usr/bin/env python3
"""Genuine corrected compile-only and named raw native observations; strict archived old joins."""
import hashlib,json,os,pathlib,re,sys
P=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(P))
import oracle,raw_guard
H=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:{'bytes':len(b),'sha256':H(b)}
TARGET='r96_flat_shading_api'
API='crates/tria-render/tests/'+TARGET+'.rs'
LEGACY='r96_legacy_indexed_flat_shading_reference_panels'
DESIRED='r96_desired_indexed_flat_shading_complete_panels'
ATOMIC='r96_desired_indexed_flat_shading_atomic_denials'
PROFILES=('debug','release')
RETAINED=(('r95-legacy', 'r95_view_depth_fog_legacy', 'r95_legacy_view_depth_fog_reference_panels', 0, 64), ('r95-desired', 'r95_view_depth_fog_desired', 'r95_desired_view_depth_fog_complete_panels', 1, 66), ('r95-atomic', 'r95_view_depth_fog_desired', 'r95_desired_view_depth_fog_atomic_denials', 1, 136))
OLD_PIN={'bytes': 284035, 'sha256': 'fa43159fcd8125d0ba482548710a8122af3cc3ff760b171332de2641b49425b0'}
PRIOR_PIN={'bytes': 164387, 'sha256': '262491cfaadd516b34686fadd77624c6b369e1a7232f50b2fc17a9d83b71d02a'}
CARRY_PIN={'bytes': 4537, 'sha256': '8b5b4a7844639caf1936ae3f0b3e5f1f8874fcc56940986d8b3ae22206f088e9'}
def need(v,why):
 if not v:raise AssertionError(why)
def strict(b):
 def obj(rows):
  d={}
  for k,v in rows:need(k not in d,'duplicate JSON '+k);d[k]=v
  return d
 return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite JSON')))
def canonical_abs(p):
 q=pathlib.PurePosixPath(p)
 need(q.is_absolute() and q.as_posix()==p and '..'not in q.parts,'exact absolute canonical path')
 return q
def compile_green(stdout,stderr,rc,api,ws,profile,target_root):
 need(rc==b'0\n' and api.count(b'render_with_flat_shading')==1,'actual API compile success')
 finished=[];errors=[];targets=[]
 for l in stdout.decode().splitlines():
  need(l.startswith('{'),'only structured Cargo JSON');d=strict(l);reason=d.get('reason')
  if reason=='build-finished':finished.append(d['success'])
  if reason=='compiler-message'and d['message']['level']=='error':errors.append(d)
  if reason=='compiler-artifact'and d['target']['name']==TARGET:targets.append(d)
 need(finished==[True] and not errors and len(targets)==1,'one actual API executable, successful build, no errors')
 row=targets[0];ws=canonical_abs(ws);root=canonical_abs(target_root)
 need(row['target']=={'kind':['test'],'crate_types':['bin'],'name':TARGET,'src_path':str(ws/API),'edition':'2024','doc':False,'doctest':False,'test':True} and row['manifest_path']==str(ws/'crates/tria-render/Cargo.toml') and row['package_id']=='path+file://'+str(ws/'crates/tria-render')+'#1.0.0','exact actual Cargo target/source/package/manifest')
 expected={'opt_level':'0','debuginfo':2,'debug_assertions':True,'overflow_checks':True,'test':True}if profile=='debug'else{'opt_level':'3','debuginfo':0,'debug_assertions':False,'overflow_checks':False,'test':True}
 need(profile in PROFILES and row['profile']==expected,'exact actual profile metadata')
 exe=canonical_abs(row['executable'])
 m=re.fullmatch(re.escape(TARGET)+r'-([0-9a-f]{16})',exe.name)
 need(m is not None and row['filenames']==[row['executable']],'exact singleton executable filename')
 # Cargo on earlier actual jobs emitted build/tria-render/<unit>/out rather
 # than deps. The unit hash must equal the executable suffix for this route.
 deps=root/profile/'deps';build=root/profile/'build'/'tria-render'/m[1]/'out'
 need(exe.parent in(deps,build),'exact admitted executable root/profile/unit')
 err=stderr.decode()
 need('Running tests/'not in err and 'test result:'not in err and b'test result:'not in stdout and not re.search(r'(?m)^error(?:\[|:)',err),'compile-only, no runtime')
 return {'exit':0,'target':row['target'],'profile':row['profile'],'manifest':row['manifest_path'],'package':row['package_id'],'executable':row['executable'],'filenames':row['filenames'],'stdout':pin(stdout),'stderr':pin(stderr)}
def named(stdout,stderr,rc,name,target,expected,filtered):
 need(rc==b'0\n','actual healthy runtime exit '+name)
 e=stderr.decode()
 need(not re.search(r'(?m)^error(?:\[|:)|panicked at|FAILED',e)and e.count('Running tests/')==1 and e.count('Running tests/'+target+'.rs (')==1,'one selected healthy target '+target)
 rows=[l for l in stdout.decode().splitlines()if l]
 need(rows[:4]==['running 1 test','test '+name+' ... ok','successes:','---- '+name+' stdout ----'],'strict actual --show-output header '+name)
 need(rows[-3:-1]==['successes:','    '+name]and re.fullmatch(r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; '+str(filtered)+r' filtered out; finished in [0-9.]+s',rows[-1])is not None,'actual named terminal result/filter count '+name)
 need(rows[4:-3]==expected,'all ordered actual marker rows '+name)
 return rows[4:-3]
def wants():
 allrows=raw_guard.markers('corrected')
 legacy,desired,atomic=allrows[:34],allrows[34:70],allrows[70:]
 need(legacy==raw_guard.markers('old') and [len(legacy),len(desired),len(atomic)]==[34,36,120],'all frozen own marker partitions')
 need(desired==[f'R96_FLAT_DESIRED case={c} workers={w} face_color_depth_queries=exact'for w in (1,4)for c in(*oracle.C,'empty')],'literal desired marker order')
 need(atomic==[f'R96_FLAT_DENIAL case={n} workers={w} typed=exact atomic_two_targets=exact'for n in raw_guard.DENIALS for w in(1,4)]+[f'R96_FLAT_ATOMIC workers={w} sentinel_and_populated=exact'for w in(1,4)],'literal denial/atomic marker order')
 return legacy,desired,atomic
def self_test():
 ws='/home/runner/work/tria-rs/tria-rs';root='/home/runner/work/_temp/r96-flat-shading-corrected-target';unit='ce022638f1b6c3c4'
 api=pathlib.Path(API).read_bytes()
 exe=root+'/debug/build/tria-render/'+unit+'/out/'+TARGET+'-'+unit
 art={'reason':'compiler-artifact','target':{'kind':['test'],'crate_types':['bin'],'name':TARGET,'src_path':ws+'/'+API,'edition':'2024','doc':False,'doctest':False,'test':True},'manifest_path':ws+'/crates/tria-render/Cargo.toml','package_id':'path+file://'+ws+'/crates/tria-render#1.0.0','profile':{'opt_level':'0','debuginfo':2,'debug_assertions':True,'overflow_checks':True,'test':True},'executable':exe,'filenames':[exe]}
 done={'reason':'build-finished','success':True}
 pack=lambda rows:('\n'.join(json.dumps(x)for x in rows)+'\n').encode()
 cg=lambda rows,err=b'',rc=b'0\n',profile='debug':compile_green(pack(rows),err,rc,api,ws,profile,root)
 cg([art,done])
 def changed_exe(exe):return {**art,'executable':exe,'filenames':[exe]}
 cg([changed_exe(root+'/debug/deps/'+TARGET+'-'+unit),done])
 release=root+'/release/build/tria-render/'+unit+'/out/'+TARGET+'-'+unit
 cg([{**changed_exe(release),'profile':{'opt_level':'3','debuginfo':0,'debug_assertions':False,'overflow_checks':False,'test':True}},done],profile='release')
 l,d,a=wants()
 def run(name,rows,filtered):return ('\n'.join(['running 1 test','test '+name+' ... ok','successes:','---- '+name+' stdout ----',*rows,'successes:','    '+name,f'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; {filtered} filtered out; finished in 0.01s'])+'\n').encode()
 se=b'     Running tests/r96_flat_shading_desired.rs (/tmp/test)\n'
 named(run(DESIRED,d,1),se,b'0\n',DESIRED,'r96_flat_shading_desired',d,1)
 named(run(ATOMIC,a,1),se,b'0\n',ATOMIC,'r96_flat_shading_desired',a,1)
 bad=[]
 def reject(label,fn):
  try:fn()
  except (AssertionError,KeyError,ValueError,TypeError):bad.append(label)
  else:raise AssertionError('synthetic negative accepted '+label)
 for label,row in [('wrong-root',changed_exe(exe.replace(root,'/tmp/x'))),('wrong-unit',changed_exe(exe.replace('/'+unit+'/out/','/0000000000000000/out/'))),('wrong-profile-path',changed_exe(exe.replace('/debug/','/release/'))),('wrong-suffix',changed_exe(exe[:-1])),('wrong-filenames',{**art,'filenames':[exe,exe]}),('wrong-target',{**art,'target':{**art['target'],'name':'other'}}),('wrong-src',{**art,'target':{**art['target'],'src_path':ws+'/wrong.rs'}}),('wrong-kind',{**art,'target':{**art['target'],'kind':['lib']}}),('wrong-package',{**art,'package_id':'other'}),('wrong-manifest',{**art,'manifest_path':ws+'/Cargo.toml'}),('wrong-metadata',{**art,'profile':{**art['profile'],'test':False}})]:
  reject(label,lambda row=row:cg([row,done]))
 reject('extra-api-artifact',lambda:cg([art,art,done]))
 reject('compiler-error',lambda:cg([art,{'reason':'compiler-message','message':{'level':'error'}},done]))
 reject('failed-build',lambda:cg([art,{**done,'success':False}]))
 reject('native-run-not-compile',lambda:cg([art,done],err=se))
 nd=lambda rows,filtered:named(run(DESIRED,rows,filtered),se,b'0\n',DESIRED,'r96_flat_shading_desired',d,1)
 reject('missing-marker',lambda:nd(d[:-1],1))
 reject('extra-marker',lambda:nd(d+['extra'],1))
 reject('legacy-for-desired',lambda:nd(l,1))
 reject('atomic-for-desired',lambda:nd(a,1))
 reject('wrong-filter',lambda:nd(d,0))
 need(len(bad)==20,'all 20 parser negatives')
 print('R96_FLAT_CORRECTED_PARSER_PURE_PASS negatives=20 actual_runtime=false')
def archived():
 oldb=(P/'prior-r96-old.json').read_bytes();priorb=(P/'prior-r95.json').read_bytes()
 need(pin(oldb)==OLD_PIN and pin(priorb)==PRIOR_PIN,'exact old recovery and adjacent actual compact')
 old,prior=map(strict,(oldb,priorb))
 oa=old['actual']
 need(old['schema']=='tria-r96-flat-shading-old-recovery-admitted-compact-v1' and old['terminal']=='SUCCESS' and old['actualHardJoin'] is old['oldApiBothRed'] is old['oldLegacyBothGreen'] is old['oldDesiredNotRun'] is True,'actual CPU recovery scope success, old desired not run')
 need((oa['run'],oa['job'],oa['artifact'],oa['archive'],oa['log'],oa['crcMembers'],oa['manifestRows'])==(52613423679,162809242846,18183717134,{'bytes':375129,'sha256':'1c7ac459fbe8e8e8a55ccd06de180e509d0a62fbe411bd90fb9648bf3a917964'},{'bytes':345575,'sha256':'a78f6580f3a0adf333798daa3f4c7078d7f70c7f12b80d179e8c87d6dc6733cd'},1098,1097) and old['independentReceipt']=={'bytes':561647,'sha256':'f33dcdcca665b4d984991c43f13339784fa8b58eaf2dc29d67a7e7595bfcda37'},'exact independent old actual archive and terminal')
 skip=old['originalV1FailedSharedAndCpuSkipped']
 need(skip['run']==52610350970 and skip['cpuJob']==162799063329 and skip['cpuConclusion']=='SKIPPED per root actual terminal; no runtime or CPU artifact' and skip['sharedJob']==162798662635 and skip['sharedWholeConclusion']=='FAILURE' and skip['failedScope']=='VTK exact one original actual r188 source' and skip['sdkOfficialActualSucceeded'] is skip['sourceStepsSucceededBeforeVtk'] is skip['sameCanonicalSiblingOnlyWorkflowChanged'] is True,'preserve original skipped V1 and failed shared guard, not false success')
 members=old['members'];oldraw=old['oldRaw'];oldcapture=old['oldCapturePins']
 need(type(members)is dict and len(members)==1098 and len({n.casefold()for n in members})==1098 and all(pathlib.PurePosixPath(n).as_posix()==n and not n.startswith('/') and '..'not in pathlib.PurePosixPath(n).parts and type(v)is dict and set(v)=={'bytes','sha256'} and type(v['bytes'])is int and v['bytes']>=0 and re.fullmatch('[0-9a-f]{64}',v['sha256'])for n,v in members.items()),'all independently observed current original archive keys and digest schemas')
 m=''.join(v['sha256']+'  ./'+n+'\n'for n,v in sorted(members.items())if n!='SHA256SUMS').encode()
 need(pin(m)==members['SHA256SUMS']==oa['manifest']=={'bytes':123226,'sha256':'0bc719471021970fc4bd316289a47c504f8785f0f21e067a0d2ca4142522ab40'} and members['verified.json']==oa['formalVerified']=={'bytes':105201,'sha256':'3d8bad6c2b4bca7ad19df354ba5553f1ceffd088e1d1b1b1cecbdf487e164518'} and all(members[k+'.exit']==pin(b'0\n')for k in('runner','verify')) and members['verify.stderr']==pin(b''),'original full manifest reconstruction, formal and both outcomes')
 need(set(oldraw)==raw_guard.names('old') and len(oldraw)==272 and sum(v['bytes']for v in oldraw.values())==4456448 and oldraw=={n.removeprefix('primary/'):v for n,v in members.items()if n.startswith('primary/')},'all 272 original old literal raw')
 need(set(old['oldCompiler'])==set(PROFILES) and len(oldcapture)==33 and oldcapture=={n:v for n,v in members.items()if n.startswith(('debug/','release/','fetch.'))},'complete exact old capture map')
 for p,c in old['oldCompiler'].items():
  span=c['primarySpan']
  need(c['exit']==101 and c['code']=='E0599' and (span['byte_start'],span['byte_end'],span['line_start'],span['line_end'],span['column_start'],span['column_end'])==(256,280,6,6,20,44) and span['file_name']==API and span['is_primary'] is True and c['stdout']==oldcapture[p+'/api.stdout'] and c['stderr']==oldcapture[p+'/api.stderr'] and oldcapture[p+'/api.exit']==pin(b'101\n'),'original actual sole E0599 and span '+p)
 need(prior['schema']=='tria-r96-retained-r95-admitted-scoped-actual-compact-v1' and prior['original']=={'run':52590797854,'job':162731800184,'artifact':18172324810,'terminal':'SUCCESS','archive':{'bytes':526157,'sha256':'72284d7a1fdda3628bedb6be5649aa6d34a824b64f23a145c382e47d5a142516'},'log':{'bytes':590236,'sha256':'90445ca442748ab1af22627acf76052903b8f92d9aac98d5b8d7650054afa488'}} and prior['originalNativeRunnerExit']==prior['originalHostedVerifierExit']==0 and prior['originalCrcMembers']==1548 and prior['originalManifestMembers']==1547 and prior['actualHardJoin'] is True and prior['actualOldRawLiteral']==496 and prior['actualNewDesiredRaw']==272 and prior['actualTypedDenials']==268,'genuine prior R95 corrected current actual both green')
 need(prior['originalIndependentReceipt']=={'bytes':998582,'sha256':'650ee3c49bb1635f539e5c012859602e58907f2c8edeae3cf962e0739de762da'} and prior['originalManifest']=={'bytes':171421,'sha256':'23af8da0bfa983f9280dfbff582e2c42ba0d59e60bbfc9c11e0b77e0c9650f7d'} and prior['originalVerified']=={'bytes':234166,'sha256':'91994848af78bd18d75895e09b25ecec474f581b209e6fe7fd836513551be949'},'exact prior independently admitted R95 fingerprints')
 need(prior['historicalR94Original']['terminal']=='FAILURE' and prior['historicalR94ArchiveOnlySupplement']['terminal']=='SUCCESS' and prior['historicalR94ArchiveOnlySupplement']['noNativeRerun'] is prior['historicalR94NotRerun'] is True,'prior historical R94 original verifier failure and archived-only success preserved, not rerun')
 raw=prior['currentRaw']
 need(len(raw)==768 and sum(v['bytes']for v in raw.values())==12582912 and raw=={n.removeprefix('retained-r95/'):v for n,v in members.items()if n.startswith('retained-r95/')} and old['priorR95Compact']==PRIOR_PIN,'all adjacent raw from both historical original origins')
 old_meta={'SHA256SUMS','base-source.sha256','bound-pins.json','cargo.txt','commands.txt','cross-owner-pins.json','fixture-pins.json','helper-check.txt','helper-pins.sha256','host.json','official-source-replay.txt','official-source.json','parser-pure.log','prior-r95.json','pure-oracle.json','raw-pure.log','runner.exit','rustc.txt','source-check-after.json','source-check-before.json','source.sha256','status-after.txt','verified.json','verify.exit','verify.stderr'}
 need(set(members)==old_meta|set(oldcapture)|{'primary/'+n for n in oldraw}|{'retained-r95/'+n for n in raw},'exact original archive partition')
 for a,b in [('prior-r95.json','prior-r95.json'),('base-source.sha256','base-source.sha256'),('source.sha256','canonical-source.sha256'),('bound-pins.json','old-bound-pins.json'),('fixture-pins.json','fixture-pins.json'),('cross-owner-pins.json','cross-owner-pins.json'),('official-source.json','official-source.json')]:
  need(members[a]==pin((P/b).read_bytes()),'original exact old source/helper '+a)
 for p in PROFILES:
  need(old['oldMarkers'][p][LEGACY]==raw_guard.markers('old') and all(old['oldMarkers'][p][name]==prior['actualMarkers'][p][name] and len(prior['actualMarkers'][p][name])==count for _,_,name,_,count in RETAINED),'all original old/adjacent named marker joins '+p)
 off=strict((P/'official-source.json').read_bytes())
 need(old['official']['priorArtifact']==18182251868 and old['official']['archive']=={'bytes':4489862,'sha256':'37461a0c74d76f3b80afd818219e406b97d2f650fc2ac0c86633e6ffd436d650'} and old['official']['actualOriginalSourceCrossRunDownload'] is old['official']['downloadedOnlyOneOriginalArtifact'] is old['official']['noFreshNpmOrSharedProducer'] is True and old['official']['inner']=={k:off['tar'][k]for k in ('bytes','sha256')} and off['tar']['name']=='three-0.188.0.tgz' and off['tar']['version']=='0.188.0' and old['official']['modules']==off['modules'],'actual previous official dry source provenance')
 return old,prior
def main(E):
 def read(n):return(E/n).read_bytes()
 def lit(n,b):need(read(n)==b,'actual literal '+n)
 lit('parser-pure.log',b'R96_FLAT_CORRECTED_PARSER_PURE_PASS negatives=20 actual_runtime=false\n')
 lit('raw-pure.log',b'R96_FLAT_PURE_ORACLE_PASS panels=17 old=272 corrected=432 negative=8 actual_runtime=false\n')
 lit('pure-oracle.json',(P/'expected.json').read_bytes())
 need(strict(read('pure-oracle.json'))==oracle.plan(),'exact frozen independent oracle')
 primary=E/'primary';files={q.relative_to(primary).as_posix():q.read_bytes()for q in primary.rglob('*')if q.is_file()}
 observed=raw_guard.check('corrected',files)
 need(observed['completeRawCount']==432 and observed['completeRawBytes']==7077888 and observed['expectedMarkersPerProfile']==190 and observed['literalWorkersProfiles'] is True,'all actual own corrected raw')
 old,prior=archived()
 carryb=(P/'carryforward.json').read_bytes();need(CARRY_PIN is not None and pin(carryb)==CARRY_PIN,'exact final effective source-only carry')
 carry=strict(carryb)
 need(carry['schema']=='tria-r96-flat-shading-old-source-carryforward-v1' and carry['oldSourceOnly'] is carry['noRepeatedCPUOldRuntime'] is carry['all390FocusedSourceExact'] is True and carry['priorIndependentActual']==old['independentReceipt'] and carry['focusedSource']==old['actual']['source']['canonicalSource'] and carry['baseSource']==old['actual']['source']['baseSource'],'final sibling corrections do not constitute new CPU old runtime')
 for n,v in old['oldRaw'].items():need(observed['raw'][n]==v,'current literal actual old raw '+n)
 raw=prior['currentRaw'];rr=E/'retained-r95'
 need(set(raw)=={q.relative_to(rr).as_posix()for q in rr.rglob('*')if q.is_file()},'adjacent actual full exact path set')
 for n,v in raw.items():need(pin((rr/n).read_bytes())==v,'actual adjacent R95 current literal '+n)
 leg,des,atom=wants()
 cmds=['fetch\tcargo +1.101.0 fetch --locked --manifest-path crates/tria-render/Cargo.toml '];markers={};compiler={};capture={'fetch.'+e for e in('exit','stdout','stderr')}
 src=strict(read('source-check-before.json'));host=strict(read('host.json'))
 lit('source-check-after.json',read('source-check-before.json'))
 need(set(host)=={'GITHUB_JOB','GITHUB_RUN_ATTEMPT','GITHUB_RUN_ID','GITHUB_SHA','RUNNER_ARCH','RUNNER_OS','GITHUB_WORKSPACE','RUNNER_TEMP','CARGO_TARGET_DIR'} and host['GITHUB_JOB']=='r96-cpu-corrected' and host['RUNNER_OS']=='Linux' and host['RUNNER_ARCH']=='X64' and int(host['GITHUB_RUN_ID'])>52613423679 and int(host['GITHUB_RUN_ATTEMPT'])>0,'new actual corrected hosted scope')
 need(canonical_abs(host['CARGO_TARGET_DIR'])==canonical_abs(host['RUNNER_TEMP'])/'r96-flat-shading-corrected-target' and canonical_abs(host['GITHUB_WORKSPACE'])==pathlib.Path.cwd().resolve(),'exact owned target and checked workspace')
 need(src['schema']=='tria-r96-flat-shading-corrected-source-v1' and src['baseRows']==383 and src['canonicalRows']==390 and src['preformatRows']==len(read('preformat-source.sha256').splitlines())==src['normalizedRows']==len(read('normalized-source.sha256').splitlines())==strict(read('formatter-origin.json'))['focusedSourceRows'] and src['allCurrentGitAndDiskExact'] is src['priorOldFocusedTreesLiteral'] is src['priorR95FourTreesLiteral'] is True and src['helper']['commit']==host['GITHUB_SHA'] and src['oldScopeSourceCarryforward']==CARRY_PIN and src['oldActualCompact']==OLD_PIN and src['priorR95Compact']==PRIOR_PIN,'actual complete normalized source and prior actual origins')
 for n,k in [('base-source.sha256','baseSource'),('canonical-source.sha256','canonicalSource'),('preformat-source.sha256','preformatSource'),('normalized-source.sha256','normalizedSource'),('preformat-changes.json','preformatChanges'),('formatter-origin.json','formatterOrigin')]:need(pin(read(n))==src[k],'source exact output '+n)
 api=pathlib.Path(API).read_bytes()
 for p in PROFILES:
  cmd='cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml'+(' --release'if p=='release'else '')
  phases=[('api',TARGET,None,None,0,0),('legacy','r96_flat_shading_legacy',LEGACY,leg,0,34),('desired','r96_flat_shading_desired',DESIRED,des,1,36),('atomic','r96_flat_shading_desired',ATOMIC,atom,1,120)]+[(phase,target,name,prior['actualMarkers'][p][name],filtered,count)for phase,target,name,filtered,count in RETAINED]
  markers[p]={}
  for phase,target,name,want,filtered,count in phases:
   label=p+'/'+phase;capture.update(label+'.'+e for e in('exit','stdout','stderr'))
   suffix=' --no-run --message-format=json'if phase=='api'else ' -- '+name+' --exact --show-output --test-threads=1'
   cmds.append(label+'\t'+cmd+' --test '+target+suffix+' ')
   if phase=='api':compiler[p]=compile_green(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),api,host['GITHUB_WORKSPACE'],p,host['CARGO_TARGET_DIR'])
   else:
    need(len(want)==count,'exact named marker count')
    markers[p][name]=named(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),name,target,want,filtered)
    if phase=='legacy'or phase.startswith('r95-'):need(markers[p][name]==old['oldMarkers'][p][name],'literal original old ordered markers '+name)
 need(markers['debug']==markers['release'] and sum(map(len,markers['debug'].values()))==456 and len(cmds)==15 and len(capture)==45,'456 markers/profile and fifteen actual commands')
 lit('commands.txt',('\n'.join(cmds)+'\n').encode());lit('fetch.exit',b'0\n');lit('runner.exit',b'0\n');lit('status-after.txt',b'')
 copies=('helper-pins.sha256','base-source.sha256','canonical-source.sha256','preformat-source.sha256','normalized-source.sha256','preformat-changes.json','formatter-origin.json','official-source.json','prior-r95.json','prior-r96-old.json','carryforward.json','fixture-pins.json','cross-owner-pins.json','old-bound-pins.json')
 for n in copies:lit(n,(P/n).read_bytes())
 rows=[]
 for l in read('helper-pins.sha256').decode().splitlines():
  h,n=l.split('  ',1);need(H(pathlib.Path(n).read_bytes())==h,'exact owner pin '+n);rows.append(n+': OK')
 lit('helper-check.txt',('\n'.join(rows)+'\n').encode())
 off=strict(read('official-source.json'))
 lit('official-source-replay.txt',(json.dumps({'tar':{k:off['tar'][k]for k in ('bytes','sha256')},'modules':off['modules']},sort_keys=True,separators=(',',':'))+'\n').encode())
 need(read('rustc.txt').startswith(b'rustc 1.101.0 ')and read('cargo.txt').startswith(b'cargo 1.101.0 '),'actual pinned toolchain')
 metadata=set(copies)|{'helper-check.txt','source-check-before.json','source-check-after.json','official-source-replay.txt','pure-oracle.json','raw-pure.log','parser-pure.log','host.json','rustc.txt','cargo.txt','commands.txt','status-after.txt','runner.exit','verified.json','verify.stderr'}
 rawpaths={'primary/'+n for n in observed['raw']}|{'retained-r95/'+n for n in raw}
 paths={q.relative_to(E).as_posix()for q in E.rglob('*')if q.is_file()}
 need(len(metadata)==29 and len(capture)==45 and len(rawpaths)==1200 and paths==metadata|capture|rawpaths and len(paths)==1274 and all(not q.is_symlink()for q in E.rglob('*')),'complete exact prefinal archive1274')
 print(json.dumps({'schema':'tria-r96-flat-shading-corrected-actual-v1','source':src,'host':host,'actualApiBothGreenCompileOnly':True,'actualLegacyBothGreen':True,'actualDesiredAtomicBothGreen':True,'actualOldRawLiteral':272,'actualDesiredNewRaw':160,'actualTypedDenials':236,'actualR95BothLegacyDesiredAtomicGreen':True,'actualR95RawLiteral':768,'actualMarkersPerProfile':456,'priorR96Old':{k:v for k,v in old.items()if k not in('members','oldRaw','oldMarkers','oldCapturePins')},'priorR96OldCompact':OLD_PIN,'priorR95':{k:v for k,v in prior.items()if k not in('currentRaw','actualMarkers')},'priorR95Compact':PRIOR_PIN,'priorCarryforward':CARRY_PIN,'observed':observed,'compilerGreen':compiler,'markers':markers,'capturePins':{n:pin(read(n))for n in sorted(capture)},'commands':pin(read('commands.txt')),'artifactExpectedMembers':1276},sort_keys=True,indent=2))
if __name__=='__main__':
 if sys.argv[1:]==['--self-test']:self_test();archived()
 elif sys.argv[1:]==['--archived-only']:archived();print('R96_FLAT_CORRECTED_ORIGINAL_ARCHIVE_COMPACT_PASS old=272 adjacent=768 actual_runtime=false')
 else:main(pathlib.Path(sys.argv[1]))
