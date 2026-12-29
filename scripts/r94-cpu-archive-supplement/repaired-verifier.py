#!/usr/bin/env python3
"""Genuine corrected compile-only and named raw native observations; strict archived old joins."""
import hashlib,json,os,pathlib,re,sys
P=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(P))
import oracle,raw_guard
H=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:{'bytes':len(b),'sha256':H(b)}
TARGET='r94_classic_direct_api'
API='crates/tria-render/tests/'+TARGET+'.rs'
LEGACY='r94_legacy_existing_classic_reference_panels'
DESIRED='r94_desired_classic_direct_complete_panels'
ATOMIC='r94_desired_classic_direct_atomic_denials'
PROFILES=('debug','release')
RETAINED=(
 ('r93-legacy','r93_displacement_legacy','r93_legacy_independent_authored_displacement',0,50),
 ('r93-desired','r93_displacement_desired','r93_desired_displaced_snapshot_and_queries',1,52),
 ('r93-atomic','r93_displacement_desired','r93_desired_displacement_atomic_denials',1,48),
)
OLD_PIN={'bytes':357232,'sha256':'91f4e646c4edd6d215883a4c6ec578ae3f9c4a656a6fc950842bc614adf55f6e'}
PRIOR_PIN={'bytes':176964,'sha256':'259a7dbee57ac73fee5773d5a1cc33df47005c58e953f0f10c3adcc08900adc4'}
CARRY_PIN={'bytes':10146,'sha256':'a728c0311cc096b3d918f6bb0820db573bf7fa38544a7bbb311b7c1fc6aecc17'}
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
 need(rc==b'0\n' and api.count(b'render_with_classic_direct_lighting')==1,'actual API compile success')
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
 legacy,desired,atomic=allrows[:58],allrows[58:118],allrows[118:]
 need(legacy==raw_guard.markers('old') and [len(legacy),len(desired),len(atomic)]==[58,60,114],'all frozen own marker partitions')
 need(desired==[f'R94_CLASSIC_DESIRED case={c} workers={w} lighting_depth_queries=exact'for w in (1,4)for c in(*oracle.CASES,'empty')],'literal desired marker order')
 need(atomic==[f'R94_CLASSIC_DENIAL case={n} workers={w} typed=exact atomic=exact'for n in raw_guard.DENIALS for w in(1,4)]+[f'R94_CLASSIC_ATOMIC workers={w} target=exact'for w in(1,4)],'literal denial/atomic marker order')
 return legacy,desired,atomic
def self_test():
 ws='/home/runner/work/tria-rs/tria-rs';root='/home/runner/work/_temp/r94-classic-direct-corrected-target';unit='ce022638f1b6c3c4'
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
 se=b'     Running tests/r94_classic_direct_desired.rs (/tmp/test)\n'
 named(run(DESIRED,d,1),se,b'0\n',DESIRED,'r94_classic_direct_desired',d,1)
 named(run(ATOMIC,a,1),se,b'0\n',ATOMIC,'r94_classic_direct_desired',a,1)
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
 nd=lambda rows,filtered:named(run(DESIRED,rows,filtered),se,b'0\n',DESIRED,'r94_classic_direct_desired',d,1)
 reject('missing-marker',lambda:nd(d[:-1],1))
 reject('extra-marker',lambda:nd(d+['extra'],1))
 reject('legacy-for-desired',lambda:nd(l,1))
 reject('atomic-for-desired',lambda:nd(a,1))
 reject('wrong-filter',lambda:nd(d,0))
 need(len(bad)==20,'all 20 parser negatives')
 print('R94_CLASSIC_CORRECTED_PARSER_PURE_PASS negatives=20 actual_runtime=false')
def old_members_exact(old,prior):
 m=old['members'];capt=old['oldCaptures'];raw=old['oldRaw'];adjacent=prior['currentRaw']
 need(isinstance(m,dict) and len(m)==old['crcMembers']==1438 and len(m)-1==old['manifestMembers']==1437,'exact prior old inventory cardinality')
 phases=('api','legacy','r93-legacy','r93-desired','r93-atomic')
 captures={f'{p}/{ph}.{ext}'for p in PROFILES for ph in phases for ext in('exit','stderr','stdout')}|{'fetch.'+ext for ext in('exit','stderr','stdout')}
 metadata=set('SHA256SUMS base-source.sha256 bound-pins.json cargo.txt commands.txt cross-owner-pins.json fixture-pins.json helper-check.txt helper-pins.sha256 host.json official-source-replay.txt official-source.json parser-pure.log prior-r93.json pure-oracle.json raw-pure.log runner.exit rustc.txt source-check-after.json source-check-before.json source.sha256 status-after.txt verified.json verify.exit verify.stderr'.split())
 need(len(metadata)==25 and len(captures)==33 and set(capt)==captures and set(raw)==raw_guard.names('old') and len(raw)==456 and len(adjacent)==924,'exact prior old capture/raw member sets')
 need(set(m)==metadata|captures|{'primary/'+n for n in raw}|{'retained-r93/'+n for n in adjacent},'exact complete prior old member keys')
 need(all(isinstance(v,dict) and set(v)=={'bytes','sha256'} and type(v['bytes'])is int and v['bytes']>=0 and isinstance(v['sha256'],str) and re.fullmatch(r'[0-9a-f]{64}',v['sha256'])is not None for v in m.values()),'exact prior old member pin schema')
 need(old['manifest']==m['SHA256SUMS']=={'bytes':166494,'sha256':'9c1e51700df63358e2044213fb3e4e13acae34cd9ef6680e7add02cb867b51d3'},'exact prior old original manifest pin')
 need(all(m[n]==v for n,v in capt.items()) and all(m['primary/'+n]==v for n,v in raw.items()) and all(m['retained-r93/'+n]==v for n,v in adjacent.items()),'exact prior old compact member capture/raw joins')
def main(E):
 def read(n):return (E/n).read_bytes()
 def lit(n,b):need(read(n)==b,'actual literal '+n)
 lit('parser-pure.log',b'R94_CLASSIC_CORRECTED_PARSER_PURE_PASS negatives=20 actual_runtime=false\n')
 lit('raw-pure.log',b'R94_CLASSIC_PURE_ORACLE_PASS panels=29 old=456 corrected=704 negative=8 actual_runtime=false\n')
 lit('pure-oracle.json',(P/'expected.json').read_bytes())
 need(strict(read('pure-oracle.json'))==oracle.expected(),'exact independent expectation')
 primary=E/'primary';files={q.relative_to(primary).as_posix():q.read_bytes()for q in primary.rglob('*')if q.is_file()}
 observed=raw_guard.check('corrected',files)
 need(observed['completeRawCount']==704 and observed['completeRawBytes']==11534336 and observed['expectedMarkerCountPerProfile']==232 and observed['literalProfilesWorkers']is True,'all actual own corrected raw')
 oldb=(P/'prior-r94-old.json').read_bytes();priorb=(P/'prior-r93.json').read_bytes();carryb=(P/'carryforward.json').read_bytes()
 need(pin(oldb)==OLD_PIN and pin(priorb)==PRIOR_PIN and pin(carryb)==CARRY_PIN,'prior exact actual compact and source carryforward')
 old,prior,carry=map(strict,(oldb,priorb,carryb))
 need(old['schema']=='tria-r94-classic-direct-old-admitted-compact-v1' and old['actual']['terminal']=='SUCCESS' and (old['actual']['run'],old['actual']['job'],old['actual']['artifact'])==(52535583091,162540266973,18151685078) and old['actual']['original']=={'bytes':465987,'sha256':'e796b0c2a41bae740693454d02cb3b97c2c6ed31a841c4f511ec63752b41c042'} and old['independentReceipt']=={'bytes':648637,'sha256':'306cffdc83dc517a78559dbf0d2e4434d58a5d4b0ccd879ab8f9036c97596f49'} and isinstance(old['members'],dict) and len(old['members'])==old['crcMembers']==1438 and old['manifestMembers']==1437 and old['actualHardJoin'] and old['actualOldApiBothRed'] and old['actualLegacyBothHealthy'] and old['actualR94DesiredNotRun'] and old['currentRawCount']==456 and old['currentRawBytes']==7471104 and old['priorR93']==PRIOR_PIN and old['sourceCarryforward']==CARRY_PIN,'actual prior old admitted separate, no old desired run')
 old_members_exact(old,prior)
 need(set(old['oldCompiler'])==set(PROFILES) and all(c['exit']==101 and c['code']=='E0599'and(c['primarySpan']['byte_start'],c['primarySpan']['byte_end'],c['primarySpan']['line_start'])==(282,317,6)for c in old['oldCompiler'].values()),'both genuine prior exact compiler reds')
 need(carry['genuineV1Old']['apiBothRed'] and carry['genuineV1Old']['legacyBothHealthy'] and carry['genuineV1Old']['desiredNotRun'] and carry['all373GitBlobModeAndDiskBytesLiteralFourDirectTrees'] and carry['currentFocusRows']==373 and carry['priorIndependentActual']==old['independentReceipt'] and carry['currentFocusManifest']==old['source']['canonicalSource'],'old V1 actual V2 selected-source carry only')
 need(prior['schema']=='tria-r94-retained-r93-admitted-current-actual-compact-v1' and prior['original']['terminal']=='FAILURE' and (prior['original']['run'],prior['original']['job'],prior['original']['artifact'])==(52507580669,162445144603,18138876655) and prior['originalNativeRunnerExit']==0 and prior['originalHostedVerifierExit']==1 and prior['originalManifestMembers']==2509 and prior['originalCrcMembers']==2510 and prior['supplement']['terminal']=='SUCCESS' and (prior['supplement']['run'],prior['supplement']['job'],prior['supplement']['artifact'])==(52509278621,162450621840,18142610027) and prior['supplement']['noNativeRerun'] and prior['originalIndependentReceipt']=={'bytes':1033537,'sha256':'bdccad7c38f00dd36dc1eff2c8f1b42a82732a8c10470bf9e4a0a95a51fe2ee9'} and prior['supplementIndependentReceipt']=={'bytes':14769,'sha256':'34b3e33ee1079485cb1ea910ef8546997258ff5609291e85d66eb0152add8a36'},'R93 original hosted failure and separate genuine archive-only supplement preserved')
 need(set(old['oldRaw'])==raw_guard.names('old') and len(old['oldRaw'])==456,'complete old actual raw path set')
 for n,v in old['oldRaw'].items():need(observed['raw'][n]==v and pin(files[n])==v,'literal prior old current raw '+n)
 raw=prior['currentRaw'];rr=E/'retained-r93'
 need(len(raw)==924 and set(raw)=={q.relative_to(rr).as_posix()for q in rr.rglob('*')if q.is_file()} and sum(v['bytes']for v in raw.values())==11018384 and H(json.dumps(raw,sort_keys=True,separators=(',',':')).encode())=='96d3b1011534f74a3bd591a7919008e5f7a7113f6f9d1b167ad6e5bc1c67aa91','full admitted adjacent raw')
 for n,v in raw.items():need(pin((rr/n).read_bytes())==v,'exact current historical R93 raw '+n)
 lit('source-check-after.json',read('source-check-before.json'))
 src=strict(read('source-check-before.json'));host=strict(read('host.json'));fo=strict(read('formatter-origin.json'))
 need(host['GITHUB_JOB']=='r94-classic-direct-corrected' and host['RUNNER_OS']=='Linux' and host['RUNNER_ARCH']=='X64' and int(host['GITHUB_RUN_ID'])>52538755939 and int(host['GITHUB_RUN_ATTEMPT'])>0,'new actual hosted job identity')
 need(host['GITHUB_WORKSPACE']==os.environ['GITHUB_WORKSPACE'] and host['CARGO_TARGET_DIR']==os.environ['CARGO_TARGET_DIR']==host['RUNNER_TEMP']+'/r94-classic-direct-corrected-target','literal native target root')
 need(src['schema']=='tria-r94-classic-direct-corrected-source-v1' and(src['baseRows'],src['canonicalRows'],src['preformatRows'],src['normalizedRows'])==(366,373,374,374) and src['priorOldHelper']==old['helper']and src['canonicalV1']==old['canonical'] and src['canonicalV2']==carry['sourceChain'][2] and src['helper']['commit']==host['GITHUB_SHA'] and src['allCurrentGitAndDiskExact'] and src['formatterOrigin']==pin(read('formatter-origin.json')) and src['normalizedSource']==pin(read('normalized-source.sha256')),'actual source before/after and exact V1/V2 projection')
 api=pathlib.Path(API).read_bytes();nm=dict((n,h)for h,n in(l.split('  ',1)for l in read('normalized-source.sha256').decode().splitlines()))
 need(H(api)==nm[API],'exact normalized API frozen source')
 cmds=['fetch\tcargo +1.101.0 fetch --locked --manifest-path crates/tria-render/Cargo.toml '];markers={};compiler={};capture={'fetch.'+e for e in('exit','stdout','stderr')}
 l,d,a=wants()
 for p in PROFILES:
  cmd='cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml'+(' --release'if p=='release'else '')
  phases=[('api',TARGET,None,None,0,0),('legacy','r94_classic_direct_legacy',LEGACY,l,0,58),('desired','r94_classic_direct_desired',DESIRED,d,1,60),('atomic','r94_classic_direct_desired',ATOMIC,a,1,114)]+[(phase,target,name,prior['actualMarkers'][p][name],filtered,count)for phase,target,name,filtered,count in RETAINED]
  markers[p]={}
  for phase,target,name,want,filtered,count in phases:
   label=p+'/'+phase;capture.update(label+'.'+e for e in('exit','stdout','stderr'))
   suffix=' --no-run --message-format=json'if phase=='api'else' -- '+name+' --exact --show-output --test-threads=1'
   cmds.append(label+'\t'+cmd+' --test '+target+suffix+' ')
   if phase=='api':compiler[p]=compile_green(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),api,host['GITHUB_WORKSPACE'],p,host['CARGO_TARGET_DIR'])
   else:
    need(len(want)==count,'exact named marker count')
    markers[p][name]=named(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),name,target,want,filtered)
    if phase=='legacy' or phase.startswith('r93-'):need(markers[p][name]==old['oldMarkers'][p][name],'literal prior actual ordered markers')
 need(markers['debug']==markers['release'] and sum(map(len,markers['debug'].values()))==382 and len(cmds)==15 and len(capture)==45,'382 markers/profile; fifteen actual commands')
 lit('commands.txt',('\n'.join(cmds)+'\n').encode());lit('fetch.exit',b'0\n');lit('runner.exit',b'0\n');lit('status-after.txt',b'')
 copies=('helper-pins.sha256','base-source.sha256','canonical-source.sha256','preformat-source.sha256','normalized-source.sha256','preformat-changes.json','formatter-origin.json','official-source.json','prior-r93.json','prior-r94-old.json','carryforward.json','fixture-pins.json','cross-owner-pins.json')
 for n in copies:lit(n,(P/n).read_bytes())
 rows=[]
 for line in read('helper-pins.sha256').decode().splitlines():
  h,n=line.split('  ',1);need(H(pathlib.Path(n).read_bytes())==h,'exact owner file '+n);rows.append(n+': OK')
 lit('helper-check.txt',('\n'.join(rows)+'\n').encode())
 off=strict(read('official-source.json'));need(off['tar']==old['officialInner'],'same admitted official source tar')
 lit('official-source-replay.txt',(json.dumps({'tar':off['tar'],'modules':off['modules']},sort_keys=True,separators=(',',':'))+'\n').encode())
 need(read('rustc.txt').startswith(b'rustc 1.101.0 ')and read('cargo.txt').startswith(b'cargo 1.101.0 '),'actual pinned toolchain')
 metadata=set(copies)|{'helper-check.txt','source-check-before.json','source-check-after.json','official-source-replay.txt','pure-oracle.json','raw-pure.log','parser-pure.log','host.json','rustc.txt','cargo.txt','commands.txt','status-after.txt','runner.exit','verified.json','verify.stderr'}
 rawpaths={'primary/'+n for n in observed['raw']}|{'retained-r93/'+n for n in raw}
 paths={q.relative_to(E).as_posix()for q in E.rglob('*')if q.is_file()}
 need(len(metadata)==28 and len(capture)==45 and len(rawpaths)==1628 and paths==metadata|capture|rawpaths and len(paths)==1701 and all(not q.is_symlink()for q in E.rglob('*')),'complete exact prefinal archive1701')
 print(json.dumps({'schema':'tria-r94-classic-direct-corrected-actual-v1','source':src,'host':host,'actualApiBothGreenCompileOnly':True,'actualLegacyBothGreen':True,'actualDesiredAtomicBothGreen':True,'actualOldRawLiteral':456,'actualDesiredNewRaw':248,'actualTypedDenials':224,'actualR93BothLegacyDesiredAtomicGreen':True,'actualR93RawLiteral':924,'actualMarkersPerProfile':382,'priorR94Old':{k:v for k,v in old.items()if k not in('oldRaw','oldMarkers','oldCaptures')},'priorR94OldCompact':pin(oldb),'priorR93':{k:v for k,v in prior.items()if k not in('currentRaw','actualMarkers')},'priorR93Compact':pin(priorb),'priorCarryforward':pin(carryb),'observed':observed,'compilerGreen':compiler,'markers':markers,'capturePins':{n:pin(read(n))for n in sorted(capture)},'commands':pin(read('commands.txt')),'artifactExpectedMembers':1703},sort_keys=True,indent=2))
if __name__=='__main__':
 if sys.argv[1:]==['--self-test']:self_test()
 else:main(pathlib.Path(sys.argv[1]))
