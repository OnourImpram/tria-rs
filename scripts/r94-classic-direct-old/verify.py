#!/usr/bin/env python3
"""Actual old API failure and real healthy selected reference + exact previous R93 raw."""
import hashlib,json,os,pathlib,re,sys
P=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(P))
import oracle,raw_guard
H=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:{'bytes':len(b),'sha256':H(b)}
TARGET='r94_classic_direct_api'
API='crates/tria-render/tests/'+TARGET+'.rs'
METHOD='render_with_classic_direct_lighting'
API_PIN={'bytes':336,'sha256':'fbd301be98f8ba95204b2096858712a650a24d8cb127cce4d6c4c7eacd28f00f'}
PROFILES=('debug','release')
LEGACY='r94_legacy_existing_classic_reference_panels'
RETAINED=(
 ('r93-legacy','r93_displacement_legacy','r93_legacy_independent_authored_displacement',0,50),
 ('r93-desired','r93_displacement_desired','r93_desired_displaced_snapshot_and_queries',1,52),
 ('r93-atomic','r93_displacement_desired','r93_desired_displacement_atomic_denials',1,48),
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
 need((start,end,col,len(METHOD))==(282,317,20,35) and line=='    let _ = target.render_with_classic_direct_lighting(frame, &[], 1);','exact frozen method source')
 errors=[];finished=[];artifacts=[]
 for l in stdout.decode().splitlines():
  need(l.startswith('{'),'only structured Cargo output');d=strict(l)
  if d.get('reason')=='build-finished':finished.append(d['success'])
  if d.get('reason')=='compiler-artifact':artifacts.append(d['target']['name'])
  if d.get('reason')=='compiler-message' and d['message']['level']=='error':errors.append(d)
 need(finished==[False] and TARGET not in artifacts and len(errors)==1,'sole old compiler error and no API executable')
 d=errors[0];m=d['message'];ws=pathlib.PurePosixPath(workspace)
 need(ws.is_absolute() and '..'not in ws.parts and d['target']['src_path']==str(ws/API) and d['manifest_path']==str(ws/'crates/tria-render/Cargo.toml'),'exact Cargo target and manifest')
 need(d['target']['name']==TARGET and d['target']['kind']==['test'] and m['code']['code']=='E0599' and re.fullmatch(r'no method named \x60render_with_classic_direct_lighting\x60 found for mutable reference \x60&mut (?:tria_render::)?SoftwareFramebuffer\x60 in the current scope',m['message'])is not None,'sole exact missing method and receiver')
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
 a=raw_guard.markers('old');need(len(a)==58 and a==[f'R94_CLASSIC_LEGACY case={n} workers={w} old_baked_raw=exact'for w in(1,4)for n in oracle.CASES],'frozen old markers')
 return a
def self_test():
 api=pathlib.Path(API).read_bytes();line=api.decode().splitlines()[5];ws='/home/runner/work/tria-rs/tria-rs'
 s={'is_primary':True,'file_name':'tests/'+TARGET+'.rs','byte_start':282,'byte_end':317,'line_start':6,'line_end':6,'column_start':20,'column_end':55,'text':[{'text':line,'highlight_start':20,'highlight_end':55}],'expansion':None}
 msg={'reason':'compiler-message','target':{'name':TARGET,'kind':['test'],'src_path':ws+'/'+API},'manifest_path':ws+'/crates/tria-render/Cargo.toml','message':{'level':'error','code':{'code':'E0599'},'message':'no method named '+chr(96)+METHOD+chr(96)+' found for mutable reference '+chr(96)+'&mut SoftwareFramebuffer'+chr(96)+' in the current scope','spans':[s]}}
 done={'reason':'build-finished','success':False}
 pack=lambda rows:('\n'.join(json.dumps(x)for x in rows)+'\n').encode()
 err=('error: could not compile '+chr(96)+'tria-render'+chr(96)+' (test "'+TARGET+'") due to 1 previous error\n').encode()
 cr=lambda rows,rc=b'101\n',e=err:compile_red(pack(rows),e,rc,api,ws)
 cr([msg,done]);cr([{**msg,'message':{**msg['message'],'spans':[{**s,'file_name':API}]}},done])
 name=LEGACY;target='r94_classic_direct_legacy';want=wanted()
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
 print('R94_CLASSIC_OLD_PARSER_PURE_PASS negatives=13 actual_runtime=false')
def main(E):
 def read(n):return (E/n).read_bytes()
 def lit(n,b):need(read(n)==b,'actual literal '+n)
 lit('parser-pure.log',b'R94_CLASSIC_OLD_PARSER_PURE_PASS negatives=13 actual_runtime=false\n')
 lit('raw-pure.log',b'R94_CLASSIC_PURE_ORACLE_PASS panels=29 old=456 corrected=704 negative=8 actual_runtime=false\n')
 lit('pure-oracle.json',(P/'expected.json').read_bytes())
 need(strict(read('pure-oracle.json'))==oracle.expected(),'exact independent analytic expectation')
 primary=E/'primary';files={q.relative_to(primary).as_posix():q.read_bytes()for q in primary.rglob('*')if q.is_file()}
 observed=raw_guard.check('old',files)
 need(observed['completeRawCount']==456 and observed['completeRawBytes']==7471104 and observed['expectedMarkerCountPerProfile']==58 and observed['literalProfilesWorkers']is True,'all own actual old raw and independent exact reference')
 priorb=(P/'prior-r93.json').read_bytes();bound=strict((P/'bound-pins.json').read_bytes())
 need(pin(priorb)==bound['prior'],'exact prior compact pin from bound source')
 prior=strict(priorb)
 need(prior['schema']=='tria-r94-retained-r93-admitted-current-actual-compact-v1'and prior['original']['run']==52507580669 and prior['original']['job']==162445144603 and prior['original']['artifact']==18138876655 and prior['original']['terminal']=='FAILURE'and prior['original']['archive']=={'bytes':814994,'sha256':'bddb22f90ae816dd7f5bbf1ba7157079b5815fce06e0914797b2b434e0d7bdb2'}and prior['originalNativeRunnerExit']==0 and prior['originalHostedVerifierExit']==1 and prior['originalManifestMembers']==2509 and prior['originalCrcMembers']==2510 and prior['supplement']['terminal']=='SUCCESS'and prior['supplement']['run']==52509278621 and prior['supplement']['job']==162450621840 and prior['supplement']['artifact']==18142610027 and prior['supplement']['noNativeRerun']is True,'actual prior original failure and hosted archive-only supplement success kept distinct')
 need(prior['originalIndependentReceipt']=={'bytes':1033537,'sha256':'bdccad7c38f00dd36dc1eff2c8f1b42a82732a8c10470bf9e4a0a95a51fe2ee9'} and prior['supplementIndependentReceipt']=={'bytes':14769,'sha256':'34b3e33ee1079485cb1ea910ef8546997258ff5609291e85d66eb0152add8a36'}and prior['mainNativeIndependentReceipt']=={'bytes':13769,'sha256':'24aa2c6d875ed5f589dde0725893d9618230274ba806b4c4d929e31500629ab4'}and prior['mainGraphicsIndependentReceipt']=={'bytes':362129,'sha256':'4c41cfdf00a304bd895b73166e143f605574de849818c836125aa4e285ce7fc8'},'exact admitted current and main independent origins')
 raw=prior['currentRaw'];rr=E/'retained-r93'
 need(len(raw)==924 and set(raw)=={q.relative_to(rr).as_posix()for q in rr.rglob('*')if q.is_file()} and sum(v['bytes']for v in raw.values())==11018384 and H(json.dumps(raw,sort_keys=True,separators=(',',':')).encode())=='96d3b1011534f74a3bd591a7919008e5f7a7113f6f9d1b167ad6e5bc1c67aa91','full previously admitted R93 924 raw pin map')
 for n,v in raw.items():need(pin((rr/n).read_bytes())==v,'exact current previous R93 raw '+n)
 cmds=['fetch\tcargo +1.101.0 fetch --locked --manifest-path crates/tria-render/Cargo.toml '];markers={};compiler={};capture={'fetch.'+e for e in('exit','stdout','stderr')}
 for p in PROFILES:
  cmd='cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml'+(' --release'if p=='release'else '')
  phases=[('api',TARGET,None,None,0,0),('legacy','r94_classic_direct_legacy',LEGACY,wanted(),0,58)]+[(phase,target,name,prior['actualMarkers'][p][name],filtered,count)for phase,target,name,filtered,count in RETAINED]
  markers[p]={}
  for phase,target,name,expect,filtered,count in phases:
   label=p+'/'+phase;capture.update(label+'.'+e for e in('exit','stdout','stderr'))
   suffix=' --no-run --message-format=json'if phase=='api'else' -- '+name+' --exact --show-output --test-threads=1'
   cmds.append(label+'\t'+cmd+' --test '+target+suffix+' ')
   if phase=='api':compiler[p]=compile_red(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),pathlib.Path(API).read_bytes(),os.environ['GITHUB_WORKSPACE'])
   else:
    need(len(expect)==count,'exact named full marker count')
    markers[p][name]=named(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),name,target,expect,filtered)
 need(markers['debug']==markers['release']and sum(map(len,markers['debug'].values()))==208 and len(cmds)==11 and len(capture)==33,'complete208 markers/profile and eleven command captures')
 lit('commands.txt',('\n'.join(cmds)+'\n').encode());lit('fetch.exit',b'0\n');lit('runner.exit',b'0\n');lit('status-after.txt',b'')
 meta_copies=('helper-pins.sha256','base-source.sha256','source.sha256','fixture-pins.json','cross-owner-pins.json','official-source.json','prior-r93.json','bound-pins.json')
 for n in meta_copies:lit(n,(P/n).read_bytes())
 rows=[]
 for l in read('helper-pins.sha256').decode().splitlines():
  h,n=l.split('  ',1);need(H(pathlib.Path(n).read_bytes())==h,'exact owner file '+n);rows.append(n+': OK')
 lit('helper-check.txt',('\n'.join(rows)+'\n').encode())
 off=strict(read('official-source.json'));lit('official-source-replay.txt',(json.dumps({'tar':off['tar'],'modules':off['modules']},sort_keys=True,separators=(',',':'))+'\n').encode())
 lit('source-check-after.json',read('source-check-before.json'))
 src=strict(read('source-check-before.json'));host=strict(read('host.json'));cross=strict(read('cross-owner-pins.json'))
 need(src['schema']=='tria-r94-classic-direct-old-source-v1'and src['baseRows']==366 and src['canonicalRows']==373 and src['ownFixtureRows']==4 and src['crossOwnerRows']==3 and src['crossOwnerSource']==cross and src['allCurrentGitAndDiskExact']is True and src['priorR93NormalizedHelperMainSameFocusedSource']is True and src['helper']['commit']==host['GITHUB_SHA'] and src['baseSource']==pin(read('base-source.sha256')) and src['canonicalSource']==pin(read('source.sha256')) and src['fixturePins']==pin(read('fixture-pins.json')) and src['crossOwnerPins']==pin(read('cross-owner-pins.json')) and src['boundPins']==pin(read('bound-pins.json')),'actual source before-after, exact complete projection')
 need(host['GITHUB_JOB']=='r94-classic-direct-old'and host['RUNNER_OS']=='Linux'and host['RUNNER_ARCH']=='X64'and int(host['GITHUB_RUN_ID'])>52522379645 and int(host['GITHUB_RUN_ATTEMPT'])>0,'new exact actual hosted job identity')
 need(read('rustc.txt').startswith(b'rustc 1.101.0 ')and read('cargo.txt').startswith(b'cargo 1.101.0 '),'actual pinned toolchain')
 metadata=set(meta_copies)|{'helper-check.txt','source-check-before.json','source-check-after.json','official-source-replay.txt','pure-oracle.json','raw-pure.log','parser-pure.log','host.json','rustc.txt','cargo.txt','commands.txt','status-after.txt','runner.exit','verified.json','verify.stderr'}
 rawpaths={'primary/'+n for n in observed['raw']}|{'retained-r93/'+n for n in raw}
 paths={q.relative_to(E).as_posix()for q in E.rglob('*')if q.is_file()}
 need(len(metadata)==23 and len(capture)==33 and len(rawpaths)==1380 and paths==metadata|capture|rawpaths and len(paths)==1436 and all(not q.is_symlink()for q in E.rglob('*')),'complete exact prefinal artifact inventory')
 print(json.dumps({'schema':'tria-r94-classic-direct-old-actual-v1','source':src,'host':host,'actualOldApiBothRed':True,'actualLegacyBothGreen':True,'actualR94DesiredNotRun':True,'actualR93RetainedLegacyDesiredAtomicBothGreen':True,'actualR93RawLiteral':924,'actualR93MarkersPerProfile':150,'priorR93':{k:v for k,v in prior.items()if k not in('currentRaw','actualMarkers')},'priorCompact':pin(priorb),'observed':observed,'compilerRed':compiler,'markers':markers,'capturePins':{n:pin(read(n))for n in sorted(capture)},'commands':pin(read('commands.txt')),'artifactExpectedMembers':1438},sort_keys=True,indent=2))
if __name__=='__main__':
 if sys.argv[1:]==['--self-test']:self_test()
 else:main(pathlib.Path(sys.argv[1]))
