#!/usr/bin/env python3
"""Actual old missing snapshot API, complete baked oracle and exact adjacent R92 actual."""
import hashlib,json,os,pathlib,re,sys
P=pathlib.Path('scripts/r93-displacement-old')
sys.path.insert(0,str(P.resolve()))
import oracle
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
METHOD='with_displacement_maps'
API='crates/tria-render/tests/r93_displacement_api.rs'
API_PIN={'bytes':227,'sha256':'325a54fee153f82a5ba61b7d47fed782cb20e67c1b47fa22f367eceb84e63f69'}
TARGET='r93_displacement_api'
PRIOR_PIN={'bytes':279844,'sha256':'88d99230d32d035101b2834cd8008e2ea962a71f5761f6b54f1ae7d93c8e0529'}
def need(v,why):
 if not v:raise AssertionError(why)
def strict(b):
 def obj(rows):
  d={}
  for k,v in rows:need(k not in d,'duplicate JSON '+k);d[k]=v
  return d
 return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def compile_red(stdout,stderr,rc,api,workspace):
 need(rc==b'101\n' and pair(api)==API_PIN,'actual expected red exit and exact sentinel')
 line=api.decode().splitlines()[5];start=api.index(METHOD.encode());end=start+len(METHOD);col=line.index(METHOD)+1
 need((start,end,col)==(196,218,19) and line=='    let _ = frame.with_displacement_maps(&[]);','exact method source')
 errors=[];finished=[];artifacts=[]
 for l in stdout.decode().splitlines():
  need(l.startswith('{'),'only structured Cargo output')
  d=strict(l)
  if d.get('reason')=='build-finished':finished.append(d['success'])
  if d.get('reason')=='compiler-artifact':artifacts.append(d['target']['name'])
  if d.get('reason')=='compiler-message' and d['message']['level']=='error':errors.append(d)
 need(finished==[False] and TARGET not in artifacts and len(errors)==1,'sole exact old error and no API executable')
 d=errors[0];m=d['message'];workspace=pathlib.PurePosixPath(workspace)
 need(workspace.is_absolute() and '..' not in workspace.parts,'absolute Cargo workspace')
 need(d['target']['src_path']==str(workspace/API) and d['manifest_path']==str(workspace/'crates/tria-render/Cargo.toml'),'exact target and manifest')
 need(d['target']['name']==TARGET and d['target']['kind']==['test'] and m['code']['code']=='E0599' and re.fullmatch(r'no method named `with_displacement_maps` found for reference `&(?:tria_render::)?Frame` in the current scope',m['message']) is not None,'sole exact missing method and receiver')
 spans=[s for s in m['spans'] if s['is_primary']]
 need(len(spans)==1,'one original exact method primary span')
 s=spans[0]
 need(s['file_name'] in (API,'tests/r93_displacement_api.rs') and (s['byte_start'],s['byte_end'],s['line_start'],s['line_end'],s['column_start'],s['column_end'])==(start,end,6,6,col,col+len(METHOD)),'exact structured byte/line/column path')
 need(s['text']==[{'text':line,'highlight_start':col,'highlight_end':col+len(METHOD)}] and s['expansion'] is None,'exact full short source span')
 err=stderr.decode()
 need('test result:' not in err and b'test result:' not in stdout and 'Running tests/' not in err,'old compile only, no desired run')
 need(err.count('could not compile `tria-render` (test "r93_displacement_api") due to 1 previous error')==1,'actual sole Cargo failure summary')
 return {'exit':101,'code':'E0599','primarySpan':s,'stdout':pair(stdout),'stderr':pair(stderr)}
def named(stdout,stderr,rc,name,target,expected):
 need(rc==b'0\n','actual healthy runtime exit '+name)
 e=stderr.decode()
 need(not re.search(r'(?m)^error(?:\[|:)|panicked at|FAILED',e) and e.count('Running tests/')==1 and e.count('Running tests/'+target+'.rs (')==1,'one selected healthy target '+target)
 rows=[l for l in stdout.decode().splitlines() if l]
 need(rows[:4]==['running 1 test','test '+name+' ... ok','successes:','---- '+name+' stdout ----'],'strict actual --show-output header '+name)
 need(rows[-3:-1]==['successes:','    '+name] and re.fullmatch(r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s',rows[-1]) is not None,'actual exact success summary '+name)
 need(rows[4:-3]==expected,'every ordered actual marker '+name)
 return rows[4:-3]
def wanted():
 rows=[f'R93_DISPLACEMENT_LEGACY case={n} workers={w} old_baked_raw=exact' for w in (1,4) for n in oracle.CASES]
 need(len(rows)==50,'frozen own chart marker count')
 return rows
def self_test():
 api=pathlib.Path(API).read_bytes();line=api.decode().splitlines()[5];ws='/home/runner/work/tria-rs/tria-rs'
 s={'is_primary':True,'file_name':'tests/r93_displacement_api.rs','byte_start':196,'byte_end':218,'line_start':6,'line_end':6,'column_start':19,'column_end':41,'text':[{'text':line,'highlight_start':19,'highlight_end':41}],'expansion':None}
 msg={'reason':'compiler-message','target':{'name':TARGET,'kind':['test'],'src_path':ws+'/'+API},'manifest_path':ws+'/crates/tria-render/Cargo.toml','message':{'level':'error','code':{'code':'E0599'},'message':'no method named `with_displacement_maps` found for reference `&Frame` in the current scope','spans':[s]}}
 done={'reason':'build-finished','success':False}
 pack=lambda rows:('\n'.join(json.dumps(x)for x in rows)+'\n').encode()
 err=b'error: could not compile `tria-render` (test "r93_displacement_api") due to 1 previous error\n'
 compile_red(pack([msg,done]),err,b'101\n',api,ws)
 compile_red(pack([{**msg,'message':{**msg['message'],'spans':[{**s,'file_name':API}]}},done]),err,b'101\n',api,ws)
 name='r93_legacy_independent_authored_displacement';target='r93_displacement_legacy';want=wanted()
 log=lambda rows:('\n'.join(['running 1 test','test '+name+' ... ok','successes:','---- '+name+' stdout ----',*rows,'successes:','    '+name,'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s'])+'\n').encode()
 en=('     Running tests/'+target+'.rs (/tmp/test)\n').encode()
 named(log(want),en,b'0\n',name,target,want)
 bad=[]
 def reject(label,f):
  try:f()
  except (AssertionError,KeyError,ValueError):bad.append(label)
  else:raise AssertionError('synthetic negative accepted '+label)
 reject('wrong-code',lambda:compile_red(pack([{**msg,'message':{**msg['message'],'code':{'code':'E0432'}}},done]),err,b'101\n',api,ws))
 reject('extra-error',lambda:compile_red(pack([msg,msg,done]),err,b'101\n',api,ws))
 reject('wrong-receiver',lambda:compile_red(pack([{**msg,'message':{**msg['message'],'message':'no method named `with_displacement_maps` found for reference `&Texture` in the current scope'}},done]),err,b'101\n',api,ws))
 reject('wrong-span',lambda:compile_red(pack([{**msg,'message':{**msg['message'],'spans':[{**s,'column_start':20}]}},done]),err,b'101\n',api,ws))
 reject('wrong-file',lambda:compile_red(pack([{**msg,'message':{**msg['message'],'spans':[{**s,'file_name':'unrelated/tests/r93_displacement_api.rs'}]}},done]),err,b'101\n',api,ws))
 reject('wrong-target',lambda:compile_red(pack([{**msg,'target':{**msg['target'],'src_path':ws+'/x/'+API}},done]),err,b'101\n',api,ws))
 reject('wrong-manifest',lambda:compile_red(pack([{**msg,'manifest_path':ws+'/Cargo.toml'},done]),err,b'101\n',api,ws))
 reject('wrong-source-text',lambda:compile_red(pack([{**msg,'message':{**msg['message'],'spans':[{**s,'text':[{**s['text'][0],'text':line[:-1]}]}]}},done]),err,b'101\n',api,ws))
 reject('fake-red',lambda:compile_red(pack([msg,{**done,'success':True}]),err,b'101\n',api,ws))
 reject('runtime-missing-marker',lambda:named(log(want[:-1]),en,b'0\n',name,target,want))
 reject('runtime-extra-marker',lambda:named(log([*want,'unexpected']),en,b'0\n',name,target,want))
 need(len(bad)==11,'all 11 parser negatives')
 print('R93_DISPLACEMENT_PARSER_PURE_PASS negatives=11 actual_runtime=false')
def main(E):
 def read(n):return (E/n).read_bytes()
 def lit(n,b):need(read(n)==b,'actual literal '+n)
 lit('parser-pure.log',b'R93_DISPLACEMENT_PARSER_PURE_PASS negatives=11 actual_runtime=false\n')
 lit('pure-oracle.json',(P/'expected.json').read_bytes())
 need(strict(read('pure-oracle.json'))==oracle.self_test(),'exact independent analytic expectation')
 observed={p:oracle.observed(E/'primary'/p,'legacy') for p in ('debug','release')}
 need(observed['debug']==observed['release'] and all(len(v)==300 for v in observed.values()) and sum(x['bytes']for x in observed['debug'].values())==3583440,'all current actual600 raw, profile and workers exact')
 prior_bytes=(P/'prior-r92.json').read_bytes();need(pair(prior_bytes)==PRIOR_PIN,'exact previous receipt')
 prior=strict(prior_bytes)
 need(prior['schema']=='tria-r93-retained-r92-current-actual-compact-v1' and (prior['run'],prior['job'],prior['artifact'])==(52484151986,162366078842,18127883977) and prior['crcMembers']==3131 and prior['manifestMembers']==3130 and prior['currentRawCount']==1520 and prior['currentRawBytes']==24903680 and prior['soleSourceRepair']['literalInverse'] is True and prior['priorHistoricalR91NotRerun'] is True,'exact prior actual admitted selected scope')
 need(prior['independentReceipt']=={'bytes':1009467,'sha256':'33cb93b91d4f46fac76608cad587df59a719c8e44f9c4dc630201d3e46ce04bf'} and prior['mainNativeIndependentReceipt']=={'bytes':24228,'sha256':'0c7c51aafd89672428e736107d01bbe0f9852b4a7935e18a9299e74f1261d393'} and prior['mainGraphicsIndependentReceipt']=={'bytes':404546,'sha256':'5dea74f9b462b83d524a037d2c063f401169b86b9004ddda00742872015022f6'},'independent actual current and accepted main crossjoin')
 raw=prior['currentRaw'];rr=E/'retained-r92'
 need(len(raw)==1520 and set(raw)=={p.relative_to(rr).as_posix()for p in rr.rglob('*')if p.is_file()} and sum(v['bytes']for v in raw.values())==24903680,'full adjacent raw inventory')
 for n,v in raw.items():need(pair((rr/n).read_bytes())==v,'exact literal current actual R92 raw '+n)
 cmds=['fetch\tcargo +1.101.0 fetch --locked --manifest-path crates/tria-render/Cargo.toml '];markers={};compiler={}
 for p in ('debug','release'):
  cmd='cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml'+(' --release'if p=='release'else '')
  phases=[('api','r93_displacement_api',None,None),('legacy','r93_displacement_legacy','r93_legacy_independent_authored_displacement',wanted()),('r92-legacy','r92_ibl_occlusion_legacy','r92_legacy_scalar_ibl_occlusion_and_baked_controls',prior['actualMarkers'][p]['legacy']),('r92-desired','r92_ibl_occlusion_desired','r92_desired_ibl_occlusion_and_atomic_admission',prior['actualMarkers'][p]['desired'])]
  markers[p]={}
  for phase,target,name,expected in phases:
   label=p+'/'+phase
   suffix=' --no-run --message-format=json'if phase=='api'else ' -- '+name+' --exact --show-output --test-threads=1'
   cmds.append(label+'\t'+cmd+' --test '+target+suffix+' ')
   if phase=='api':compiler[p]=compile_red(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),pathlib.Path(API).read_bytes(),os.environ['GITHUB_WORKSPACE'])
   else:
    need(len(expected)=={'legacy':50,'r92-legacy':141,'r92-desired':241}[phase],'exact frozen counts')
    markers[p][name]=named(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),name,target,expected)
 need(markers['debug']==markers['release'] and sum(map(len,markers['debug'].values()))==432,'actual complete own50+adjacent382 markers/profile')
 lit('commands.txt',('\n'.join(cmds)+'\n').encode());lit('fetch.exit',b'0\n');lit('runner.exit',b'0\n');lit('status-after.txt',b'')
 for n in ('base-source.sha256','source.sha256','fixture-pins.json','cross-owner-pins.json','helper-pins.sha256','official-source.json','prior-r92.json'):lit(n,(P/n).read_bytes())
 rows=[]
 for l in read('helper-pins.sha256').decode().splitlines():
  h,n=l.split('  ',1);need(H(pathlib.Path(n).read_bytes())==h,'exact current helper '+n);rows.append(n+': OK')
 lit('helper-check.txt',('\n'.join(rows)+'\n').encode())
 off=strict(read('official-source.json'))
 lit('official-source-replay.txt',(json.dumps({'tar':off['tar'],'modules':off['modules']},sort_keys=True,separators=(',',':'))+'\n').encode())
 lit('source-check-after.json',read('source-check-before.json'))
 src=strict(read('source-check-before.json'));host=strict(read('host.json'));cross=strict(read('cross-owner-pins.json'))
 need(src['schema']=='tria-r93-displacement-old-source-v1' and src['baseRows']==359 and src['canonicalRows']==365 and src['ownFixtureRows']==4 and src['crossOwnerRows']==2 and src['crossOwnerSource']==cross and src['allCurrentGitAndDiskExact'] is True and src['priorSourceOnlyIteratorRepair'] is True and src['helper']['commit']==host['GITHUB_SHA'] and src['baseSource']==pair(read('base-source.sha256')) and src['canonicalSource']==pair(read('source.sha256')) and src['fixturePins']==pair(read('fixture-pins.json')) and src['crossOwnerPins']==pair(read('cross-owner-pins.json')),'actual exact source before/after')
 need(host['GITHUB_JOB']=='r93-displacement-old' and host['RUNNER_OS']=='Linux' and host['RUNNER_ARCH']=='X64' and int(host['GITHUB_RUN_ID'])>52494851257 and int(host['GITHUB_RUN_ATTEMPT'])>0,'new exact actual hosted job')
 need(read('rustc.txt').startswith(b'rustc 1.101.0 ') and read('cargo.txt').startswith(b'cargo 1.101.0 '),'actual pinned toolchain')
 metadata={'helper-pins.sha256','helper-check.txt','base-source.sha256','source.sha256','fixture-pins.json','cross-owner-pins.json','official-source.json','prior-r92.json','source-check-before.json','source-check-after.json','official-source-replay.txt','pure-oracle.json','parser-pure.log','host.json','rustc.txt','cargo.txt','commands.txt','status-after.txt','runner.exit','verified.json','verify.stderr'}
 capture={'fetch.'+e for e in ('exit','stdout','stderr')}|{f'{p}/{phase}.{e}'for p in ('debug','release')for phase in ('api','legacy','r92-legacy','r92-desired')for e in ('exit','stdout','stderr')}
 rawpaths={f'primary/{p}/{n}'for p,v in observed.items()for n in v}|{'retained-r92/'+n for n in raw}
 paths={p.relative_to(E).as_posix()for p in E.rglob('*')if p.is_file()}
 need(len(metadata)==21 and len(capture)==27 and len(rawpaths)==2120 and paths==metadata|capture|rawpaths and len(paths)==2168 and all(not p.is_symlink()for p in E.rglob('*')),'complete exact actual artifact pre-finalization')
 print(json.dumps({'schema':'tria-r93-displacement-old-actual-v1','source':src,'host':host,'actualOldApiBothRed':True,'actualLegacyBothGreen':True,'actualR93DesiredNotRun':True,'actualR92BothLegacyDesiredGreen':True,'actualR92RawLiteral':1520,'actualR92MarkersPerProfile':382,'priorR92':{k:v for k,v in prior.items()if k not in ('currentRaw','actualMarkers')},'priorCompact':pair(prior_bytes),'observed':observed,'compilerRed':compiler,'markers':markers,'capturePins':{n:pair(read(n))for n in sorted(capture)},'commands':pair(read('commands.txt')),'artifactExpectedMembers':2170},sort_keys=True,indent=2))
if __name__=='__main__':
 if sys.argv[1:]==['--self-test']:self_test()
 else:main(pathlib.Path(sys.argv[1]))
