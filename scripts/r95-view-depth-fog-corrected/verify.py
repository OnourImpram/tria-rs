#!/usr/bin/env python3
"""Genuine corrected compile-only and named raw native observations; strict archived old joins."""
import hashlib,json,os,pathlib,re,sys
P=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(P))
import oracle,raw_guard
H=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:{'bytes':len(b),'sha256':H(b)}
TARGET='r95_view_depth_fog_api'
API='crates/tria-render/tests/'+TARGET+'.rs'
LEGACY='r95_legacy_view_depth_fog_reference_panels'
DESIRED='r95_desired_view_depth_fog_complete_panels'
ATOMIC='r95_desired_view_depth_fog_atomic_denials'
PROFILES=('debug','release')
RETAINED=(
 ('r94-legacy','r94_classic_direct_legacy','r94_legacy_existing_classic_reference_panels',0,58),
 ('r94-desired','r94_classic_direct_desired','r94_desired_classic_direct_complete_panels',1,60),
 ('r94-atomic','r94_classic_direct_desired','r94_desired_classic_direct_atomic_denials',1,114),
)
OLD_PIN={'bytes': 342512, 'sha256': '258bbf036d2583024eb18494241adae532d8a8d8e4627e58d11979cc6ce16498'}
PRIOR_PIN={'bytes': 152907, 'sha256': '92596e49847f7a9ac4a35c2b7b1c9fe00ab8edae5c855f74f514003316b21901'}
CARRY_PIN={'bytes': 4169, 'sha256': '27fb88a982dd94724cbf6d11a831b1f783c1b4a78db3ceeb7dac1b77de5c6076'}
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
 need(rc==b'0\n' and api.count(b'render_with_view_depth_fog')==1,'actual API compile success')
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
 legacy,desired,atomic=allrows[:64],allrows[64:130],allrows[130:]
 need(legacy==raw_guard.markers('old') and [len(legacy),len(desired),len(atomic)]==[64,66,136],'all frozen own marker partitions')
 need(desired==[f'R95_FOG_DESIRED case={c} workers={w} fog_depth_queries=exact'for w in (1,4)for c in(*oracle.CASES,'empty')],'literal desired marker order')
 need(atomic==[f'R95_FOG_DENIAL case={n} workers={w} typed=exact atomic=exact'for n in raw_guard.DENIALS for w in(1,4)]+[f'R95_FOG_ATOMIC workers={w} target=exact'for w in(1,4)],'literal denial/atomic marker order')
 return legacy,desired,atomic
def self_test():
 ws='/home/runner/work/tria-rs/tria-rs';root='/home/runner/work/_temp/r95-view-depth-fog-corrected-target';unit='ce022638f1b6c3c4'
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
 se=b'     Running tests/r95_view_depth_fog_desired.rs (/tmp/test)\n'
 named(run(DESIRED,d,1),se,b'0\n',DESIRED,'r95_view_depth_fog_desired',d,1)
 named(run(ATOMIC,a,1),se,b'0\n',ATOMIC,'r95_view_depth_fog_desired',a,1)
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
 nd=lambda rows,filtered:named(run(DESIRED,rows,filtered),se,b'0\n',DESIRED,'r95_view_depth_fog_desired',d,1)
 reject('missing-marker',lambda:nd(d[:-1],1))
 reject('extra-marker',lambda:nd(d+['extra'],1))
 reject('legacy-for-desired',lambda:nd(l,1))
 reject('atomic-for-desired',lambda:nd(a,1))
 reject('wrong-filter',lambda:nd(d,0))
 need(len(bad)==20,'all 20 parser negatives')
 print('R95_FOG_CORRECTED_PARSER_PURE_PASS negatives=20 actual_runtime=false')
def main(E):
 def read(n):return (E/n).read_bytes()
 def lit(n,b):need(read(n)==b,'actual literal '+n)
 lit('parser-pure.log',b'R95_FOG_CORRECTED_PARSER_PURE_PASS negatives=20 actual_runtime=false\n')
 lit('raw-pure.log',b'R95_FOG_PURE_ORACLE_PASS panels=32 old=496 corrected=768 negative=8 actual_runtime=false\n')
 lit('pure-oracle.json',(P/'expected.json').read_bytes())
 need(strict(read('pure-oracle.json'))==oracle.plan(),'exact frozen independent oracle')
 primary=E/'primary';files={q.relative_to(primary).as_posix():q.read_bytes()for q in primary.rglob('*')if q.is_file()}
 observed=raw_guard.check('corrected',files)
 need(observed['completeRawCount']==768 and observed['completeRawBytes']==12582912 and observed['expectedMarkerCountPerProfile']==266 and observed['literalProfilesWorkers'] is True,'all actual own corrected raw')
 oldb=(P/'prior-r95-old.json').read_bytes();priorb=(P/'prior-r94.json').read_bytes();carryb=(P/'carryforward.json').read_bytes()
 need(pin(oldb)==OLD_PIN and pin(priorb)==PRIOR_PIN and pin(carryb)==CARRY_PIN,'exact original old, adjacent and source carryforward')
 old,prior,carry=map(strict,(oldb,priorb,carryb))
 need(old['schema']=='tria-r95-view-depth-fog-old-admitted-compact-v1' and old['actual']=={'run':52577234163,'job':162685129745,'artifact':18166524776,'terminal':'SUCCESS','archive':{'bytes':381089,'sha256':'8b00a48e61a684bde3547ce369c13b56c266a871e697cb30e2ea9ee62e8cb32a'},'log':{'bytes':421973,'sha256':'633b04821b678bccd30180b4a0cfa3eea6a5ecd66edcd35aaac0da8d9e628f1d'}} and old['wholeProviderOriginal']=={'success':6,'failure':2} and old['actualHardJoin']is True and old['originalCRC']==1258 and old['originalManifest']==1257 and old['actualOldApiBothRed'] is old['actualLegacyBothHealthy'] is old['actualDesiredNotRun'] is True,'actual independently admitted old CPU scoped success, whole V1 not falsely green')
 need(old['independentReceipt']=={'bytes':411887,'sha256':'6cb09e6cdc35cc3ea5ee20e5e48e8bd29f1e225f969e7f5138d98a149afc8cb8'},'exact old terminal independent receipt')
 need(carry['schema']=='tria-r95-cpu-old-v1-v2-v3-carryforward-v1' and carry['oldApiBothRed'] is carry['oldHealthyBoth'] is carry['desiredNotRun'] is carry['actualOriginalCPUFromV1Only'] is carry['noRepeatedCPUOldRuntime'] is carry['all381GitBlobModeAndDiskBytesLiteralSixDirectTrees'] is True and carry['priorIndependentActual']==old['independentReceipt'] and carry['focusedSource']==old['source']['canonicalSource'] and carry['baseSource']==old['source']['baseSource'],'V2/V3 carryforward source only, never claim V2/V3 CPU runtime')
 oldraw=old['oldRaw'];members=old['members'];oldcapture=old['oldCapturePins']
 need(type(members)is dict and len(members)==1258 and len({n.casefold()for n in members})==1258 and all(pathlib.PurePosixPath(n).as_posix()==n and not n.startswith('/') and '..'not in pathlib.PurePosixPath(n).parts and type(v)is dict and set(v)=={'bytes','sha256'} and type(v['bytes'])is int and v['bytes']>=0 and re.fullmatch('[0-9a-f]{64}',v['sha256']) for n,v in members.items()),'all independently observed old archive keys and digest schemas')
 oldmanifest=''.join(v['sha256']+'  ./'+n+'\n'for n,v in sorted(members.items())if n!='SHA256SUMS').encode()
 need(pin(oldmanifest)==members['SHA256SUMS'] and members['verified.json']==old['actualVerified']=={'bytes':145239,'sha256':'2a6b2e4e1a67e1b3611ebc04367d0496fdacae8f6758e54b151cfed9e72c1683'} and all(members[k+'.exit']==pin(b'0\n')for k in ('runner','verify')) and members['verify.stderr']==pin(b''),'exact original full manifest reconstruction and native+verifier outcomes')
 need(set(oldraw)==raw_guard.names('old') and len(oldraw)==496 and sum(v['bytes']for v in oldraw.values())==8126464 and oldraw=={n.removeprefix('primary/'):v for n,v in members.items()if n.startswith('primary/')},'all original 496 old raw direct archive pins')
 for n,v in oldraw.items():need(observed['raw'][n]==v,'current literal actual old raw '+n)
 need(set(old['oldCompiler'])==set(PROFILES) and len(oldcapture)==33 and oldcapture=={n:v for n,v in members.items()if n.startswith(('debug/','release/','fetch.'))},'complete old exact command captures')
 for p,c in old['oldCompiler'].items():
  span=c['primarySpan']
  need(c['exit']==101 and c['code']=='E0599' and (span['byte_start'],span['byte_end'],span['line_start'],span['line_end'],span['column_start'],span['column_end'])==(264,290,6,6,20,46) and c['stdout']==oldcapture[p+'/api.stdout'] and c['stderr']==oldcapture[p+'/api.stderr'] and oldcapture[p+'/api.exit']==pin(b'101\n'),'actual prior exact missing method evidence '+p)
 need(prior['schema']=='tria-r95-retained-r94-admitted-current-actual-compact-v1' and prior['original']=={'run':52544644691,'job':162571322579,'artifact':18154197713,'terminal':'FAILURE','archive':{'bytes':586168,'sha256':'9bd66fbb330d709724ba4a29125582ffb56887a9c45df903e0f1af1417e4ab7b'},'log':{'bytes':90346,'sha256':'8a04edb540a0a8df7e884d48d8c64b3e5562c2d562e1876f1f8186d6e7d87983'}} and prior['originalNativeRunnerExit']==0 and prior['originalHostedVerifierExit']==1 and prior['originalCrcMembers']==1703 and prior['originalManifestMembers']==1702 and prior['supplement']['terminal']=='SUCCESS' and (prior['supplement']['run'],prior['supplement']['job'],prior['supplement']['artifact'])==(52549495373,162587805258,18156956428) and prior['supplement']['crcMembers']==17 and prior['supplement']['manifestMembers']==16 and prior['supplement']['noNativeRerun']is True,'preserve adjacent R94 original hosted verifier failure and separate genuine archive-only success')
 need(prior['originalIndependentReceipt']=={'bytes':414489,'sha256':'a5b67fc4c2a59255fa390557ba3d121be436800f6d8a664f7ebc18b96b4182fa'}and prior['supplementIndependentReceipt']=={'bytes':13942,'sha256':'a1c5b08b6fe50883aad58349d587b5496819a3146f6a99f70042ddaaa1ea97fd'},'exact R94 independent actual receipts')
 raw=prior['currentRaw'];rr=E/'retained-r94'
 need(len(raw)==704 and set(raw)=={q.relative_to(rr).as_posix()for q in rr.rglob('*')if q.is_file()} and sum(v['bytes']for v in raw.values())==11534336 and raw=={n.removeprefix('retained-r94/'):v for n,v in members.items()if n.startswith('retained-r94/')},'complete adjacent 704 both actual historical origins')
 for n,v in raw.items():need(pin((rr/n).read_bytes())==v,'actual adjacent R94 current literal '+n)
 # Exact old copy map including complete raw, captures and all historical metadata.
 old_meta={'SHA256SUMS','base-source.sha256','bound-pins.json','cargo.txt','commands.txt','cross-owner-pins.json','fixture-pins.json','helper-check.txt','helper-pins.sha256','host.json','official-source-replay.txt','official-source.json','parser-pure.log','prior-r94.json','pure-oracle.json','raw-pure.log','runner.exit','rustc.txt','source-check-after.json','source-check-before.json','source.sha256','status-after.txt','verified.json','verify.exit','verify.stderr'}
 need(set(members)==old_meta|set(oldcapture)|{'primary/'+n for n in oldraw}|{'retained-r94/'+n for n in raw},'old full archive exact partition')
 for a,b in [('prior-r94.json','prior-r94.json'),('base-source.sha256','base-source.sha256'),('source.sha256','canonical-source.sha256'),('bound-pins.json','old-bound-pins.json'),('fixture-pins.json','fixture-pins.json'),('cross-owner-pins.json','cross-owner-pins.json'),('official-source.json','official-source.json')]:
  need(members[a]==pin((P/b).read_bytes()),'original exact old source/helper copy '+a)
 leg,des,atom=wants()
 cmds=['fetch\tcargo +1.101.0 fetch --locked --manifest-path crates/tria-render/Cargo.toml '];markers={};compiler={};capture={'fetch.'+e for e in ('exit','stdout','stderr')}
 src=strict(read('source-check-before.json'));host=strict(read('host.json'))
 lit('source-check-after.json',read('source-check-before.json'))
 need(set(host)=={'GITHUB_JOB','GITHUB_RUN_ATTEMPT','GITHUB_RUN_ID','GITHUB_SHA','RUNNER_ARCH','RUNNER_OS','GITHUB_WORKSPACE','RUNNER_TEMP','CARGO_TARGET_DIR'} and host['GITHUB_JOB']=='r95-cpu-corrected' and host['RUNNER_OS']=='Linux' and host['RUNNER_ARCH']=='X64' and int(host['GITHUB_RUN_ID'])>52577234163 and int(host['GITHUB_RUN_ATTEMPT'])>0,'new actual corrected hosted scope')
 need(canonical_abs(host['CARGO_TARGET_DIR'])==canonical_abs(host['RUNNER_TEMP'])/'r95-view-depth-fog-corrected-target' and canonical_abs(host['GITHUB_WORKSPACE'])==pathlib.Path.cwd().resolve(),'exact owned target and checked workspace')
 need(src['schema']=='tria-r95-view-depth-fog-corrected-source-v1' and [src[k]for k in('baseRows','canonicalRows','preformatRows','normalizedRows')]==[374,381,383,383] and src['allCurrentGitAndDiskExact']is src['priorOldSixTreesLiteral']is src['priorR94SevenTreesLiteral']is True and src['helper']['commit']==host['GITHUB_SHA'] and src['oldScopeSourceCarryforward']==CARRY_PIN and src['oldActualCompact']==OLD_PIN and src['priorR94Compact']==PRIOR_PIN,'actual complete normalized source and prior actual origins')
 for n,k in [('base-source.sha256','baseSource'),('canonical-source.sha256','canonicalSource'),('preformat-source.sha256','preformatSource'),('normalized-source.sha256','normalizedSource'),('preformat-changes.json','preformatChanges'),('formatter-origin.json','formatterOrigin')]:need(pin(read(n))==src[k],'source exact output '+n)
 api=pathlib.Path(API).read_bytes()
 for p in PROFILES:
  cmd='cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml'+(' --release'if p=='release'else '')
  phases=[('api',TARGET,None,None,0,0),('legacy','r95_view_depth_fog_legacy',LEGACY,leg,0,64),('desired','r95_view_depth_fog_desired',DESIRED,des,1,66),('atomic','r95_view_depth_fog_desired',ATOMIC,atom,1,136)]+[(phase,target,name,prior['actualMarkers'][p][name],filtered,count)for phase,target,name,filtered,count in RETAINED]
  markers[p]={}
  for phase,target,name,want,filtered,count in phases:
   label=p+'/'+phase;capture.update(label+'.'+e for e in('exit','stdout','stderr'))
   suffix=' --no-run --message-format=json'if phase=='api'else' -- '+name+' --exact --show-output --test-threads=1'
   cmds.append(label+'\t'+cmd+' --test '+target+suffix+' ')
   if phase=='api':compiler[p]=compile_green(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),api,host['GITHUB_WORKSPACE'],p,host['CARGO_TARGET_DIR'])
   else:
    need(len(want)==count,'exact named marker count')
    markers[p][name]=named(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),name,target,want,filtered)
    if phase=='legacy' or phase.startswith('r94-'):need(markers[p][name]==old['oldMarkers'][p][name],'literal old actual ordered markers '+name)
 need(markers['debug']==markers['release'] and sum(map(len,markers['debug'].values()))==498 and len(cmds)==15 and len(capture)==45,'498 markers/profile and fifteen actual commands')
 lit('commands.txt',('\n'.join(cmds)+'\n').encode());lit('fetch.exit',b'0\n');lit('runner.exit',b'0\n');lit('status-after.txt',b'')
 copies=('helper-pins.sha256','base-source.sha256','canonical-source.sha256','preformat-source.sha256','normalized-source.sha256','preformat-changes.json','formatter-origin.json','official-source.json','prior-r94.json','prior-r95-old.json','carryforward.json','fixture-pins.json','cross-owner-pins.json','old-bound-pins.json')
 for n in copies:lit(n,(P/n).read_bytes())
 rows=[]
 for l in read('helper-pins.sha256').decode().splitlines():
  h,n=l.split('  ',1);need(H(pathlib.Path(n).read_bytes())==h,'exact owner pin '+n);rows.append(n+': OK')
 lit('helper-check.txt',('\n'.join(rows)+'\n').encode())
 off=strict(read('official-source.json'))
 need(old['official']['inner']==off and old['official']['terminal']=='SUCCESS' and (old['official']['run'],old['official']['job'],old['official']['artifact'])==(52577234163,162684529110,18168776113),'same independently observed prior official source')
 lit('official-source-replay.txt',(json.dumps({'tar':off['tar'],'modules':off['modules']},sort_keys=True,separators=(',',':'))+'\n').encode())
 need(read('rustc.txt').startswith(b'rustc 1.101.0 ')and read('cargo.txt').startswith(b'cargo 1.101.0 '),'actual pinned toolchain')
 metadata=set(copies)|{'helper-check.txt','source-check-before.json','source-check-after.json','official-source-replay.txt','pure-oracle.json','raw-pure.log','parser-pure.log','host.json','rustc.txt','cargo.txt','commands.txt','status-after.txt','runner.exit','verified.json','verify.stderr'}
 rawpaths={'primary/'+n for n in observed['raw']}|{'retained-r94/'+n for n in raw}
 paths={q.relative_to(E).as_posix()for q in E.rglob('*')if q.is_file()}
 need(len(metadata)==29 and len(capture)==45 and len(rawpaths)==1472 and paths==metadata|capture|rawpaths and len(paths)==1546 and all(not q.is_symlink()for q in E.rglob('*')),'complete exact prefinal archive1546')
 print(json.dumps({'schema':'tria-r95-view-depth-fog-corrected-actual-v1','source':src,'host':host,'actualApiBothGreenCompileOnly':True,'actualLegacyBothGreen':True,'actualDesiredAtomicBothGreen':True,'actualOldRawLiteral':496,'actualDesiredNewRaw':272,'actualTypedDenials':268,'actualR94BothLegacyDesiredAtomicGreen':True,'actualR94RawLiteral':704,'actualMarkersPerProfile':498,'priorR95Old':{k:v for k,v in old.items()if k not in('members','oldRaw','oldMarkers','oldCapturePins')},'priorR95OldCompact':pin(oldb),'priorR94':{k:v for k,v in prior.items()if k not in('currentRaw','actualMarkers')},'priorR94Compact':pin(priorb),'priorCarryforward':pin(carryb),'observed':observed,'compilerGreen':compiler,'markers':markers,'capturePins':{n:pin(read(n))for n in sorted(capture)},'commands':pin(read('commands.txt')),'artifactExpectedMembers':1548},sort_keys=True,indent=2))
if __name__=='__main__':
 if sys.argv[1:]==['--self-test']:self_test()
 else:main(pathlib.Path(sys.argv[1]))
