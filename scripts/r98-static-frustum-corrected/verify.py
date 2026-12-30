#!/usr/bin/env python3
"""Strict R98 actual corrected CPU archive pre-final guard, no runtime invocation."""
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
 'canonical-source.sha256','helper-pins.sha256','fixture-pins.json','prior-r97-identity.json',
 'preformat-source.sha256','normalized-source.sha256','old-r98-identity.json',
 'old-r98-actual-independent.json.gz','formatter-focus.json','product-pins.json'}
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
   'legacy':['--test','r98_static_frustum_legacy','--','r98_static_frustum_legacy_observation','--exact','--show-output','--test-threads=1'],
   'desired':['--test','r98_static_frustum_desired','--','r98_static_frustum_desired_observation','--exact','--show-output','--test-threads=1']}
  for k,n in PRIVATE_NAMES.items():targets[k]=['--lib','--',n,'--exact','--show-output','--test-threads=1']
  for k,(t,n) in PRIOR_NAMES.items():targets[k]=['--test',t,'--',n,'--exact','--show-output','--test-threads=1']
  for k,a in targets.items():out.append(p+'/'+k+'\t'+' '.join(b+a))
 return out
def compile_green(stdout,stderr,host,profile):
 lines=stdout.decode('utf-8').splitlines();need(lines and all(l.startswith('{')for l in lines),'all actual Cargo structured JSON rows')
 objs=[json.loads(l)for l in lines]
 need(not any(o.get('reason')=='compiler-message'and o.get('message',{}).get('level')=='error'for o in objs),'no compiler error')
 target='r98_static_frustum_api';w=host['GITHUB_WORKSPACE'];t=host['CARGO_TARGET_DIR'];name='crates/tria-render/tests/'+target+'.rs'
 artifacts=[o for o in objs if o.get('reason')=='compiler-artifact'and o.get('target',{}).get('name')==target]
 need(len(artifacts)==1,'one exact API target compiler artifact')
 o=artifacts[0]
 need(o['target']=={'name':target,'kind':['test'],'crate_types':['bin'],'src_path':w+'/'+name,'edition':'2024','doc':False,'doctest':False,'test':True}
  and o['manifest_path']==w+'/crates/tria-render/Cargo.toml'and o['package_id']=='path+file://'+w+'/crates/tria-render#1.0.0'
  and o['features']==[]and type(o['fresh'])is bool,'exact API target/package/manifest metadata')
 want={'opt_level':'3'if profile=='release'else '0','debuginfo':0 if profile=='release'else 2,'debug_assertions':profile=='debug','overflow_checks':profile=='debug','test':True}
 need(o['profile']==want,'exact current debug/release compiler metadata')
 e=o.get('executable');prefix=re.escape(t+'/'+profile+'/');ename=re.escape(target)
 need(type(e)is str and o.get('filenames')==[e] and (re.fullmatch(prefix+r'deps/'+ename+r'-[0-9a-f]{16}',e)or re.fullmatch(prefix+r'build/tria-render/([0-9a-f]{16})/out/'+ename+r'-\1',e)),'exact profile target/deps or observed build/unit/out singleton executable')
 builds=[x for x in objs if x.get('reason')=='build-finished']
 need(len(builds)==1 and builds[0].get('success')is True and objs[-1]==builds[0],'actual Cargo terminal build success')
 err=stderr.decode('utf-8');need('test result:'not in err and not re.search(r'(?m)^\s*Running .*r98_static_frustum_api',err),'compile-only never run')
 return {'artifact':o,'exit':0,'stdout':P(stdout),'stderr':P(stderr),'compileOnlyNoRuntime':True}
def retained_log(p,phase,prior):
 b=p.read_bytes();lines=b.decode('utf-8').splitlines();target,name=PRIOR_NAMES[phase]
 observed=[l for l in lines if l.startswith('R97_PUNCTUAL_')]
 need(observed==prior[name], 'literal prior actual markers '+name)
 need(lines.count('test '+name+' ... ok')==1 and lines.count('running 1 test')==1 and sum(bool(re.fullmatch(r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out; finished in [0-9.]+s',l))for l in lines)==1,'actual one exact R97 retained named test')
 need(not any('test result: FAILED' in l or 'panicked at' in l for l in lines),'no retained runtime failure')
 return {'test':name,'target':target,'log':P(b),'markers':observed}
def prior_reports():
 pr=gzip.decompress((HERE/'prior-r97-compact.json.gz').read_bytes())
 need(P(pr)=={'bytes':201142,'sha256':'621f1f1ee9f71e32a9c215d80a0789d2accb7d54150d0f16b3d89fe333f375bb'},'exact admitted prior R97 compact bytes')
 prior=json.loads(pr)
 need(prior['independentReceipt']=={'bytes':696983,'sha256':'142973a4811e8d59d9ae693dbb69f51dae05a318f070e29816deadbd7ecea222'} and len(prior['actualPrimaryRaw'])==872 and prior['original']['terminal']=='SUCCESS','previous genuine R97 actual')
 info=jread(HERE/'old-r98-identity.json');z=(HERE/'old-r98-actual-independent.json.gz').read_bytes();r=gzip.decompress(z)
 need(P(z)==info['gzip']=={'bytes':32105,'sha256':'f829d2fa55d321b74728b2fc5266a80a3f368e08279eb61f4b0afd238051bb7a'} and P(r)==info['independentReceipt']=={'bytes':452030,'sha256':'1f3560799a928ad61afdedc7ae96032009c54b77d268a48d0f80acfd2f105603'},'exact originally physically verified independent R98 old receipt')
 prev=json.loads(r)
 need(info['original']=={'run':52680421024,'job':163033389708,'artifact':18210524328,'terminal':'SUCCESS','archive':{'bytes':345712,'sha256':'4216d8c4e12ed5e9cb0e0792c2632cf3e80aea17ab27689f0dcbea29273a56af'},'log':{'bytes':585180,'sha256':'d24bc9ade01cc8294f837c651b5f3bcf4e1d1c6c2f00c25c30577ed16bdccf79'}} and all(prev[k]==x for k,x in info['original'].items()),'exact previously admitted actual old origin')
 members=prev['members'];need(len(members)==prev['crcMembers']==1061 and prev['manifestRows']==1060,'all originally verified CRC/member rows')
 manifest=''.join(f'{v["sha256"]}  ./{k}\n'for k,v in sorted(members.items())if k!='SHA256SUMS').encode()
 need(P(manifest)==prev['manifest']==members['SHA256SUMS'] and all(type(v['bytes'])is int and v['bytes']>=0 and re.fullmatch('[0-9a-f]{64}',v['sha256'])for v in members.values()),'reconstruct original complete manifest from earlier verified members')
 o=prev['actual'];need(P((json.dumps(o,sort_keys=True,indent=2)+'\n').encode())==prev['verified']==members['verified.json'] and o['status']=='PASS'and o['actualRuntimeOldMissingAPIProfiles']==2 and o['actualCurrentRawCount']==128 and o['actualAdjacentRawCount']==872 and o['actualMarkerRowsPerProfile']==342 and o['newAPIWasNotRun']is True,'exact original actual old verifier receipt')
 need(o['source']['canonical']['commit']=='072a357ee3d71b2f980ef3ae8e5e347e72c7f54d' and o['source']['canonical']['tree']=='fe6867b98237bd60ed9629ca2531130405c8c418' and o['source']['helper']['commit']=='b1ad7322931e9406515616c0775e513cdc41e2f2' and o['source']['helper']['tree']=='0baeed6780c149bbf3c62c69b78fe0dbd4545259' and o['source']['currentRows']==409,'exact admitted old source')
 need(prev['sourceDirect']['current409Literal'] and prev['sourceDirect']['prior401Literal'] and prev['reconstructedVerifiedLiteral'] and prev['noNewRuntime'] and prev['priorHistoricalOriginalNotPhysicallyRereadNow'],'actual original independently verified, new archive carry only')
 for profile in PROFILES:
  pins=o['rawPins'][profile];need(len(pins['current'])==64 and len(pins['retained'])==436,'complete prior raw profile')
  for k in ('current','retained'):
   want={'raw/'+profile+'/'+k+'/'+n.split('/',1)[1]:p for n,p in pins[k].items()}
   need(want=={n:v for n,v in members.items()if n.startswith('raw/'+profile+'/'+k+'/')},'all actual predecessor raw member rows literal')
  need(pins['retained']=={n:p for n,p in prior['actualPrimaryRaw'].items()if n.startswith(profile+'/')},'R97 old actual adjacent exact prior')
  q=o['allLegacyActual'][profile];need(q['actualApi']['actualExit']==101 and q['actualApi']['diagnostic']['code']=='E0599' and q['actualApi']['noAPIExecutable'] is True and q['currentRaw']==64 and q['adjacentRaw']==436,'previous true actual red and healthy old')
 return prior,prev,info

def verify(root):
 prior,prev,info=prior_reports();old=prev['actual']
 expected=raw.oracle()
 need((HERE/'expected.json').read_bytes()==(json.dumps(expected,sort_keys=True,indent=2)+'\n').encode(),'frozen independent expected literal')
 need((root/'oracle-actual.json').read_bytes()==(HERE/'expected.json').read_bytes(),'actual pure expected output same')
 for n,s in [('bound-source-pins.json','source-pins.json'),('base-source.sha256','base-source.sha256'),('canonical-source.sha256','canonical-source.sha256'),('helper-pins.sha256','helper-pins.sha256'),('fixture-pins.json','fixture-pins.json'),('prior-r97-identity.json','prior-r97-identity.json'),('preformat-source.sha256','preformat-source.sha256'),('normalized-source.sha256','normalized-source.sha256'),('old-r98-identity.json','old-r98-identity.json'),('old-r98-actual-independent.json.gz','old-r98-actual-independent.json.gz'),('formatter-focus.json','formatter-focus.json'),('product-pins.json','product-pins.json')]:
  need((root/n).read_bytes()==(HERE/s).read_bytes(),'exact immutable source/historical receipt copy '+n)
 need((root/'source-before.json').read_bytes()==(root/'source-after.json').read_bytes(),'source before/after exactly literal')
 source=jread(root/'source-before.json');need(source['allCurrentGitAndDiskLiteral']is True and source['baseRows']==401 and source['canonicalRows']==409 and source['currentRows']==len((root/'normalized-source.sha256').read_bytes().splitlines()),'exact current normalized complete source closure')
 host=jread(root/'host.json')
 need(set(host)=={'GITHUB_JOB','GITHUB_RUN_ATTEMPT','GITHUB_RUN_ID','GITHUB_SHA','RUNNER_ARCH','RUNNER_OS','GITHUB_WORKSPACE','RUNNER_TEMP','CARGO_TARGET_DIR'}and host['RUNNER_OS']=='Linux'and host['RUNNER_ARCH']=='X64'and host['GITHUB_JOB']=='r98-cpu-corrected'and host['GITHUB_SHA']==source['helper']['commit']and host['GITHUB_RUN_ATTEMPT'].isdigit()and host['GITHUB_RUN_ID'].isdigit(),'exact hosted identity')
 for k in ('GITHUB_WORKSPACE','RUNNER_TEMP','CARGO_TARGET_DIR'):need(host[k].startswith('/home/runner/')and '..'not in PurePosixPath(host[k]).parts,'actual runner path '+k)
 need(host['CARGO_TARGET_DIR']==host['RUNNER_TEMP']+'/tria-r98-cpu-corrected-target','exact current target root')
 need((root/'commands.tsv').read_bytes()==('\n'.join(commands())+'\n').encode(),'exact17 current ran command inventory')
 need(actual_exit(root,'fetch')==0,'actual locked fetch')
 need(jread(root/'official.json')['tar']=={'bytes':4490394,'sha256':'6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'}and len(jread(root/'official.json')['modules'])==5,'exact single current official source scope')
 join={};raw_pins={}
 for p in PROFILES:
  need(actual_exit(root,p+'/api')==0,'actual corrected compile-only green')
  green=compile_green((root/'captures'/p/'api.stdout').read_bytes(),(root/'captures'/p/'api.stderr').read_bytes(),host,p)
  checks={}
  for k in ('legacy','desired','work','margin'):
   need(actual_exit(root,p+'/'+k)==0,'actual corrected current selected runtime '+k)
   checks[k]=raw.check_log(root/'captures'/p/(k+'.stdout'),k)
   if k!='desired':need(checks[k]['markers']==old['allLegacyActual'][p]['selectedRuntime'][k]['markers'],'literal old actual legacy/private marker rows on corrected source '+k)
  d=raw.raw_directory(root/'raw'/p/'current')
  legacy={k:v for k,v in d.items()if k.startswith('legacy-')}
  desired={k:v for k,v in d.items()if k.startswith('desired-')}
  need(len(d)==len(legacy)+len(desired)==128,'128 own whole primary raw per profile')
  res=raw.join(legacy,desired)
  lp={p+'/'+k:v for k,v in res['legacy'].items()};dp={p+'/'+k:v for k,v in res['desired'].items()}
  need(lp==old['rawPins'][p]['current'],'all old actual primary raw literal on corrected source')
  for k in PRIOR_NAMES:
   need(actual_exit(root,p+'/'+k)==0,'actual R97 selected retained named runtime '+k)
   checks[k]=retained_log(root/'captures'/p/(k+'.stdout'),k,prior['actualMarkers'][p])
  retd=raw.raw_directory(root/'raw'/p/'retained')
  retained={p+'/'+k:P(v)for k,v in retd.items()}
  want={k:v for k,v in prior['actualPrimaryRaw'].items()if k.startswith(p+'/')}
  need(len(retained)==436 and retained==want==old['rawPins'][p]['retained'],'all adjacent R97 actual prior literal '+p)
  raw_pins[p]={'legacy':lp,'desired':dp,'retained':retained}
  need(sum(len(x['markers'])for x in checks.values())==376,'complete primary/adjacent marker scope '+p)
  join[p]={'actualApi':green,'selectedRuntime':checks,'oldRawLiteral':len(lp),'desiredRawLiteral':len(dp),'adjacentRaw':len(retained),'actualWholeLegacyDesiredEqual':True}
 for k in ('legacy','desired','retained'):
  need({n.split('/',1)[1]:v for n,v in raw_pins['debug'][k].items()}=={n.split('/',1)[1]:v for n,v in raw_pins['release'][k].items()},'all current and retained profile raw literal '+k)
 want=set(META)
 for line in commands():
  label=line.split('\t',1)[0]
  for ext in ('stdout','stderr','exit'):want.add('captures/'+label+'.'+ext)
 for p in PROFILES:
  for k in ('legacy','desired','retained'):
   for n in raw_pins[p][k]:want.add('raw/'+p+'/'+('retained'if k=='retained'else 'current')+'/'+n.split('/',1)[1])
 got={q.relative_to(root).as_posix()for q in root.rglob('*')if q.is_file()}
 need(len(want)==1199 and set(want)==got,'exact1199 pre-final raw/capture/source/historical metadata inventory')
 need(all(not (root/n).is_symlink()for n in got),'regular complete proof files')
 return {'status':'PASS','source':source,'actualRuntimeCurrentCompileOnlyGreenProfiles':2,'actualCurrentRuntimeNamedPerProfile':4,'actualAdjacentRuntimeNamedPerProfile':3,'actualCurrentRawCount':256,'actualOldRawLiteralCount':128,'actualDesiredRawLiteralCount':128,'actualAdjacentRawCount':872,'actualMarkerRowsPerProfile':376,'allCurrentAndAdjacentProfileRawLiteral':True,'allOldAndDesiredWholeAttachmentsLiteral':True,'compileOnlyNewAPIProbeNotRun':True,'allCorrectedActual':join,'rawPins':raw_pins,'oldOriginal':info['original'],'oldIndependentReceipt':info['independentReceipt'],'oldOriginalArchivePhysicallyRereadNow':False,'priorActualIndependentReceipt':prior['independentReceipt'],'priorActualOriginalArchivePhysicallyRereadNow':False,'prefinalFiles':1199}
def self_test():
 import copy
 target='r98_static_frustum_api';host={'GITHUB_WORKSPACE':'/home/runner/work/tria-rs/tria-rs','CARGO_TARGET_DIR':'/home/runner/work/_temp/tria-r98-cpu-corrected-target'};w=host['GITHUB_WORKSPACE'];pre=host['CARGO_TARGET_DIR']
 unit='0123456789abcdef';d=pre+'/debug/deps/'+target+'-'+unit;e=pre+'/debug/build/tria-render/'+unit+'/out/'+target+'-'+unit
 obj={'reason':'compiler-artifact','manifest_path':w+'/crates/tria-render/Cargo.toml','package_id':'path+file://'+w+'/crates/tria-render#1.0.0','target':{'name':target,'kind':['test'],'crate_types':['bin'],'src_path':w+'/crates/tria-render/tests/'+target+'.rs','edition':'2024','doc':False,'doctest':False,'test':True},'profile':{'opt_level':'0','debuginfo':2,'debug_assertions':True,'overflow_checks':True,'test':True},'features':[],'fresh':False,'executable':e,'filenames':[e]}
 fin={'reason':'build-finished','success':True};ser=lambda a:b''.join((json.dumps(o)+'\n').encode()for o in a)
 for exe in (d,e):
  a=copy.deepcopy(obj);a['executable']=exe;a['filenames']=[exe];need(compile_green(ser([a,fin]),b'',host,'debug')['exit']==0,'positive exact target path grammar')
 wrong=[]
 for exe in (e.replace('/out/','/deps/'),e[:-1]+'0',e.replace('/debug/','/release/'),d.replace('r98_static','other'),d+'x',d.replace(pre,'/tmp/a'),pre+'/debug/other/'+target+'-'+unit):
  a=copy.deepcopy(obj);a['executable']=exe;a['filenames']=[exe];wrong.append(([a,fin],b''))
 for k,x in [('name','other'),('edition','2021'),('kind',['lib']),('src_path',w+'/wrong')]:
  a=copy.deepcopy(obj);a['target'][k]=x;wrong.append(([a,fin],b''))
 for k,x in [('manifest_path',w+'/bad'),('package_id','wrong'),('filenames',[e,e]),('features',['unexpected'])]:
  a=copy.deepcopy(obj);a[k]=x;wrong.append(([a,fin],b''))
 a=copy.deepcopy(obj);a['profile']['opt_level']='3';wrong.append(([a,fin],b''))
 wrong.extend([([obj,obj,fin],b''),([obj,{'reason':'build-finished','success':False}],b''),([obj,fin],b'   Running r98_static_frustum_api\n'),([obj,fin,{'reason':'compiler-message','message':{'level':'error'}}],b'')])
 for a,b in wrong:
  try:compile_green(ser(a),b,host,'debug')
  except ValueError:pass
  else:raise ValueError('undetected current compiler metadata tamper')
 need(len(commands())==17 and len(META)==20 and len(raw.expected_markers('legacy'))+len(raw.expected_markers('desired'))+3+306==376,'exact current actual scope forecast')
 prior,old,_=prior_reports()
 print(json.dumps({'selfTest':'pass','syntheticCompilerNegatives':len(wrong),'raw':raw.self_test(),'historicalOwnRaw':old['actual']['actualCurrentRawCount'],'historicalAdjacentRaw':len(prior['actualPrimaryRaw']),'actualRuntime':False},sort_keys=True))
if __name__=='__main__':
 if sys.argv[1:]==['--self-test']:self_test()
 elif sys.argv[1:]==['--archived-only']:
  p,o,i=prior_reports();print(json.dumps({'archived':'PASS','oldRaw':o['actual']['actualCurrentRawCount'],'adjacentRaw':len(p['actualPrimaryRaw']),'oldOriginal':i['original'],'noOldRuntime':True},sort_keys=True))
 else:print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True,indent=2))
