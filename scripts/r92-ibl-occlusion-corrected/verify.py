#!/usr/bin/env python3
"""Strict corrected R92 API green, complete legacy+desired native raw and adjacent R91 actual."""
import base64,hashlib,json,os,pathlib,re,sys
import oracle
P=pathlib.Path('scripts/r92-ibl-occlusion-corrected')
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
API='crates/tria-render/tests/r92_ibl_occlusion_api.rs'
TARGET='r92_ibl_occlusion_api'
PRIOR_PIN={"bytes":339658,"sha256":"2f52d08ba6429e09414f0cefea5141174d6ceab28865b9c3b60199417effe058"}
OLD_PIN={'bytes': 118927, 'sha256': 'e07ad7132f76d79182431d83e4a9774eaf6f9ac686ba0c1c69014fc9066a8daa'}
def need(v,why):
 if not v:raise AssertionError(why)
def strict(b):
 def obj(rows):
  d={}
  for k,v in rows:need(k not in d,'duplicate JSON '+k);d[k]=v
  return d
 return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def named(stdout,stderr,rc,name,target,expected):
 need(rc==b'0\n','actual named runtime exit '+name)
 e=stderr.decode()
 need(not re.search(r'(?m)^error(?:\[|:)|panicked at|FAILED',e) and e.count('Running tests/')==1 and e.count('Running tests/'+target+'.rs (')==1,'one selected healthy cargo target '+target)
 # --show-output is pinned in the command receipt; isolate exact harness
 # ordering instead of silently filtering malformed or unknown log rows.
 rows=[l for l in stdout.decode().splitlines()if l]
 need(rows[:4]==['running 1 test','test '+name+' ... ok','successes:','---- '+name+' stdout ----'],'strict show-output header '+name)
 need(rows[-3:-1]==['successes:','    '+name]and re.fullmatch(r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s',rows[-1])is not None,'strict actual success summary '+name)
 need(rows[4:-3]==expected,'every exact ordered actual marker '+name)
 return rows[4:-3]
def want_old():
 rows=[]
 for w in (1,4):
  for n in oracle.CASES:
   rows.append(f'R92_IBL_OCCLUSION_LEGACY case=legacy-{n} workers={w} attachments=exact')
   if not oracle.persp(n):rows.append(f'R92_IBL_OCCLUSION_LEGACY case=legacy-baked-{n} workers={w} attachments=exact')
   if n in ('diffuse-quarter','spec-grazing-smooth'):rows.append(f'R92_IBL_OCCLUSION_LEGACY case=legacy-physical-baked-{n} workers={w} attachments=exact')
  for n in ('no-ibl','invalid-camera'):
   rows.append(f'R92_IBL_OCCLUSION_LEGACY case=legacy-{n} workers={w} attachments=exact')
 rows.append('R92_IBL_OCCLUSION_LEGACY_TERMINAL cases=34 baked=32 physical_baked=2 changed=24 neutral=10 controls=2 raw_buffers=280')
 need(len(rows)==141,'frozen 141 actual own markers')
 return rows
def compile_green(stdout,stderr,rc,api,workspace):
 need(rc==b'0\n' and b'render_with_ibl_occlusion' in api,'actual API compile success')
 finished=[];errors=[];targets=[]
 for line in stdout.decode().splitlines():
  need(line.startswith('{'),'only structured Cargo compiler output')
  row=strict(line)
  if row.get('reason')=='build-finished':finished.append(row['success'])
  if row.get('reason')=='compiler-message'and row['message']['level']=='error':errors.append(row)
  if row.get('reason')=='compiler-artifact'and row['target']['name']==TARGET:targets.append(row)
 need(finished==[True]and not errors and len(targets)==1,'exact actual API build finished and executable')
 row=targets[0];workspace=pathlib.PurePosixPath(workspace)
 need(workspace.is_absolute()and '..'not in workspace.parts,'exact absolute cargo workspace')
 need(row['target']['src_path']==str(workspace/API)and row['manifest_path']==str(workspace/'crates/tria-render/Cargo.toml')and row['target']['kind']==['test'],'exact Cargo target and source owner')
 path=pathlib.PurePosixPath(row['executable']);need(path.is_absolute()and '..'not in path.parts and path.name.startswith(TARGET+'-'),'actual produced API executable identity')
 err=stderr.decode();need('Running tests/'not in err and 'test result:'not in err and b'test result:'not in stdout and not re.search(r'(?m)^error(?:\[|:)',err),'compile-only success, no runtime')
 return {'exit':0,'target':row['target'],'executable':row['executable'],'stdout':pair(stdout),'stderr':pair(stderr)}
def want_desired():
 rows=[]
 for w in (1,4):
  for n in oracle.CASES:
   rows.append(f'R92_IBL_OCCLUSION_DESIRED case=desired-{n} workers={w} attachments=exact')
  for n in ('empty','reuse-no-ibl','workers-zero','workers-max'):
   rows.append(f'R92_IBL_OCCLUSION_DESIRED case=desired-{n} workers={w} attachments=exact')
  for n in oracle.INVALID:
   rows.append(f'R92_IBL_OCCLUSION_DENIAL case=invalid-{n} workers={w} typed=exact atomic=exact')
 rows.append('R92_IBL_OCCLUSION_DESIRED_TERMINAL cases=34 changed=24 neutral=10 controls=4 denials=82 raw_buffers=480')
 need(len(rows)==241,'frozen 241 actual desired markers')
 return rows
def self_test():
 # Pure synthetic parser controls, never actual native evidence.
 work='/home/runner/work/tria-rs/tria-rs'
 api=b'pub fn probe() { render_with_ibl_occlusion(); }'
 artifact={'reason':'compiler-artifact','target':{'name':TARGET,'kind':['test'],'src_path':work+'/'+API},'manifest_path':work+'/crates/tria-render/Cargo.toml','executable':'/tmp/release/deps/'+TARGET+'-123'}
 done={'reason':'build-finished','success':True}
 pack=lambda rows:('\n'.join(json.dumps(x)for x in rows)+'\n').encode()
 compile_green(pack([artifact,done]),b'',b'0\n',api,work)
 name='r92_desired_ibl_occlusion_and_atomic_admission';target='r92_ibl_occlusion_desired';desired=want_desired()
 runtime=lambda rows:('\n'.join(['running 1 test','test '+name+' ... ok','successes:','---- '+name+' stdout ----',*rows,'successes:','    '+name,'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s'])+'\n').encode()
 stderr=('     Running tests/'+target+'.rs (/tmp/test)\n').encode()
 named(runtime(desired),stderr,b'0\n',name,target,desired)
 bad=[]
 def reject(n,f):
  try:f()
  except (AssertionError,KeyError,ValueError):bad.append(n)
  else:raise AssertionError('wrong synthetic accepted '+n)
 reject('wrong-build',lambda:compile_green(pack([artifact,{**done,'success':False}]),b'',b'0\n',api,work))
 reject('missing-artifact',lambda:compile_green(pack([done]),b'',b'0\n',api,work))
 reject('wrong-cargo-target',lambda:compile_green(pack([{**artifact,'target':{**artifact['target'],'name':'fake'}},done]),b'',b'0\n',api,work))
 reject('wrong-target-path',lambda:compile_green(pack([{**artifact,'target':{**artifact['target'],'src_path':'/tmp/forged.rs'}},done]),b'',b'0\n',api,work))
 reject('wrong-manifest-path',lambda:compile_green(pack([{**artifact,'manifest_path':work+'/Cargo.toml'},done]),b'',b'0\n',api,work))
 reject('runtime-not-compile',lambda:compile_green(pack([artifact,done]),b'Running tests/\n',b'0\n',api,work))
 reject('missing-desired-marker',lambda:named(runtime(desired[:-1]),stderr,b'0\n',name,target,desired))
 reject('extra-desired-marker',lambda:named(runtime(desired+['extra']),stderr,b'0\n',name,target,desired))
 reject('old-marker-as-desired',lambda:named(runtime(want_old()),stderr,b'0\n',name,target,desired))
 need(len(bad)==9,'nine strict parser negatives')
 print('R92_IBL_OCCLUSION_CORRECTED_PARSER_PURE_PASS negatives=9 actual_runtime=false')
def main(E):
 def read(n):return (E/n).read_bytes()
 def lit(n,b):need(read(n)==b,'literal actual '+n)
 lit('parser-pure.log',b'R92_IBL_OCCLUSION_CORRECTED_PARSER_PURE_PASS negatives=9 actual_runtime=false\n')
 expected=strict((P/'oracle-expected.json').read_bytes());model=oracle.self_test();actual=strict(read('pure-oracle.json'))
 need(actual==model and set(expected)==set(model),'exact frozen analytic model')
 for k,r in model.items():
  need(r.keys()==expected[k].keys() and all(v==expected[k][n]if n!='margin'else v>.006 and abs(v-expected[k][n])<1e-10 for n,v in r.items()),'literal frozen chart '+k)
 observed=oracle.verify(E/'primary',E/'desired')
 need(observed['actualOldRaw']==560 and observed['actualDesiredRaw']==960 and observed['allActualProfilesWorkersExact']is True and observed['analyticModel']==model and observed['actualPerspectiveDepthMax']<2e-7,'complete old and new raw/analytic typed sentinel')
 oldbytes=(P/'prior-r92-old.json').read_bytes();need(pair(oldbytes)==OLD_PIN,'exact actual old compact receipt')
 old=strict(oldbytes)
 need(old['schema']=='tria-r92-cpu-ibl-occlusion-admitted-old-v1' and (old['run'],old['job'],old['artifact'])==(52476437054,162340445261,18125363315) and old['crcMembers']==2162 and old['manifestMembers']==2161 and old['oldApiBothRed']is old['oldHealthyBothGreen']is old['oldDesiredNotRun']is old['v2NoRuntime']is old['localAuditorFirstFailurePreserved']is True,'original V1 actual old success, V2 source-only reuse')
 need(old['archive']=={'bytes':662205,'sha256':'92e87bd962e4795dcfaf223f0c424e9b0727b0c8edb6c1112e56e6f0ad201575'} and old['independentReceipt']=={'bytes':709542,'sha256':'453096b932fbae3a9356aa432b6dcc0ce16ed190e676d810649ac40c3b28b168'} and old['v2ScopeApplicability']=={'bytes':44749,'sha256':'f282e32a6a42e9d04a88361325302eaf69b2e0246244e12e63758bb6d3d46daa'},'actual prior exact identity and applicability')
 need(len(old['raw'])==560 and set(old['raw'])==set(observed['actualOldRawSha256'])and all(pair(read('primary/'+n))==v and v['sha256']==observed['actualOldRawSha256'][n]for n,v in old['raw'].items()),'every actual old current raw literally retained')
 priorbytes=(P/'prior-r91.json').read_bytes();need(pair(priorbytes)==PRIOR_PIN,'literal R91 adjacent actual compact')
 prior=strict(priorbytes);need(prior['schema']=='tria-r92-retained-r91-admitted-corrected-scope-v1'and (prior['run'],prior['job'],prior['artifact'])==(52457578184,162278576473,18118950015)and prior['priorRawCount']==1552 and prior['priorTypedAtomicDenials']==324 and prior['independentReceipt']=={'bytes':589369,'sha256':'e2eda439627706481dc90f7b16b4e490fd6d944da10ca48b799ec5d80b5acf29'} and prior['priorR90NoFurtherRuntime']is True,'prior exact actual R91 and historical R90 not rerun')
 ret=prior['raw'];root=E/'retained-r91'
 need(set(ret)=={p.relative_to(root).as_posix()for p in root.rglob('*')if p.is_file()}and len(ret)==1552 and sum(v['bytes']for v in ret.values())==25427968,'exact complete adjacent inventory')
 for n,v in ret.items():need(pair(read('retained-r91/'+n))==v,'literal current R91 raw '+n)
 cmds=['fetch\tcargo +1.101.0 fetch --locked --manifest-path crates/tria-render/Cargo.toml '];markers={};compiler={}
 for profile in ('debug','release'):
  cmd='cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml'+(' --release'if profile=='release'else '')
  legacy='r92_legacy_scalar_ibl_occlusion_and_baked_controls';desired='r92_desired_ibl_occlusion_and_atomic_admission';r91old='r91_legacy_diffuse_and_independent_baked_controls';r91new='r91_desired_diffuse_roughness_and_atomic_admission'
  opts=[('api',TARGET,None,None),('legacy','r92_ibl_occlusion_legacy',legacy,want_old()),('desired','r92_ibl_occlusion_desired',desired,want_desired()),('r91-legacy','r91_diffuse_roughness_legacy',r91old,prior['markers'][profile][r91old]),('r91-desired','r91_diffuse_roughness_desired',r91new,prior['markers'][profile][r91new])]
  markers[profile]={}
  for phase,target,name,expected in opts:
   label=profile+'/'+phase
   suffix=' --no-run --message-format=json'if phase=='api'else ' -- '+name+' --exact --show-output --test-threads=1'
   cmds.append(label+'\t'+cmd+' --test '+target+suffix+' ')
   if phase=='api':
    compiler[profile]=compile_green(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),pathlib.Path(API).read_bytes(),os.environ['GITHUB_WORKSPACE'])
   else:
    markers[profile][name]=named(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),name,target,expected)
  need(markers[profile][legacy]==old['markers'][profile] and len(markers[profile][r91old])==147 and len(markers[profile][r91new])==243,'all literal old and adjacent raw marker semantics')
 need(markers['debug']==markers['release']and sum(map(len,markers['debug'].values()))==772,'all772 exact ordered actual marker rows/profile')
 lit('commands.txt',('\n'.join(cmds)+'\n').encode());lit('fetch.exit',b'0\n');lit('runner.exit',b'0\n');lit('status-after.txt',b'')
 for n in ('base-source.sha256','canonical-source.sha256','preformat-source.sha256','normalized-source.sha256','preformat-changes.json','formatter-origin.json','helper-pins.sha256','official-source.json','prior-r91.json','prior-r92-old.json'):lit(n,(P/n).read_bytes())
 rows=[]
 for l in read('helper-pins.sha256').decode().splitlines():
  h,n=l.split('  ',1);need(H(pathlib.Path(n).read_bytes())==h,'exact current helper '+n);rows.append(n+': OK')
 lit('helper-check.txt',('\n'.join(rows)+'\n').encode())
 lit('official-source-replay.txt',base64.b64decode((P/'official-source-replay.b64').read_bytes().strip(),validate=True))
 lit('source-check-after.json',read('source-check-before.json'))
 src=strict(read('source-check-before.json'));host=strict(read('host.json'));fo=strict(read('formatter-origin.json'))
 need(src['schema']=='tria-r92-cpu-ibl-occlusion-corrected-source-v1' and src['canonicalRows']==358 and src['baseRows']==351 and src['canonical']=={'commit':'d6c2759fecc70320cc7bdc379a10a1a08e05f797','tree':'0b739c16001e50cd5afcc187ed6bfce886ecacb8'} and src['allCurrentGitAndDiskExact']is True and src['priorV1CpuSelectedSourceLiteral']is True and src['helper']['commit']==host['GITHUB_SHA'] and src['formatterOrigin']==pair(read('formatter-origin.json'))and fo['actualFormatterConclusion']=='success','exact current source and admitted source-only reuse')
 need(host['GITHUB_JOB']=='r92-ibl-occlusion-corrected'and host['RUNNER_OS']=='Linux'and host['RUNNER_ARCH']=='X64'and int(host['GITHUB_RUN_ID'])>52478970109 and int(host['GITHUB_RUN_ATTEMPT'])>0,'new real hosted corrected job')
 need(read('rustc.txt').startswith(b'rustc 1.101.0 ')and read('cargo.txt').startswith(b'cargo 1.101.0 '),'actual toolchain')
 metadata={'helper-pins.sha256','helper-check.txt','base-source.sha256','canonical-source.sha256','preformat-source.sha256','normalized-source.sha256','preformat-changes.json','formatter-origin.json','official-source.json','prior-r91.json','prior-r92-old.json','source-check-before.json','source-check-after.json','official-source-replay.txt','pure-oracle.json','parser-pure.log','host.json','rustc.txt','cargo.txt','commands.txt','status-after.txt','runner.exit','verified.json','verify.stderr'}
 captures={'fetch.'+e for e in ('exit','stdout','stderr')}|{f'{p}/{phase}.{e}'for p in ('debug','release')for phase in ('api','legacy','desired','r91-legacy','r91-desired')for e in ('exit','stdout','stderr')}
 raw={'primary/'+n for n in observed['actualOldRawSha256']}|{'desired/'+n for n in observed['actualDesiredRawSha256']}|{'retained-r91/'+n for n in ret}
 paths={p.relative_to(E).as_posix()for p in E.rglob('*')if p.is_file()}
 need(len(metadata)==24 and len(captures)==33 and len(raw)==3072 and paths==metadata|captures|raw and len(paths)==3129,'complete actual unfinalized inventory')
 need(all(not p.is_symlink()for p in E.rglob('*'))and sum((E/n).stat().st_size for n in raw)==50331648,'all50331648 complete raw bytes')
 print(json.dumps({'schema':'tria-r92-ibl-occlusion-corrected-actual-v1','source':src,'host':host,'actualApiBothGreen':True,'actualLegacyBothGreen':True,'actualDesiredBothGreen':True,'actualOldRawLiteral':560,'actualDesiredRaw':960,'actualTypedAtomicDenials':328,'actualAdjacentR91BothLegacyAndDesiredGreen':True,'actualR91RawLiteral':1552,'actualR91MarkersPerProfile':390,'priorR92Old':{k:v for k,v in old.items()if k not in ('raw','markers')},'priorR92Compact':pair(oldbytes),'priorR91':{k:v for k,v in prior.items()if k not in ('raw','markers')},'priorR91Compact':pair(priorbytes),'observed':observed,'compilerGreen':compiler,'markers':markers,'capturePins':{n:pair(read(n))for n in sorted(captures)},'commands':pair(read('commands.txt')),'artifactExpectedMembers':3131},sort_keys=True,indent=2))
if __name__=='__main__':
 if sys.argv[1:]==['--self-test']:self_test()
 else:main(pathlib.Path(sys.argv[1]))
