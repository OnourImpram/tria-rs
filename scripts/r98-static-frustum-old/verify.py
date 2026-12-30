#!/usr/bin/env python3
"""Strict R98 actual old CPU archive pre-final guard, no runtime invocation."""
import hashlib,json,os,re,sys,gzip
from pathlib import Path,PurePosixPath
import raw_guard as raw
HERE=Path(__file__).resolve().parent
P=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def need(v,m):
 if not v: raise ValueError(m)
PROFILES=('debug','release')
PRIOR_NAMES={
 'r97-legacy':('r97_punctual_lighting_legacy','r97_legacy_punctual_lighting_complete_panels'),
 'r97-desired':('r97_punctual_lighting_desired','r97_desired_punctual_lighting_complete_panels'),
 'r97-atomic':('r97_punctual_lighting_desired','r97_desired_punctual_lighting_atomic_denials'),
}
PRIVATE_NAMES={
 'work':'raster::r98_static_frustum_tests::r98_static_frustum_old_screenmesh_observation',
 'margin':'raster::r98_static_frustum_tests::r98_static_frustum_corner_margin_observation',
}
META={'root-source.txt','source-before.json','source-after.json','official.json','oracle-actual.json',
 'host.json','commands.tsv','verified.json','bound-source-pins.json','base-source.sha256',
 'canonical-source.sha256','helper-pins.sha256','fixture-pins.json','prior-r97-identity.json'}
def jread(p):return json.loads(p.read_bytes())
def actual_exit(root,label):
 b=(root/'captures'/f'{label}.exit').read_bytes();need(re.fullmatch(rb'(0|101)\n',b),'literal exit '+label);return int(b)
def args_for(p):
 base=['cargo','+1.101.0','test','--locked','--offline','--manifest-path','crates/tria-render/Cargo.toml']
 if p=='release':base+=['--release']
 return base
def commands():
 out=['fetch\tcargo +1.101.0 fetch --locked --manifest-path crates/tria-render/Cargo.toml']
 for p in PROFILES:
  b=args_for(p)
  targets={'api':['--test','r98_static_frustum_api','--no-run','--message-format=json'],
   'legacy':['--test','r98_static_frustum_legacy','--','r98_static_frustum_legacy_observation','--exact','--show-output','--test-threads=1']}
  for k,n in PRIVATE_NAMES.items():targets[k]=['--lib','--',n,'--exact','--show-output','--test-threads=1']
  for k,(t,n) in PRIOR_NAMES.items():targets[k]=['--test',t,'--',n,'--exact','--show-output','--test-threads=1']
  for k,a in targets.items():out.append(p+'/'+k+'\t'+' '.join(b+a))
 return out
def compile_red(stdout,stderr,host):
 lines=stdout.decode('utf-8').splitlines();need(lines and all(l.startswith('{')for l in lines),'all actual Cargo structured JSON rows')
 objs=[json.loads(l)for l in lines]
 errors=[o for o in objs if o.get('reason')=='compiler-message' and o.get('message',{}).get('level')=='error']
 need(len(errors)==1,'exact sole actual compiler error')
 o=errors[0];msg=o['message'];target=o['target'];w=host['GITHUB_WORKSPACE']
 source='crates/tria-render/tests/r98_static_frustum_api.rs'
 need(target.get('name')=='r98_static_frustum_api'and target.get('kind')==['test']and target.get('crate_types')==['bin']and target.get('src_path')==w+'/'+source and o.get('manifest_path')==w+'/crates/tria-render/Cargo.toml','exact old compiler target/package/source')
 need(o.get('package_id')=='path+file://'+w+'/crates/tria-render#1.0.0','exact selected crate package ID')
 need(msg.get('code',{}).get('code')=='E0599' and "no method named `render_with_static_frustum_culling`" in msg.get('message','') and 'SoftwareFramebuffer' in msg['message'],'exact missing method/receiver diagnostic')
 primary=[s for s in msg['spans']if s.get('is_primary')]
 need(len(primary)==1,'single primary error span')
 s=primary[0];need(s['file_name']==source and (s['byte_start'],s['byte_end'],s['line_start'],s['line_end'],s['column_start'],s['column_end'])==(345,379,9,9,15,49),'exact frozen source method span')
 need(len(s['text'])==1 and s['text'][0]['text']=='    let _ = t.render_with_static_frustum_culling(&f, 1);' and (s['text'][0]['highlight_start'],s['text'][0]['highlight_end'])==(15,49),'literal primary source and label range')
 builds=[x for x in objs if x.get('reason')=='build-finished']
 need(len(builds)==1 and builds[0].get('success')is False,'actual Cargo build failure terminal')
 need(not any(x.get('reason')=='compiler-artifact' and x.get('target',{}).get('name')=='r98_static_frustum_api' for x in objs),'old missing API never produced executable')
 err=stderr.decode('utf-8').splitlines()
 need(sum('could not compile `tria-render` (test "r98_static_frustum_api") due to 1 previous error'in v for v in err)==1,'exact actual stderr compiler failure summary')
 return {'diagnostic':{'code':'E0599','message':msg['message'],'span':s,'target':target,'package':o['package_id']},'stdout':P(stdout),'stderr':P(stderr),'noAPIExecutable':True,'actualExit':101}
def retained_log(p,phase,prior):
 b=p.read_bytes();lines=b.decode('utf-8').splitlines();target,name=PRIOR_NAMES[phase]
 observed=[l for l in lines if l.startswith('R97_PUNCTUAL_')]
 need(observed==prior[name], 'literal prior actual markers '+name)
 need(lines.count('test '+name+' ... ok')==1 and lines.count('running 1 test')==1 and sum(bool(re.fullmatch(r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out; finished in [0-9.]+s',l))for l in lines)==1,'actual one exact R97 retained named test')
 need(not any('test result: FAILED' in l or 'panicked at' in l for l in lines),'no retained runtime failure')
 return {'test':name,'target':target,'log':P(b),'markers':observed}
def verify(root):
 prior_raw=gzip.decompress((HERE/'prior-r97-compact.json.gz').read_bytes())
 need(P(prior_raw)=={'bytes':201142,'sha256':'621f1f1ee9f71e32a9c215d80a0789d2accb7d54150d0f16b3d89fe333f375bb'},'exact admitted prior compact bytes')
 prior=json.loads(prior_raw)
 need(prior['independentReceipt']=={'bytes':696983,'sha256':'142973a4811e8d59d9ae693dbb69f51dae05a318f070e29816deadbd7ecea222'} and len(prior['actualPrimaryRaw'])==872 and prior['original']['terminal']=='SUCCESS','exact prior actual independent archived scope')
 expected=raw.oracle()
 need((HERE/'expected.json').read_bytes()==(json.dumps(expected,sort_keys=True,indent=2)+'\n').encode(),'frozen independent expected literal')
 need((root/'oracle-actual.json').read_bytes()==(HERE/'expected.json').read_bytes(),'actual pure expected output same')
 for n,s in [('bound-source-pins.json','source-pins.json'),('base-source.sha256','base-source.sha256'),('canonical-source.sha256','canonical-source.sha256'),('helper-pins.sha256','helper-pins.sha256'),('fixture-pins.json','fixture-pins.json'),('prior-r97-identity.json','prior-r97-identity.json')]:
  need((root/n).read_bytes()==(HERE/s).read_bytes(),'exact immutable source receipt copy '+n)
 need((root/'source-before.json').read_bytes()==(root/'source-after.json').read_bytes(),'source before/after exactly literal')
 source=jread(root/'source-before.json');need(source['allCurrentGitAndDiskLiteral'] is True and source['baseRows']==401 and source['currentRows']==len((root/'canonical-source.sha256').read_bytes().splitlines()),'exact current source scope')
 host=jread(root/'host.json')
 need(set(host)=={'GITHUB_JOB','GITHUB_RUN_ATTEMPT','GITHUB_RUN_ID','GITHUB_SHA','RUNNER_ARCH','RUNNER_OS','GITHUB_WORKSPACE','RUNNER_TEMP','CARGO_TARGET_DIR'} and host['RUNNER_OS']=='Linux' and host['RUNNER_ARCH']=='X64' and host['GITHUB_JOB']=='r98-cpu-old' and host['GITHUB_SHA']==source['helper']['commit'] and host['GITHUB_RUN_ATTEMPT'].isdigit()and host['GITHUB_RUN_ID'].isdigit(),'exact hosted identity')
 for k in ('GITHUB_WORKSPACE','RUNNER_TEMP','CARGO_TARGET_DIR'):need(host[k].startswith('/home/runner/')and '..'not in PurePosixPath(host[k]).parts,'actual runner path '+k)
 need(host['CARGO_TARGET_DIR']==host['RUNNER_TEMP']+'/tria-r98-cpu-old-target','exact current target root')
 need((root/'commands.tsv').read_bytes()==('\n'.join(commands())+'\n').encode(),'exact15 actual ran command inventory')
 need(actual_exit(root,'fetch')==0,'actual locked fetch')
 need(jread(root/'official.json')['tar']=={'bytes':4490394,'sha256':'6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'} and len(jread(root/'official.json')['modules'])==5,'exact one shared official source scope')
 join={};raw_pins={}
 for p in PROFILES:
  need(actual_exit(root,p+'/api')==101,'actual old compile-only red')
  red=compile_red((root/'captures'/p/'api.stdout').read_bytes(),(root/'captures'/p/'api.stderr').read_bytes(),host)
  checks={}
  for k in ('legacy','work','margin'):
   need(actual_exit(root,p+'/'+k)==0,'actual healthy selected runtime '+k)
   checks[k]=raw.check_log(root/'captures'/p/(k+'.stdout'),k)
  primary=raw.raw_guard(raw.raw_directory(root/'raw'/p/'current'),'legacy')
  need(len(primary)==64,'64 current whole raw per profile')
  for k in PRIOR_NAMES:
   need(actual_exit(root,p+'/'+k)==0,'actual R97 selected retained named runtime '+k)
   checks[k]=retained_log(root/'captures'/p/(k+'.stdout'),k,prior['actualMarkers'][p])
  retd=raw.raw_directory(root/'raw'/p/'retained')
  retained={p+'/'+k:P(v)for k,v in retd.items()}
  want={k:v for k,v in prior['actualPrimaryRaw'].items()if k.startswith(p+'/')}
  need(len(retained)==436 and retained==want,'all actual adjacent R97 raw literal '+p)
  currentprefix={p+'/'+k:v for k,v in primary.items()}
  raw_pins[p]={'current':currentprefix,'retained':retained}
  need(sum(len(x['markers'])for x in checks.values())==342,'complete primary/adjacent marker scope '+p)
  join[p]={'actualApi':red,'selectedRuntime':checks,'currentRaw':len(primary),'adjacentRaw':len(retained)}
 need({k.split('/',1)[1]:v for k,v in raw_pins['debug']['current'].items()}=={k.split('/',1)[1]:v for k,v in raw_pins['release']['current'].items()},'all current profile raw exact')
 need({k.split('/',1)[1]:v for k,v in raw_pins['debug']['retained'].items()}=={k.split('/',1)[1]:v for k,v in raw_pins['release']['retained'].items()},'all adjacent profile raw exact')
 want=set(META)
 for line in commands():
  label=line.split('\t',1)[0]
  for ext in ('stdout','stderr','exit'):want.add('captures/'+label+'.'+ext)
 for p in PROFILES:
  for k in raw_pins[p]['current']:want.add('raw/'+p+'/current/'+k.split('/',1)[1])
  for k in raw_pins[p]['retained']:want.add('raw/'+p+'/retained/'+k.split('/',1)[1])
 got={q.relative_to(root).as_posix()for q in root.rglob('*')if q.is_file()}
 need(len(want)==1059 and set(want)==got,'exact1059 pre-final raw/capture/source metadata inventory')
 need(all(not (root/n).is_symlink()for n in got),'regular archive file inventory')
 return {'status':'PASS','source':source,'actualRuntimeOldMissingAPIProfiles':2,'actualHealthyRuntimeNamedPerProfile':3,'actualAdjacentRuntimeNamedPerProfile':3,'actualCurrentRawCount':128,'actualAdjacentRawCount':872,'actualMarkerRowsPerProfile':342,'allCurrentAndAdjacentProfileRawLiteral':True,'newAPIWasNotRun':True,'allLegacyActual':join,'rawPins':raw_pins,'priorActualIndependentReceipt':prior['independentReceipt'],'priorActualOriginalArchivePhysicallyRereadNow':False,'prefinalFiles':1059}
def self_test():
 import copy
 host={'GITHUB_WORKSPACE':'/home/runner/work/tria-rs/tria-rs'}
 w=host['GITHUB_WORKSPACE'];src='crates/tria-render/tests/r98_static_frustum_api.rs'
 span={'file_name':src,'byte_start':345,'byte_end':379,'line_start':9,'line_end':9,'column_start':15,'column_end':49,'is_primary':True,'text':[{'text':'    let _ = t.render_with_static_frustum_culling(&f, 1);','highlight_start':15,'highlight_end':49}]}
 obj={'reason':'compiler-message','manifest_path':w+'/crates/tria-render/Cargo.toml','package_id':'path+file://'+w+'/crates/tria-render#1.0.0','target':{'name':'r98_static_frustum_api','kind':['test'],'crate_types':['bin'],'src_path':w+'/'+src},'message':{'level':'error','code':{'code':'E0599'},'message':"no method named `render_with_static_frustum_culling` found for struct `SoftwareFramebuffer` in the current scope",'spans':[span]}}
 fin={'reason':'build-finished','success':False}
 stderr=b'error: could not compile `tria-render` (test "r98_static_frustum_api") due to 1 previous error\n'
 def synth(rows):return b''.join((json.dumps(o)+'\n').encode()for o in rows)
 need(compile_red(synth([obj,fin]),stderr,host)['actualExit']==101,'synthetic compiler grammar')
 bad=[]
 for field,val in [('byte_start',346),('column_end',50),('file_name','wrong.rs')]:
  a=copy.deepcopy(obj);a['message']['spans'][0][field]=val;bad.append(([a,fin],stderr))
 for field,val in [('code',{'code':'E0432'}),('message','wrong receiver')]:
  a=copy.deepcopy(obj);a['message'][field]=val;bad.append(([a,fin],stderr))
 for field,val in [('name','other'),('kind',['lib']),('src_path',w+'/wrong.rs')]:
  a=copy.deepcopy(obj);a['target'][field]=val;bad.append(([a,fin],stderr))
 bad.extend([([obj,obj,fin],stderr),([obj,{'reason':'build-finished','success':True}],stderr),
  ([obj,{'reason':'compiler-artifact','target':{'name':'r98_static_frustum_api'}},fin],stderr),([obj,fin],b'fake')])
 for rows,err in bad:
  try:compile_red(synth(rows),err,host)
  except ValueError:pass
  else:raise ValueError('undetected malformed compiler evidence')
 need(len(commands())==15 and len(META)==14 and len(raw.expected_markers('legacy'))+3+306==342,'exact run and marker scope')
 print(json.dumps({'selfTest':'pass','syntheticCompileNegatives':len(bad),'raw':raw.self_test(),'actualRuntime':False},sort_keys=True))
if __name__=='__main__':
 if sys.argv[1:]==['--self-test']:self_test()
 else:print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True,indent=2))
