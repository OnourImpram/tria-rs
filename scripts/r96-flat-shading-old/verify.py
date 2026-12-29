#!/usr/bin/env python3
"""Actual old API failure and real healthy selected reference + exact previous R95 raw."""
import hashlib,json,os,pathlib,re,sys
P=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(P))
import oracle,raw_guard
H=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:{'bytes':len(b),'sha256':H(b)}
TARGET='r96_flat_shading_api'
API='crates/tria-render/tests/'+TARGET+'.rs'
METHOD='render_with_flat_shading'
API_PIN={'bytes': 299, 'sha256': '0748c79cdf5eedd75fceb1401c0c9a9a3fd91e7acf31a46593380f6af4710516'}
PROFILES=('debug','release')
LEGACY='r96_legacy_indexed_flat_shading_reference_panels'
RETAINED=(
 ('r95-legacy','r95_view_depth_fog_legacy','r95_legacy_view_depth_fog_reference_panels',0,64),
 ('r95-desired','r95_view_depth_fog_desired','r95_desired_view_depth_fog_complete_panels',1,66),
 ('r95-atomic','r95_view_depth_fog_desired','r95_desired_view_depth_fog_atomic_denials',1,136),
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
 need((start,end,col,len(METHOD))==(256,280,20,24) and line=='    let _ = target.render_with_flat_shading(frame, &[], 1);','exact frozen method source')
 errors=[];finished=[];artifacts=[]
 for l in stdout.decode().splitlines():
  need(l.startswith('{'),'only structured Cargo output');d=strict(l)
  if d.get('reason')=='build-finished':finished.append(d['success'])
  if d.get('reason')=='compiler-artifact':artifacts.append(d['target']['name'])
  if d.get('reason')=='compiler-message' and d['message']['level']=='error':errors.append(d)
 need(finished==[False] and TARGET not in artifacts and len(errors)==1,'sole old compiler error and no API executable')
 d=errors[0];m=d['message'];ws=pathlib.PurePosixPath(workspace)
 need(ws.is_absolute() and '..'not in ws.parts and d['target']['src_path']==str(ws/API) and d['manifest_path']==str(ws/'crates/tria-render/Cargo.toml'),'exact Cargo target and manifest')
 need(d['target']['name']==TARGET and d['target']['kind']==['test'] and m['code']['code']=='E0599' and re.fullmatch(r'no method named \x60render_with_flat_shading\x60 found for mutable reference \x60&mut (?:tria_render::)?SoftwareFramebuffer\x60 in the current scope',m['message'])is not None,'sole exact missing method and receiver')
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
 a=raw_guard.markers('old');need(len(a)==34 and a==[f'R96_FLAT_LEGACY case={n} workers={w} old_baked_complete=exact'for w in(1,4)for n in oracle.C],'frozen old markers')
 return a
def self_test():
 api=pathlib.Path(API).read_bytes();line=api.decode().splitlines()[5];ws='/home/runner/work/tria-rs/tria-rs'
 s={'is_primary':True,'file_name':'tests/'+TARGET+'.rs','byte_start':256,'byte_end':280,'line_start':6,'line_end':6,'column_start':20,'column_end':44,'text':[{'text':line,'highlight_start':20,'highlight_end':44}],'expansion':None}
 msg={'reason':'compiler-message','target':{'name':TARGET,'kind':['test'],'src_path':ws+'/'+API},'manifest_path':ws+'/crates/tria-render/Cargo.toml','message':{'level':'error','code':{'code':'E0599'},'message':'no method named '+chr(96)+METHOD+chr(96)+' found for mutable reference '+chr(96)+'&mut SoftwareFramebuffer'+chr(96)+' in the current scope','spans':[s]}}
 done={'reason':'build-finished','success':False}
 pack=lambda rows:('\n'.join(json.dumps(x)for x in rows)+'\n').encode()
 err=('error: could not compile '+chr(96)+'tria-render'+chr(96)+' (test "'+TARGET+'") due to 1 previous error\n').encode()
 cr=lambda rows,rc=b'101\n',e=err:compile_red(pack(rows),e,rc,api,ws)
 cr([msg,done]);cr([{**msg,'message':{**msg['message'],'spans':[{**s,'file_name':API}]}},done])
 name=LEGACY;target='r96_flat_shading_legacy';want=wanted()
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
 print('R96_FLAT_OLD_PARSER_PURE_PASS negatives=13 actual_runtime=false')
PRIOR_PIN={'bytes': 164387, 'sha256': '262491cfaadd516b34686fadd77624c6b369e1a7232f50b2fc17a9d83b71d02a'}
RETAINED_RAW_SHA='535c7e4d469e2ac182371e2a7201228f1fc993da0ea5a10578dbc3458a137044'

def main(E):
 def read(n):return (E/n).read_bytes()
 def lit(n,b):need(read(n)==b,'actual literal '+n)
 lit('parser-pure.log',b'R96_FLAT_OLD_PARSER_PURE_PASS negatives=13 actual_runtime=false\n')
 lit('raw-pure.log',b'R96_FLAT_PURE_ORACLE_PASS panels=17 old=272 corrected=432 negative=8 actual_runtime=false\n')
 lit('pure-oracle.json',(P/'expected.json').read_bytes())
 need(strict(read('pure-oracle.json'))==oracle.plan(),'exact pure independent analytic expectation')
 primary=E/'primary';files={q.relative_to(primary).as_posix():q.read_bytes()for q in primary.rglob('*')if q.is_file()}
 observed=raw_guard.check('old',files)
 need(observed['completeRawCount']==272 and observed['completeRawBytes']==4456448 and observed['expectedMarkersPerProfile']==34 and observed['literalWorkersProfiles']is True,'all own actual old raw and independent reference')
 priorb=(P/'prior-r95.json').read_bytes();bound=strict((P/'bound-pins.json').read_bytes())
 need(pin(priorb)==bound['prior']==PRIOR_PIN,'exact bound prior actual compact pin')
 prior=strict(priorb)
 need(prior['schema']=='tria-r96-retained-r95-admitted-scoped-actual-compact-v1' and prior['original']=={'run': 52590797854, 'job': 162731800184, 'artifact': 18172324810, 'terminal': 'SUCCESS', 'archive': {'bytes': 526157, 'sha256': '72284d7a1fdda3628bedb6be5649aa6d34a824b64f23a145c382e47d5a142516'}, 'log': {'bytes': 590236, 'sha256': '90445ca442748ab1af22627acf76052903b8f92d9aac98d5b8d7650054afa488'}} and prior['originalNativeRunnerExit']==prior['originalHostedVerifierExit']==0 and prior['originalCrcMembers']==1548 and prior['originalManifestMembers']==1547 and prior['actualHardJoin'] is True and prior['actualOldRawLiteral']==496 and prior['actualNewDesiredRaw']==272 and prior['actualTypedDenials']==268 and prior['actualAdjacentR94RawLiteral']==704,'genuine prior corrected CPU original native and verifier both successful')
 need(prior['originalIndependentReceipt']=={'bytes': 998582, 'sha256': '650ee3c49bb1635f539e5c012859602e58907f2c8edeae3cf962e0739de762da'} and prior['originalManifest']=={'bytes': 171421, 'sha256': '23af8da0bfa983f9280dfbff582e2c42ba0d59e60bbfc9c11e0b77e0c9650f7d'} and prior['originalVerified']=={'bytes': 234166, 'sha256': '91994848af78bd18d75895e09b25ecec474f581b209e6fe7fd836513551be949'} and prior['priorGenuineR95V1Old']=={'archive': {'bytes': 381089, 'sha256': '8b00a48e61a684bde3547ce369c13b56c266a871e697cb30e2ea9ee62e8cb32a'}, 'artifact': 18166524776, 'job': 162685129745, 'log': {'bytes': 421973, 'sha256': '633b04821b678bccd30180b4a0cfa3eea6a5ecd66edcd35aaac0da8d9e628f1d'}, 'run': 52577234163, 'terminal': 'SUCCESS'} and prior['historicalR94Original']=={'archive': {'bytes': 586168, 'sha256': '9bd66fbb330d709724ba4a29125582ffb56887a9c45df903e0f1af1417e4ab7b'}, 'artifact': 18154197713, 'job': 162571322579, 'log': {'bytes': 90346, 'sha256': '8a04edb540a0a8df7e884d48d8c64b3e5562c2d562e1876f1f8186d6e7d87983'}, 'run': 52544644691, 'terminal': 'FAILURE'} and prior['historicalR94ArchiveOnlySupplement']=={'run': 52549495373, 'job': 162587805258, 'artifact': 18156956428, 'terminal': 'SUCCESS', 'archive': {'bytes': 56261, 'sha256': '8f8373b1c918fb809d50f42fb77d57d9e170afe63ed452ce03b318dc221a5d92'}, 'log': {'bytes': 85494, 'sha256': '8eaca1ba6233a0b9782401c6fc24f49a5c0842cc05b0c99bf8819aff75260a8f'}, 'crcMembers': 17, 'manifestMembers': 16, 'noNativeRerun': True, 'repairReceipt': {'bytes': 453865, 'sha256': 'a3bb4b11d2a438b1028bb3ae6b93502e8669e416afb77c6ed6142ee1f6cdc370'}} and prior['historicalR94NotRerun'] is True,'independent original and distinct historical chronology; no fabricated rerun')
 raw=prior['currentRaw'];rr=E/'retained-r95'
 need(len(raw)==768 and set(raw)=={q.relative_to(rr).as_posix()for q in rr.rglob('*')if q.is_file()} and sum(v['bytes']for v in raw.values())==12582912 and H(json.dumps(raw,sort_keys=True,separators=(',',':')).encode())==RETAINED_RAW_SHA,'complete adjacent R95 768 raw map')
 for n,v in raw.items():need(pin((rr/n).read_bytes())==v,'actual adjacent current literal R95 '+n)
 cmds=['fetch\tcargo +1.101.0 fetch --locked --manifest-path crates/tria-render/Cargo.toml '];markers={};compiler={};capture={'fetch.'+e for e in('exit','stdout','stderr')}
 for p in PROFILES:
  cmd='cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml'+(' --release'if p=='release'else '')
  phases=[('api',TARGET,None,None,0,0),('legacy','r96_flat_shading_legacy',LEGACY,wanted(),0,34)]+[(phase,target,name,prior['actualMarkers'][p][name],filtered,count)for phase,target,name,filtered,count in RETAINED]
  markers[p]={}
  for phase,target,name,expect,filtered,count in phases:
   label=p+'/'+phase;capture.update(label+'.'+e for e in('exit','stdout','stderr'))
   suffix=' --no-run --message-format=json'if phase=='api'else' -- '+name+' --exact --show-output --test-threads=1'
   cmds.append(label+'\t'+cmd+' --test '+target+suffix+' ')
   if phase=='api':compiler[p]=compile_red(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),pathlib.Path(API).read_bytes(),os.environ['GITHUB_WORKSPACE'])
   else:
    need(len(expect)==count,'exact named markers');markers[p][name]=named(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),name,target,expect,filtered)
 need(markers['debug']==markers['release'] and sum(map(len,markers['debug'].values()))==300 and len(cmds)==11 and len(capture)==33,'complete actual 300 markers/profile and eleven command captures')
 lit('commands.txt',('\n'.join(cmds)+'\n').encode());lit('fetch.exit',b'0\n');lit('runner.exit',b'0\n');lit('status-after.txt',b'')
 meta_copies=('helper-pins.sha256','base-source.sha256','source.sha256','fixture-pins.json','cross-owner-pins.json','official-source.json','prior-r95.json','bound-pins.json')
 for n in meta_copies:lit(n,(P/n).read_bytes())
 rows=[]
 for l in read('helper-pins.sha256').decode().splitlines():
  h,n=l.split('  ',1);need(H(pathlib.Path(n).read_bytes())==h,'exact owner file '+n);rows.append(n+': OK')
 lit('helper-check.txt',('\n'.join(rows)+'\n').encode())
 off=strict(read('official-source.json'));lit('official-source-replay.txt',(json.dumps({'tar':{k:off['tar'][k]for k in ('bytes','sha256')},'modules':off['modules']},sort_keys=True,separators=(',',':'))+'\n').encode())
 lit('source-check-after.json',read('source-check-before.json'))
 src=strict(read('source-check-before.json'));host=strict(read('host.json'));cross=strict(read('cross-owner-pins.json'))
 need(src['schema']=='tria-r96-flat-shading-old-source-v1' and src['baseRows']==383 and src['canonicalRows']==390 and src['ownFixtureRows']==4 and src['crossOwnerRows']==3 and src['crossOwnerSource']==cross and src['allCurrentGitAndDiskExact']is True and src['priorR95FourTreesLiteral']is True and src['helper']['commit']==host['GITHUB_SHA'] and src['baseSource']==pin(read('base-source.sha256')) and src['canonicalSource']==pin(read('source.sha256')) and src['fixturePins']==pin(read('fixture-pins.json')) and src['crossOwnerPins']==pin(read('cross-owner-pins.json')) and src['boundPins']==pin(read('bound-pins.json')),'actual source before-after, exact complete projection')
 need(set(host)=={'GITHUB_JOB','GITHUB_RUN_ATTEMPT','GITHUB_RUN_ID','GITHUB_SHA','RUNNER_ARCH','RUNNER_OS','GITHUB_WORKSPACE','RUNNER_TEMP','CARGO_TARGET_DIR'} and all(host[k]==os.environ[k] for k in host) and host['CARGO_TARGET_DIR']==host['RUNNER_TEMP']+'/r96-flat-shading-old-target' and host['GITHUB_JOB']=='r96-flat-shading-old' and host['RUNNER_OS']=='Linux' and host['RUNNER_ARCH']=='X64' and int(host['GITHUB_RUN_ID'])>52593230489 and int(host['GITHUB_RUN_ATTEMPT'])>0,'new actual hosted job')
 need(read('rustc.txt').startswith(b'rustc 1.101.0 ')and read('cargo.txt').startswith(b'cargo 1.101.0 '),'actual pinned toolchain')
 metadata=set(meta_copies)|{'helper-check.txt','source-check-before.json','source-check-after.json','official-source-replay.txt','pure-oracle.json','raw-pure.log','parser-pure.log','host.json','rustc.txt','cargo.txt','commands.txt','status-after.txt','runner.exit','verified.json','verify.stderr'}
 rawpaths={'primary/'+n for n in observed['raw']}|{'retained-r95/'+n for n in raw}
 paths={q.relative_to(E).as_posix()for q in E.rglob('*')if q.is_file()}
 need(len(metadata)==23 and len(capture)==33 and len(rawpaths)==1040 and paths==metadata|capture|rawpaths and len(paths)==1096 and all(not q.is_symlink()for q in E.rglob('*')),'complete exact prefinal archive1096')
 print(json.dumps({'schema':'tria-r96-flat-shading-old-actual-v1','source':src,'host':host,'actualOldApiBothRed':True,'actualLegacyBothGreen':True,'actualR96DesiredNotRun':True,'actualR95RetainedLegacyDesiredAtomicBothGreen':True,'actualR95RawLiteral':768,'actualR95MarkersPerProfile':266,'priorR95':{k:v for k,v in prior.items()if k not in('currentRaw','actualMarkers')},'priorCompact':pin(priorb),'observed':observed,'compilerRed':compiler,'markers':markers,'capturePins':{n:pin(read(n))for n in sorted(capture)},'commands':pin(read('commands.txt')),'artifactExpectedMembers':1098},sort_keys=True,indent=2))
if __name__=='__main__':
 if sys.argv[1:]==['--self-test']:self_test()
 else:main(pathlib.Path(sys.argv[1]))
