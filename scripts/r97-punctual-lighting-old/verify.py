#!/usr/bin/env python3
"""Actual old API failure and real healthy selected reference + exact adjacent R96 raw."""
import hashlib,json,os,pathlib,re,sys
P=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(P))
import oracle,raw_guard
H=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:{'bytes':len(b),'sha256':H(b)}
TARGET='r97_punctual_lighting_api'
API='crates/tria-render/tests/'+TARGET+'.rs'
METHOD='render_with_punctual_lighting'
API_PIN={'bytes':320,'sha256':'8baa05ed3bf1c37cd1a1caf3226543197711d7d553ef2d373887b2a6508e8811'}
PROFILES=('debug','release')
LEGACY='r97_legacy_punctual_lighting_complete_panels'
RETAINED=(
 ('r96-legacy','r96_flat_shading_legacy','r96_legacy_indexed_flat_shading_reference_panels',0,34),
 ('r96-desired','r96_flat_shading_desired','r96_desired_indexed_flat_shading_complete_panels',1,36),
 ('r96-atomic','r96_flat_shading_desired','r96_desired_indexed_flat_shading_atomic_denials',1,120),
)
def need(v,why):
 if not v:raise AssertionError(why)
def strict(b):
 def obj(rows):
  d={}
  for k,v in rows:need(k not in d,'duplicate JSON '+k);d[k]=v
  return d
 return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite JSON')))
def compile_red(stdout,stderr,rc,api,workspace):
 need(rc==b'101\n' and pin(api)==API_PIN,'actual expected old red exit and exact frozen sentinel')
 line=api.decode().splitlines()[5];start=api.index(METHOD.encode());end=start+len(METHOD);col=line.index(METHOD)+1
 need((start,end,col,len(METHOD))==(272,301,20,29) and line=='    let _ = target.render_with_punctual_lighting(frame, &[], 1);','exact frozen method source')
 errors=[];finished=[];artifacts=[]
 for l in stdout.decode().splitlines():
  need(l.startswith('{'),'only structured Cargo output');d=strict(l)
  if d.get('reason')=='build-finished':finished.append(d['success'])
  if d.get('reason')=='compiler-artifact':artifacts.append(d['target']['name'])
  if d.get('reason')=='compiler-message' and d['message']['level']=='error':errors.append(d)
 need(finished==[False] and TARGET not in artifacts and len(errors)==1,'sole old compiler error and no API executable')
 d=errors[0];m=d['message'];ws=pathlib.PurePosixPath(workspace)
 need(ws.is_absolute() and '..'not in ws.parts and d['target']['src_path']==str(ws/API) and d['manifest_path']==str(ws/'crates/tria-render/Cargo.toml'),'exact Cargo target and manifest')
 need(d['target']['name']==TARGET and d['target']['kind']==['test'] and m['code']['code']=='E0599' and re.fullmatch(r'no method named \x60render_with_punctual_lighting\x60 found for mutable reference \x60&mut (?:tria_render::)?SoftwareFramebuffer\x60 in the current scope',m['message'])is not None,'sole exact missing method and receiver')
 spans=[s for s in m['spans']if s['is_primary']]
 need(len(spans)==1,'one primary span');s=spans[0]
 need(s['file_name']in(API,'tests/'+TARGET+'.rs') and (s['byte_start'],s['byte_end'],s['line_start'],s['line_end'],s['column_start'],s['column_end'])==(start,end,6,6,col,col+len(METHOD)),'exact structured method span and target source path')
 need(s['text']==[{'text':line,'highlight_start':col,'highlight_end':col+len(METHOD)}]and s['expansion']is None,'literal whole source text from structured diagnostic')
 err=stderr.decode()
 need('test result:'not in err and b'test result:'not in stdout and 'Running tests/'not in err,'old compile only, no desired runtime')
 need(err.count('could not compile '+chr(96)+'tria-render'+chr(96)+' (test "'+TARGET+'") due to 1 previous error')==1,'actual sole Cargo failure summary')
 return {'exit':101,'code':'E0599','primarySpan':s,'stdout':pin(stdout),'stderr':pin(stderr)}
def named(stdout,stderr,rc,name,target,expected,filtered):
 need(rc==b'0\n','actual healthy runtime exit '+name)
 e=stderr.decode()
 need(not re.search(r'(?m)^error(?:\[|:)|panicked at|FAILED',e)and e.count('Running tests/')==1 and e.count('Running tests/'+target+'.rs (')==1,'one selected healthy target '+target)
 rows=[l for l in stdout.decode().splitlines()if l]
 need(rows[:4]==['running 1 test','test '+name+' ... ok','successes:','---- '+name+' stdout ----'],'strict actual --show-output header '+name)
 need(rows[-3:-1]==['successes:','    '+name]and re.fullmatch(r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; '+str(filtered)+r' filtered out; finished in [0-9.]+s',rows[-1])is not None,'actual named terminal result/filter count '+name)
 need(rows[4:-3]==expected,'all ordered actual marker rows '+name)
 return rows[4:-3]
def wanted():
 a=raw_guard.markers();need(len(a)==54 and a==[m for w in (1,4) for m in ([f'R97_PUNCTUAL_LEGACY case={n} workers={w} full_old_and_two_bakes=exact'for n in oracle.CASES]+[f'R97_PUNCTUAL_NO_CALL workers={w} no_api_call_controls=exact'])],'frozen old markers')
 return a
def self_test():
 api=pathlib.Path(API).read_bytes();line=api.decode().splitlines()[5];ws='/home/runner/work/tria-rs/tria-rs'
 s={'is_primary':True,'file_name':'tests/'+TARGET+'.rs','byte_start':272,'byte_end':301,'line_start':6,'line_end':6,'column_start':20,'column_end':49,'text':[{'text':line,'highlight_start':20,'highlight_end':49}],'expansion':None}
 msg={'reason':'compiler-message','target':{'name':TARGET,'kind':['test'],'src_path':ws+'/'+API},'manifest_path':ws+'/crates/tria-render/Cargo.toml','message':{'level':'error','code':{'code':'E0599'},'message':'no method named '+chr(96)+METHOD+chr(96)+' found for mutable reference '+chr(96)+'&mut SoftwareFramebuffer'+chr(96)+' in the current scope','spans':[s]}}
 done={'reason':'build-finished','success':False}
 pack=lambda rows:('\n'.join(json.dumps(x)for x in rows)+'\n').encode()
 err=('error: could not compile '+chr(96)+'tria-render'+chr(96)+' (test "'+TARGET+'") due to 1 previous error\n').encode()
 cr=lambda rows,rc=b'101\n',e=err:compile_red(pack(rows),e,rc,api,ws)
 cr([msg,done]);cr([{**msg,'message':{**msg['message'],'spans':[{**s,'file_name':API}]}},done])
 name=LEGACY;target='r97_punctual_lighting_legacy';want=wanted()
 log=lambda rows,filtered:('\n'.join(['running 1 test','test '+name+' ... ok','successes:','---- '+name+' stdout ----',*rows,'successes:','    '+name,f'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; {filtered} filtered out; finished in 0.00s'])+'\n').encode()
 en=('     Running tests/'+target+'.rs (/tmp/test)\n').encode()
 named(log(want,0),en,b'0\n',name,target,want,0)
 bad=[]
 def reject(label,fn):
  try:fn()
  except (AssertionError,KeyError,ValueError,TypeError):bad.append(label)
  else:raise AssertionError('synthetic negative accepted '+label)
 change=lambda **kw:{**msg,'message':{**msg['message'],**kw}}
 span=lambda **kw:change(spans=[{**s,**kw}])
 reject('wrong-code',lambda:cr([change(code={'code':'E0432'}),done]))
 reject('extra-error',lambda:cr([msg,msg,done]))
 reject('wrong-receiver',lambda:cr([change(message=msg['message']['message'].replace('&mut SoftwareFramebuffer','&mut Frame')),done]))
 reject('wrong-span',lambda:cr([span(column_start=21),done]))
 reject('wrong-file',lambda:cr([span(file_name='unrelated/tests/'+TARGET+'.rs'),done]))
 reject('wrong-target',lambda:cr([{**msg,'target':{**msg['target'],'src_path':ws+'/x/'+API}},done]))
 reject('wrong-manifest',lambda:cr([{**msg,'manifest_path':ws+'/Cargo.toml'},done]))
 reject('wrong-source-text',lambda:cr([span(text=[{**s['text'][0],'text':line[:-1]}]),done]))
 reject('fake-red',lambda:cr([msg,{**done,'success':True}]))
 reject('runtime-missing-marker',lambda:named(log(want[:-1],0),en,b'0\n',name,target,want,0))
 reject('runtime-extra-marker',lambda:named(log([*want,'unexpected'],0),en,b'0\n',name,target,want,0))
 reject('runtime-filter-count',lambda:named(log(want,1),en,b'0\n',name,target,want,0))
 reject('runtime-second-target',lambda:named(log(want,0),en+en,b'0\n',name,target,want,0))
 need(len(bad)==13,'all 13 parser negatives')
 print('R97_PUNCTUAL_OLD_PARSER_PURE_PASS negatives=13 actual_runtime=false')
PRIOR_PIN={'bytes': 165990, 'sha256': '43e63bed001e24fef0c031dc94ef1ac7607ec858b08b18edea49af0485157d97'}
RETAINED_RAW_SHA='5b312932f7a8d0196861721787c25e3cd688a6493caac78943e9a94cbe11a24a'

def main(E):
 def read(n):return (E/n).read_bytes()
 def lit(n,b):need(read(n)==b,'actual literal '+n)
 lit('parser-pure.log',b'R97_PUNCTUAL_OLD_PARSER_PURE_PASS negatives=13 actual_runtime=false\n')
 lit('raw-pure.log',b'R97_PUNCTUAL_RAW_PURE_PASS cases=26 old=640 negatives=8 actual_runtime=false\n')
 lit('pure-oracle.json',(P/'expected.json').read_bytes())
 need(strict(read('pure-oracle.json'))==raw_guard.expected(),'exact pure independent analytic expectation')
 primary=E/'primary';files={q.relative_to(primary).as_posix():q.read_bytes()for q in primary.rglob('*')if q.is_file()}
 observed=raw_guard.check(files)
 need(observed['completeRawCount']==640 and observed['completeRawBytes']==10485760 and observed['expectedMarkersPerProfile']==54 and observed['literalWorkersProfiles']is True,'all own actual old raw and independent reference')
 priorb=(P/'prior-r96.json').read_bytes();bound=strict((P/'bound-pins.json').read_bytes())
 need(pin(priorb)==bound['prior']==PRIOR_PIN,'exact bound prior actual compact pin')
 prior=strict(priorb)
 need(prior['schema']=='tria-r97-retained-r96-admitted-scoped-actual-compact-v1' and prior['original']=={'run':52626547572,'job':162854268406,'artifact':18189561543,'terminal':'SUCCESS','archive':{'bytes':504947,'sha256':'4f36efacc9f6d007a279cac6043705a4b1ba139f9b91e405d2f1223144015883'},'log':{'bytes':467810,'sha256':'930755a256ce077a7f082d60b637c49e5489d374c18a76d5491c39e276389af6'}} and prior['originalNativeRunnerExit']==prior['originalHostedVerifierExit']==0 and prior['originalCrcMembers']==1276 and prior['originalManifestMembers']==1275 and prior['actualHardJoin'] is True and prior['actualOldRawLiteral']==272 and prior['actualNewDesiredRaw']==160 and prior['actualTypedDenials']==236 and prior['actualAdjacentR95RawLiteral']==768,'genuine adjacent corrected CPU original native and verifier both successful')
 need(prior['originalIndependentReceipt']=={'bytes':863210,'sha256':'1cf0a2a86b11c009a5295dd5acb737a557a0c55ded37008eb775a1bd99a6fe38'} and prior['originalManifest']=={'bytes':142669,'sha256':'fb2e1d035f64651e49ab70b049e561986acdd6fb38e2db57f98ec0b5247d7131'} and prior['originalVerified']=={'bytes':173200,'sha256':'62f67acd7b62a1a1b51a808ff684d940d64fad00c1a7c8bf92115c96c385cce1'} and prior['allOriginal1276MemberPinsLiteral'] is True and prior['historicalR96OldRecovery']['actual']['run']==52613423679 and prior['historicalR96OldRecovery']['actual']['artifact']==18183717134 and prior['historicalR95Corrected']['original']['run']==52590797854 and prior['historicalNotRerun']is True,'independent historical original and distinct skipped/recovery chronology; no fabricated rerun')
 raw=prior['currentRaw'];rr=E/'retained-r96'
 need(len(raw)==432 and set(raw)=={q.relative_to(rr).as_posix()for q in rr.rglob('*')if q.is_file()} and sum(v['bytes']for v in raw.values())==7077888 and H(json.dumps(raw,sort_keys=True,separators=(',',':')).encode())==RETAINED_RAW_SHA,'complete adjacent R96 432 raw map')
 for n,v in raw.items():need(pin((rr/n).read_bytes())==v,'actual adjacent current literal R96 '+n)
 cmds=['fetch\tcargo +1.101.0 fetch --locked --manifest-path crates/tria-render/Cargo.toml '];markers={};compiler={};capture={'fetch.'+e for e in('exit','stdout','stderr')}
 for p in PROFILES:
  cmd='cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml'+(' --release'if p=='release'else '')
  phases=[('api',TARGET,None,None,0,0),('legacy','r97_punctual_lighting_legacy',LEGACY,wanted(),0,54)]+[(phase,target,name,prior['actualMarkers'][p][name],filtered,count)for phase,target,name,filtered,count in RETAINED]
  markers[p]={}
  for phase,target,name,expect,filtered,count in phases:
   label=p+'/'+phase;capture.update(label+'.'+e for e in('exit','stdout','stderr'))
   suffix=' --no-run --message-format=json'if phase=='api'else' -- '+name+' --exact --show-output --test-threads=1'
   cmds.append(label+'\t'+cmd+' --test '+target+suffix+' ')
   if phase=='api':compiler[p]=compile_red(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),pathlib.Path(API).read_bytes(),os.environ['GITHUB_WORKSPACE'])
   else:
    need(len(expect)==count,'exact named markers');markers[p][name]=named(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),name,target,expect,filtered)
 need(markers['debug']==markers['release'] and sum(map(len,markers['debug'].values()))==244 and len(cmds)==11 and len(capture)==33,'complete actual 244 markers/profile and eleven command captures')
 lit('commands.txt',('\n'.join(cmds)+'\n').encode());lit('fetch.exit',b'0\n');lit('runner.exit',b'0\n');lit('status-after.txt',b'')
 meta_copies=('helper-pins.sha256','base-source.sha256','source.sha256','fixture-pins.json','cross-owner-pins.json','official-source.json','prior-r96.json','bound-pins.json')
 for n in meta_copies:lit(n,(P/n).read_bytes())
 rows=[]
 for l in read('helper-pins.sha256').decode().splitlines():
  h,n=l.split('  ',1);need(H(pathlib.Path(n).read_bytes())==h,'exact owner file '+n);rows.append(n+': OK')
 lit('helper-check.txt',('\n'.join(rows)+'\n').encode())
 off=strict(read('official-source.json'));lit('official-source-replay.txt',(json.dumps({'tar':{k:off['tar'][k]for k in ('bytes','sha256')},'modules':off['modules']},sort_keys=True,separators=(',',':'))+'\n').encode())
 lit('source-check-after.json',read('source-check-before.json'))
 src=strict(read('source-check-before.json'));host=strict(read('host.json'));cross=strict(read('cross-owner-pins.json'))
 need(src['schema']=='tria-r97-punctual-lighting-old-source-v1' and src['baseRows']==392 and src['canonicalRows']==399 and src['ownFixtureRows']==4 and src['crossOwnerRows']==3 and src['crossOwnerSource']==cross and src['allCurrentGitAndDiskExact']is True and src['priorR96FocusedSourceExactExceptFixtureLint']is True and src['helper']['commit']==host['GITHUB_SHA'] and src['baseSource']==pin(read('base-source.sha256')) and src['canonicalSource']==pin(read('source.sha256')) and src['fixturePins']==pin(read('fixture-pins.json')) and src['crossOwnerPins']==pin(read('cross-owner-pins.json')) and src['boundPins']==pin(read('bound-pins.json')),'actual source before-after, exact complete projection')
 need(set(host)=={'GITHUB_JOB','GITHUB_RUN_ATTEMPT','GITHUB_RUN_ID','GITHUB_SHA','RUNNER_ARCH','RUNNER_OS','GITHUB_WORKSPACE','RUNNER_TEMP','CARGO_TARGET_DIR'} and all(host[k]==os.environ[k] for k in host) and host['CARGO_TARGET_DIR']==host['RUNNER_TEMP']+'/r97-punctual-lighting-old-target' and host['GITHUB_JOB']=='r97-punctual-lighting-old' and host['RUNNER_OS']=='Linux' and host['RUNNER_ARCH']=='X64' and int(host['GITHUB_RUN_ID'])>52642260119 and int(host['GITHUB_RUN_ATTEMPT'])>0,'new actual hosted job')
 need(read('rustc.txt').startswith(b'rustc 1.101.0 ')and read('cargo.txt').startswith(b'cargo 1.101.0 '),'actual pinned toolchain')
 metadata=set(meta_copies)|{'helper-check.txt','source-check-before.json','source-check-after.json','official-source-replay.txt','pure-oracle.json','raw-pure.log','parser-pure.log','host.json','rustc.txt','cargo.txt','commands.txt','status-after.txt','runner.exit','verified.json','verify.stderr'}
 rawpaths={'primary/'+n for n in observed['raw']}|{'retained-r96/'+n for n in raw}
 paths={q.relative_to(E).as_posix()for q in E.rglob('*')if q.is_file()}
 need(len(metadata)==23 and len(capture)==33 and len(rawpaths)==1072 and paths==metadata|capture|rawpaths and len(paths)==1128 and all(not q.is_symlink()for q in E.rglob('*')),'complete exact prefinal archive1128')
 print(json.dumps({'schema':'tria-r97-punctual-lighting-old-actual-v1','source':src,'host':host,'actualOldApiBothRed':True,'actualLegacyBothGreen':True,'actualR97DesiredNotRun':True,'actualR96RetainedLegacyDesiredAtomicBothGreen':True,'actualR96RawLiteral':432,'actualR96MarkersPerProfile':190,'priorR96':{k:v for k,v in prior.items()if k not in('currentRaw','actualMarkers')},'priorCompact':pin(priorb),'observed':observed,'compilerRed':compiler,'markers':markers,'capturePins':{n:pin(read(n))for n in sorted(capture)},'commands':pin(read('commands.txt')),'artifactExpectedMembers':1130},sort_keys=True,indent=2))
if __name__=='__main__':
 if sys.argv[1:]==['--self-test']:self_test()
 else:main(pathlib.Path(sys.argv[1]))
