#!/usr/bin/env python3
"""Genuine corrected compile-only and named raw native observations; strict archived old joins."""
import hashlib,json,os,pathlib,re,sys
P=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(P))
import oracle,raw_guard,old_raw_guard
H=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:{'bytes':len(b),'sha256':H(b)}
TARGET='r97_punctual_lighting_api'
API='crates/tria-render/tests/'+TARGET+'.rs'
LEGACY='r97_legacy_punctual_lighting_complete_panels'
DESIRED='r97_desired_punctual_lighting_complete_panels'
ATOMIC='r97_desired_punctual_lighting_atomic_denials'
PROFILES=('debug','release')
RETAINED=(('r96-legacy','r96_flat_shading_legacy','r96_legacy_indexed_flat_shading_reference_panels',0,34),('r96-desired','r96_flat_shading_desired','r96_desired_indexed_flat_shading_complete_panels',1,36),('r96-atomic','r96_flat_shading_desired','r96_desired_indexed_flat_shading_atomic_denials',1,120))
OLD_PIN={'bytes': 345761, 'sha256': '4ea62d5a9a3aeed838705a317f11d262b33d56b1df0906a19df9fc283c184c16'}
PRIOR_PIN={'bytes': 165990, 'sha256': '43e63bed001e24fef0c031dc94ef1ac7607ec858b08b18edea49af0485157d97'}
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
 need(rc==b'0\n' and api.count(b'render_with_punctual_lighting')==1,'actual API compile success')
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
 legacy,desired,atomic=raw_guard.markers()
 need([len(legacy),len(desired),len(atomic)]==[54,54,198] and legacy==old_raw_guard.markers(),'exact frozen current marker scope')
 return legacy,desired,atomic
def self_test():
 ws='/home/runner/work/tria-rs/tria-rs';root='/home/runner/work/_temp/r97-punctual-lighting-corrected-target';unit='ce022638f1b6c3c4'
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
 se=b'     Running tests/r97_punctual_lighting_desired.rs (/tmp/test)\n'
 named(run(DESIRED,d,1),se,b'0\n',DESIRED,'r97_punctual_lighting_desired',d,1)
 named(run(ATOMIC,a,1),se,b'0\n',ATOMIC,'r97_punctual_lighting_desired',a,1)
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
 nd=lambda rows,filtered:named(run(DESIRED,rows,filtered),se,b'0\n',DESIRED,'r97_punctual_lighting_desired',d,1)
 reject('missing-marker',lambda:nd(d[:-1],1))
 reject('extra-marker',lambda:nd(d+['extra'],1))
 reject('legacy-for-desired',lambda:nd(l,1))
 reject('atomic-for-desired',lambda:nd(a,1))
 reject('wrong-filter',lambda:nd(d,0))
 need(len(bad)==20,'all 20 parser negatives')
 print('R97_PUNCTUAL_CORRECTED_PARSER_PURE_PASS negatives=20 actual_runtime=false')
def archived():
 oldb=(P/'prior-r97-old.json').read_bytes();priorb=(P/'prior-r96.json').read_bytes()
 need(pin(oldb)==OLD_PIN and pin(priorb)==PRIOR_PIN,'exact original actual R97 and adjacent R96 compact')
 old,prior=map(strict,(oldb,priorb));oa=old['actual']
 need(old['schema']=='tria-r97-punctual-lighting-old-admitted-compact-v1' and old['actualOldApiBothRed'] is old['actualLegacyBothGreen'] is old['actualR97DesiredNotRun'] is old['actualHardJoin'] is True and old['actualOldTypedDenials']==0 and old['actualOldNoCallPairs']==8,'genuine original old missing API and healthy runtime, no desired run or typed denial')
 need(oa['run']==52651776346 and oa['job']==162938918678 and oa['artifact']==18199761815 and oa['terminal']=='SUCCESS' and oa['archive']=={'bytes':443686,'sha256':'36a76c907c0ec08828dc29f4294bfdf71ae0ff47153883f69c53f9f0ceca1a2b'} and oa['log']=={'bytes':537573,'sha256':'df7fcf1c093c32d1a7b644bda4e65b60a9b230395d18e1e89d2dcccf1669b9fc'} and oa['crcMembers']==1130 and oa['manifestRows']==1129 and old['independentReceipt']=={'bytes':579971,'sha256':'55312647714a0639bcae35a0554bdf7c1603361b01c58beabc3074163d5c7936'},'exact independent old original and terminal')
 members=old['members'];oldraw=old['oldRaw'];oldcapture=old['oldCapturePins']
 need(type(members)is dict and len(members)==1130 and len({n.casefold()for n in members})==1130 and all(pathlib.PurePosixPath(n).as_posix()==n and not n.startswith('/')and '..'not in pathlib.PurePosixPath(n).parts and type(v)is dict and set(v)=={'bytes','sha256'} and type(v['bytes'])is int and v['bytes']>=0 and re.fullmatch('[0-9a-f]{64}',v['sha256'])for n,v in members.items()),'full previous original CRC/digest key and pin schemas')
 m=''.join(v['sha256']+'  ./'+n+'\n'for n,v in sorted(members.items())if n!='SHA256SUMS').encode()
 need(pin(m)==members['SHA256SUMS']==oa['manifest'] and members['verified.json']==oa['formalVerified'] and all(members[k+'.exit']==pin(b'0\n')for k in ('runner','verify')) and members['verify.stderr']==pin(b''),'exact complete reconstructed old manifest/actual formal and both outcomes')
 need(set(oldraw)==set(old_raw_guard.make_expected()) and oldraw==old_raw_guard.make_expected() and len(oldraw)==640 and sum(v['bytes']for v in oldraw.values())==10485760 and oldraw=={n.removeprefix('primary/'):v for n,v in members.items()if n.startswith('primary/')},'all 640 literal original old actual raw')
 need(set(old['oldCompiler'])==set(PROFILES) and len(oldcapture)==33 and oldcapture=={n:v for n,v in members.items()if n.startswith(('debug/','release/','fetch.'))},'complete original selected captures')
 for p,c in old['oldCompiler'].items():
  span=c['primarySpan']
  need(c['exit']==101 and c['code']=='E0599' and (span['byte_start'],span['byte_end'],span['line_start'],span['line_end'],span['column_start'],span['column_end'])==(272,301,6,6,20,49) and span['file_name']in(API,'tests/'+TARGET+'.rs')and span['is_primary']is True and c['stdout']==oldcapture[p+'/api.stdout'] and c['stderr']==oldcapture[p+'/api.stderr'] and oldcapture[p+'/api.exit']==pin(b'101\n'),'original sole actual exact missing method/span '+p)
 need(prior['schema']=='tria-r97-retained-r96-admitted-scoped-actual-compact-v1' and prior['original']=={'run':52626547572,'job':162854268406,'artifact':18189561543,'terminal':'SUCCESS','archive':{'bytes':504947,'sha256':'4f36efacc9f6d007a279cac6043705a4b1ba139f9b91e405d2f1223144015883'},'log':{'bytes':467810,'sha256':'930755a256ce077a7f082d60b637c49e5489d374c18a76d5491c39e276389af6'}} and prior['originalNativeRunnerExit']==prior['originalHostedVerifierExit']==0 and prior['originalCrcMembers']==1276 and prior['originalManifestMembers']==1275 and prior['actualHardJoin']is True and prior['actualOldRawLiteral']==272 and prior['actualNewDesiredRaw']==160 and prior['actualTypedDenials']==236 and prior['actualAdjacentR95RawLiteral']==768,'genuine adjacent R96 corrected actual both green')
 need(prior['originalIndependentReceipt']=={'bytes':863210,'sha256':'1cf0a2a86b11c009a5295dd5acb737a557a0c55ded37008eb775a1bd99a6fe38'} and prior['originalManifest']=={'bytes':142669,'sha256':'fb2e1d035f64651e49ab70b049e561986acdd6fb38e2db57f98ec0b5247d7131'} and prior['originalVerified']=={'bytes':173200,'sha256':'62f67acd7b62a1a1b51a808ff684d940d64fad00c1a7c8bf92115c96c385cce1'} and prior['allOriginal1276MemberPinsLiteral']is True and prior['historicalR96OldRecovery']['actual']['run']==52613423679 and prior['historicalR95Corrected']['original']['run']==52590797854 and prior['historicalNotRerun']is True,'actual prior exact independent identities and historical recovery, not rerun')
 raw=prior['currentRaw'];need(len(raw)==432 and sum(v['bytes']for v in raw.values())==7077888 and raw=={n.removeprefix('retained-r96/'):v for n,v in members.items()if n.startswith('retained-r96/')} and old['priorR96Compact']==PRIOR_PIN,'all adjacent raw exact from both original actual origins')
 meta={'SHA256SUMS','base-source.sha256','bound-pins.json','cargo.txt','commands.txt','cross-owner-pins.json','fixture-pins.json','helper-check.txt','helper-pins.sha256','host.json','official-source-replay.txt','official-source.json','parser-pure.log','prior-r96.json','pure-oracle.json','raw-pure.log','runner.exit','rustc.txt','source-check-after.json','source-check-before.json','source.sha256','status-after.txt','verified.json','verify.exit','verify.stderr'}
 need(set(members)==meta|set(oldcapture)|{'primary/'+n for n in oldraw}|{'retained-r96/'+n for n in raw},'exact original 1130 partition')
 for a,b in [('prior-r96.json','prior-r96.json'),('base-source.sha256','base-source.sha256'),('source.sha256','canonical-source.sha256'),('bound-pins.json','old-bound-pins.json'),('fixture-pins.json','fixture-pins.json'),('cross-owner-pins.json','cross-owner-pins.json'),('official-source.json','official-source.json')]:
  need(members[a]==pin((P/b).read_bytes()),'literal original exact owner source pin '+a)
 for p in PROFILES:
  need(old['oldMarkers'][p][LEGACY]==old_raw_guard.markers() and all(old['oldMarkers'][p][name]==prior['actualMarkers'][p][name]and len(prior['actualMarkers'][p][name])==count for _,_,name,_,count in RETAINED),'old actual ordered markers, prior retained '+p)
 off=strict((P/'official-source.json').read_bytes())
 need(old['official']=={'artifact':18199931091,'archive':{'bytes':4489862,'sha256':'ebdd04a7236f66ba709137181e577262ee6e077a018c303b0ee83c0517fc6750'},'log':{'bytes':109049,'sha256':'087532e3dbb635ab4ddae8f1be9bf55ea77840e94402fb1969974aadcdea9dc6'},'tar':{k:off['tar'][k]for k in ('bytes','sha256')},'modules':off['modules'],'actualReusedPriorArtifact':18174990589,'noNewNpmFetch':True},'actual genuine old official exact')
 return old,prior
def main(E):
 def read(n):return(E/n).read_bytes()
 def lit(n,b):need(read(n)==b,'actual literal '+n)
 lit('parser-pure.log',b'R97_PUNCTUAL_CORRECTED_PARSER_PURE_PASS negatives=20 actual_runtime=false\n')
 lit('raw-pure.log',b'R97_PUNCTUAL_CORRECTED_RAW_PURE_PASS cases=26 old=640 corrected=872 negatives=10 actual_runtime=false\n')
 lit('pure-oracle.json',(P/'expected.json').read_bytes())
 need(strict(read('pure-oracle.json'))==old_raw_guard.expected(),'exact frozen independent oracle')
 primary=E/'primary';files={q.relative_to(primary).as_posix():q.read_bytes()for q in primary.rglob('*')if q.is_file()}
 observed=raw_guard.check(files)
 need(observed['completeRawCount']==872 and observed['completeRawBytes']==14286848 and observed['expectedMarkersPerProfile']==306 and observed['literalWorkersProfiles']is True and observed['typedMarkerRowsPerProfile']==196 and observed['actualDesiredOldGapCases']==19 and observed['actualDesiredNeutralCases']==7,'complete current actual raw/marker/typed scope')
 old,prior=archived()
 for n,v in old['oldRaw'].items():need(observed['raw'][n]==v,'current complete literal original actual old raw '+n)
 raw=prior['currentRaw'];rr=E/'retained-r96'
 need(set(raw)=={q.relative_to(rr).as_posix()for q in rr.rglob('*')if q.is_file()},'adjacent actual whole exact path set')
 for n,v in raw.items():need(pin((rr/n).read_bytes())==v,'actual retained R96 current literal '+n)
 leg,des,atom=wants();cmds=['fetch\tcargo +1.101.0 fetch --locked --manifest-path crates/tria-render/Cargo.toml '];markers={};compiler={};capture={'fetch.'+e for e in ('exit','stdout','stderr')}
 src=strict(read('source-check-before.json'));host=strict(read('host.json'));lit('source-check-after.json',read('source-check-before.json'))
 need(set(host)=={'GITHUB_JOB','GITHUB_RUN_ATTEMPT','GITHUB_RUN_ID','GITHUB_SHA','RUNNER_ARCH','RUNNER_OS','GITHUB_WORKSPACE','RUNNER_TEMP','CARGO_TARGET_DIR'} and all(host[k]==os.environ[k]for k in host) and host['GITHUB_JOB']=='r97-punctual-lighting-corrected' and host['RUNNER_OS']=='Linux'and host['RUNNER_ARCH']=='X64'and int(host['GITHUB_RUN_ID'])>52651776346 and int(host['GITHUB_RUN_ATTEMPT'])>0,'actual new corrected host')
 need(canonical_abs(host['CARGO_TARGET_DIR'])==canonical_abs(host['RUNNER_TEMP'])/'r97-punctual-lighting-corrected-target' and canonical_abs(host['GITHUB_WORKSPACE'])==pathlib.Path.cwd().resolve(),'exact owner target and workspace')
 need(src['schema']=='tria-r97-punctual-lighting-corrected-source-v1' and src['baseRows']==392 and src['canonicalRows']==399 and src['preformatRows']==len(read('preformat-source.sha256').splitlines())==src['normalizedRows']==len(read('normalized-source.sha256').splitlines())==strict(read('formatter-origin.json'))['focusedSourceRows'] and src['allCurrentGitAndDiskExact'] is src['priorR96FourTreesLiteralExceptExactFixtureLint'] is src['actualOldFocusedTreesLiteral'] is True and src['helper']['commit']==host['GITHUB_SHA'] and src['oldActualCompact']==OLD_PIN and src['priorR96Compact']==PRIOR_PIN,'complete actual normalized source and original old/adjacent origins')
 for n,k in [('base-source.sha256','baseSource'),('canonical-source.sha256','canonicalSource'),('preformat-source.sha256','preformatSource'),('normalized-source.sha256','normalizedSource'),('preformat-changes.json','preformatChanges'),('formatter-origin.json','formatterOrigin'),('own-product-pins.json','ownProductPins')]:need(pin(read(n))==src[k],'exact actual source receipt '+n)
 api=pathlib.Path(API).read_bytes()
 for p in PROFILES:
  cmd='cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml'+(' --release'if p=='release'else '')
  phases=[('api',TARGET,None,None,0,0),('legacy','r97_punctual_lighting_legacy',LEGACY,leg,0,54),('desired','r97_punctual_lighting_desired',DESIRED,des,1,54),('atomic','r97_punctual_lighting_desired',ATOMIC,atom,1,198)]+[(phase,target,name,prior['actualMarkers'][p][name],filtered,count)for phase,target,name,filtered,count in RETAINED]
  markers[p]={}
  for phase,target,name,want,filtered,count in phases:
   label=p+'/'+phase;capture.update(label+'.'+e for e in ('exit','stdout','stderr'))
   suffix=' --no-run --message-format=json'if phase=='api'else' -- '+name+' --exact --show-output --test-threads=1'
   cmds.append(label+'\t'+cmd+' --test '+target+suffix+' ')
   if phase=='api':compiler[p]=compile_green(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),api,host['GITHUB_WORKSPACE'],p,host['CARGO_TARGET_DIR'])
   else:
    need(len(want)==count,'exact actual named marker count')
    markers[p][name]=named(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),name,target,want,filtered)
    if phase=='legacy'or phase.startswith('r96-'):need(markers[p][name]==old['oldMarkers'][p][name],'literal original actual old ordered markers '+name)
 need(markers['debug']==markers['release'] and sum(map(len,markers['debug'].values()))==496 and len(cmds)==15 and len(capture)==45,'496 actual ordered markers/profile and fifteen command captures')
 lit('commands.txt',('\n'.join(cmds)+'\n').encode());lit('fetch.exit',b'0\n');lit('runner.exit',b'0\n');lit('status-after.txt',b'')
 copies=('helper-pins.sha256','base-source.sha256','canonical-source.sha256','preformat-source.sha256','normalized-source.sha256','preformat-changes.json','formatter-origin.json','official-source.json','prior-r96.json','prior-r97-old.json','fixture-pins.json','cross-owner-pins.json','old-bound-pins.json','own-product-pins.json')
 for n in copies:lit(n,(P/n).read_bytes())
 rows=[]
 for l in read('helper-pins.sha256').decode().splitlines():
  h,n=l.split('  ',1);need(H(pathlib.Path(n).read_bytes())==h,'exact owner file '+n);rows.append(n+': OK')
 lit('helper-check.txt',('\n'.join(rows)+'\n').encode())
 off=strict(read('official-source.json'));lit('official-source-replay.txt',(json.dumps({'tar':{k:off['tar'][k]for k in ('bytes','sha256')},'modules':off['modules']},sort_keys=True,separators=(',',':'))+'\n').encode())
 need(read('rustc.txt').startswith(b'rustc 1.101.0 ')and read('cargo.txt').startswith(b'cargo 1.101.0 '),'actual pinned toolchain')
 metadata=set(copies)|{'helper-check.txt','source-check-before.json','source-check-after.json','official-source-replay.txt','pure-oracle.json','raw-pure.log','parser-pure.log','host.json','rustc.txt','cargo.txt','commands.txt','status-after.txt','runner.exit','verified.json','verify.stderr'}
 rawpaths={'primary/'+n for n in observed['raw']}|{'retained-r96/'+n for n in raw};paths={q.relative_to(E).as_posix()for q in E.rglob('*')if q.is_file()}
 need(len(metadata)==29 and len(capture)==45 and len(rawpaths)==1304 and paths==metadata|capture|rawpaths and len(paths)==1378 and all(not q.is_symlink()for q in E.rglob('*')),'exact prefinal inventory 1378')
 print(json.dumps({'schema':'tria-r97-punctual-lighting-corrected-actual-v1','source':src,'host':host,'actualApiBothGreenCompileOnly':True,'actualLegacyBothGreen':True,'actualDesiredAtomicBothGreen':True,'actualOldRawLiteral':640,'actualDesiredNewRaw':232,'actualTypedDenialLabelsPerWorker':98,'actualTypedMarkerRowsBothProfiles':392,'actualTypedTargetAttemptsBothProfiles':784,'actualFinalAtomicTargetAttemptsBothProfiles':8,'actualR96BothLegacyDesiredAtomicGreen':True,'actualR96RawLiteral':432,'actualMarkersPerProfile':496,'priorOld':{k:v for k,v in old.items()if k not in('members','oldRaw','oldMarkers','oldCapturePins')},'priorOldCompact':OLD_PIN,'priorR96':{k:v for k,v in prior.items()if k not in('currentRaw','actualMarkers')},'priorR96Compact':PRIOR_PIN,'observed':observed,'compilerGreen':compiler,'markers':markers,'capturePins':{n:pin(read(n))for n in sorted(capture)},'commands':pin(read('commands.txt')),'artifactExpectedMembers':1380},sort_keys=True,indent=2))
if __name__=='__main__':
 if sys.argv[1:]==['--self-test']:self_test();archived()
 elif sys.argv[1:]==['--archived-only']:archived();print('R97_PUNCTUAL_CORRECTED_ORIGINAL_ARCHIVE_COMPACT_PASS old=640 adjacent=432 actual_runtime=false')
 else:main(pathlib.Path(sys.argv[1]))
