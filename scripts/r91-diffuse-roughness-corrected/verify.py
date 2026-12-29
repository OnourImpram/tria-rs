#!/usr/bin/env python3
"""Strict corrected R91 API green, full old/new images, typed denials and adjacent R90 proof."""
import base64,hashlib,json,os,pathlib,re,sys
import oracle
P=pathlib.Path('scripts/r91-diffuse-roughness-corrected')
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
METHOD='render_with_diffuse_roughness'
API='crates/tria-render/tests/r91_diffuse_roughness_api.rs'
API_PIN={"bytes":310,"sha256":"2336f2c2fa2cf57ad1ad2e2c4aedf51adacb71acf2183b7882a80f4321e4bac9"}
TARGET='r91_diffuse_roughness_api'
PRIOR_PIN={"bytes":310197,"sha256":"cbb4e01021661f6d474af8abddb8511c539fe1ac9f81bea74dde1140eb670806"}
def need(v,why):
 if not v:raise AssertionError(why)
def strict(b):
 def obj(rows):
  d={}
  for k,v in rows:need(k not in d,'duplicate JSON '+k);d[k]=v
  return d
 return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def compile_green(stdout,stderr,rc,api,workspace):
 need(rc==b'0\n' and b'render_with_diffuse_roughness' in api,'actual API compile success')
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
   rows.append(f'R91_DIFFUSE_ROUGHNESS_LEGACY case=legacy-{n} workers={w} attachments=exact')
   if not oracle.persp(n):rows.append(f'R91_DIFFUSE_ROUGHNESS_LEGACY case=legacy-baked-{n} workers={w} attachments=exact')
  for n in ('standard-lambert','ordinary-ibl','invalid-camera'):
   rows.append(f'R91_DIFFUSE_ROUGHNESS_LEGACY case=legacy-{n} workers={w} attachments=exact')
 rows.append('R91_DIFFUSE_ROUGHNESS_LEGACY_TERMINAL cases=36 baked=34 changed=31 neutral=5 controls=3 constructors=4 uv=2 raw_buffers=292')
 need(len(rows)==147,'frozen 147 own markers')
 return rows
def want_desired():
 rows=[]
 for w in (1,4):
  for n in oracle.CASES:
   rows.append(f'R91_DIFFUSE_ROUGHNESS_DESIRED case=desired-{n} workers={w} attachments=exact')
  for n in ('empty','reuse-ordinary-ibl','workers-zero','workers-max'):
   rows.append(f'R91_DIFFUSE_ROUGHNESS_DESIRED case=desired-{n} workers={w} attachments=exact')
  for n in oracle.INVALID:
   rows.append(f'R91_DIFFUSE_ROUGHNESS_DENIAL case=invalid-{n} workers={w} typed=exact atomic=exact')
 rows.append('R91_DIFFUSE_ROUGHNESS_DESIRED_TERMINAL cases=36 changed=31 neutral=5 controls=4 denials=81 raw_buffers=484')
 need(len(rows)==243,'frozen 243 actual desired markers')
 return rows
def self_test():
 # Synthetic parser checks only, no hosted or Rust execution.
 api=b'pub fn probe() { render_with_diffuse_roughness(); }'
 work='/home/runner/work/tria-rs/tria-rs'
 artifact={'reason':'compiler-artifact','target':{'name':TARGET,'kind':['test'],'src_path':work+'/'+API},'manifest_path':work+'/crates/tria-render/Cargo.toml','executable':'/tmp/release/deps/'+TARGET+'-123'}
 done={'reason':'build-finished','success':True}
 pack=lambda rows:('\n'.join(json.dumps(x)for x in rows)+'\n').encode()
 compile_green(pack([artifact,done]),b'',b'0\n',api,work)
 name='r91_desired_diffuse_roughness_and_atomic_admission';target='r91_diffuse_roughness_desired';want=want_desired()
 log=lambda rows:('\n'.join(['running 1 test','test '+name+' ... ok','successes:','---- '+name+' stdout ----',*rows,'successes:','    '+name,'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s'])+'\n').encode()
 err=('     Running tests/'+target+'.rs (/tmp/test)\n').encode()
 named(log(want),err,b'0\n',name,target,want)
 bad=[]
 def reject(n,f):
  try:f()
  except (AssertionError,KeyError,TypeError,ValueError):bad.append(n)
  else:raise AssertionError('synthetic negative accepted '+n)
 reject('old-red',lambda:compile_green(pack([artifact,{**done,'success':False}]),b'',b'101\n',api,work))
 reject('no-executable',lambda:compile_green(pack([{**artifact,'executable':None},done]),b'',b'0\n',api,work))
 reject('duplicate-target',lambda:compile_green(pack([artifact,artifact,done]),b'',b'0\n',api,work))
 reject('wrong-target-source',lambda:compile_green(pack([{**artifact,'target':{**artifact['target'],'src_path':work+'/bad/'+API}},done]),b'',b'0\n',api,work))
 reject('compiler-error',lambda:compile_green(pack([artifact,{'reason':'compiler-message','message':{'level':'error'}},done]),b'',b'0\n',api,work))
 reject('unexpected-runtime',lambda:compile_green(pack([artifact,done]),b'Running tests/x.rs',b'0\n',api,work))
 reject('missing-marker',lambda:named(log(want[:-1]),err,b'0\n',name,target,want))
 reject('extra-marker',lambda:named(log([*want,'unexpected']),err,b'0\n',name,target,want))
 reject('runtime-red',lambda:named(log(want),err,b'101\n',name,target,want))
 need(len(bad)==9,'nine synthetic corrected parser negatives')
 print('R91_DIFFUSE_ROUGHNESS_CORRECTED_PARSER_PURE_PASS negatives=9 actual_runtime=false')
def main(E):
 def read(n):return (E/n).read_bytes()
 def lit(n,b):need(read(n)==b,'actual literal '+n)
 lit('parser-pure.log',b'R91_DIFFUSE_ROUGHNESS_CORRECTED_PARSER_PURE_PASS negatives=9 actual_runtime=false\n')
 expected=strict((P/'oracle-expected.json').read_bytes());model=oracle.self_test();actual=strict(read('pure-oracle.json'))
 need(actual==model and set(expected)==set(model),'exact independent frozen model')
 for k,r in model.items():
  need(r.keys()==expected[k].keys() and all(v==expected[k][n] if n!='margin'else v>.001 and abs(v-expected[k][n])<1e-10 for n,v in r.items()),'literal frozen chart '+k)
 observed=oracle.verify(E/'primary',E/'desired')
 need(observed['actualOldRaw']==584 and observed['actualDesiredRaw']==968 and observed['allActualProfilesWorkersExact'] and observed['analyticModel']==model,'all584 old and968 desired complete actual profiles/workers')
 oldbytes=(P/'prior-r91-old.json').read_bytes();need(pair(oldbytes)=={'bytes':79038,'sha256':'794033c5c22ebcbe119ace256e80f2a79dcd6cbe94d2c1b25320dc81946ab732'},'exact previously admitted old R91 compact')
 old=strict(oldbytes)
 need(old['schema']=='tria-r91-admitted-old-diffuse-roughness-compact-v1' and (old['run'],old['job'],old['artifact'])==(52452975914,162263550142,18115428289) and old['actualScopedConclusion']=='success' and old['actualOldApiBoth101']is old['actualLegacyBoth0']is old['actualDesiredNotRun']is True and old['oldReceiptCRC']==2088 and old['oldManifestRows']==2087 and old['markerCountPerProfile']==429 and old['retainedR90RawCount']==1456,'exact original old proven scope')
 need(set(old['primaryRaw'])==set(observed['actualOldRawSha256'])and len(old['primaryRaw'])==584 and all(pair((E/'primary'/n).read_bytes())==p for n,p in old['primaryRaw'].items()),'every actual current legacy byte equals admitted R91 old')
 prior_bytes=(P/'prior-r90.json').read_bytes();need(pair(prior_bytes)==PRIOR_PIN,'prior actual corrected scope compact digest')
 prior=strict(prior_bytes)
 need(old['priorR90Compact']==pair(prior_bytes),'both prior actual scopes linked')
 need(prior['schema']=='tria-r91-retained-r90-admitted-corrected-scope-v1' and (prior['run'],prior['job'],prior['artifact'])==(52436246849,162208073105,18108842029) and prior['priorScopedActualConclusion']=='success' and prior['priorOriginalOldFailurePreserved'] is True and prior['priorTypedAtomicDenials']==108 and prior['priorRawCount']==1456 and prior['crcMembers']==1503 and prior['manifestMembers']==1502 and prior['normalized']=='76c710779c18ab2c6422e6368e3d9e380597da2f','exact previously admitted scoped origin, original R90 old failure kept')
 retained=prior['raw'];rr=E/'retained-r90'
 need(set(retained)=={p.relative_to(rr).as_posix()for p in rr.rglob('*')if p.is_file()}and len(retained)==1456,'all current actual adjacent raw paths, no extras')
 for n,v in retained.items():need(pair((rr/n).read_bytes())==v,'complete current R90 raw literal prior '+n)
 need(sum(v['bytes']for v in retained.values())==24003712,'exact R90 raw bytes')
 cmds=['fetch\tcargo +1.101.0 fetch --locked --manifest-path crates/tria-render/Cargo.toml '];markers={};compiler={}
 for p in ('debug','release'):
  cmd='cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml'+(' --release'if p=='release'else '')
  phases=[
   ('api','r91_diffuse_roughness_api',None,None),
   ('legacy','r91_diffuse_roughness_legacy','r91_legacy_diffuse_and_independent_baked_controls',want_old()),
   ('desired','r91_diffuse_roughness_desired','r91_desired_diffuse_roughness_and_atomic_admission',want_desired()),
   ('r90-legacy','r90_screen_absorption_legacy','r90_legacy_screen_refraction_and_baked_absorption_controls',prior['markers'][p]['r90_legacy_screen_refraction_and_baked_absorption_controls']),
   ('r90-desired','r90_screen_absorption_desired','r90_desired_screen_refraction_absorption_and_atomic_admission',prior['markers'][p]['r90_desired_screen_refraction_absorption_and_atomic_admission'])]
  markers[p]={}
  for phase,target,name,expected in phases:
   label=p+'/'+phase
   suffix=' --no-run --message-format=json'if phase=='api'else ' -- '+name+' --exact --show-output --test-threads=1'
   cmds.append(label+'\t'+cmd+' --test '+target+suffix+' ')
   if phase=='api':
    compiler[p]=compile_green(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),pathlib.Path(API).read_bytes(),os.environ['GITHUB_WORKSPACE'])
   else:
    if phase=='r90-legacy':need(len(expected)==113,'prior exact R90 legacy markers')
    if phase=='r90-desired':need(len(expected)==169,'prior exact R90 desired markers')
    markers[p][name]=named(read(label+'.stdout'),read(label+'.stderr'),read(label+'.exit'),name,target,expected)
 need(markers['debug']==markers['release'] and sum(map(len,markers['debug'].values()))==672,'all current exact 147 old +243 desired +282 adjacent markers/profile')
 lit('commands.txt',('\n'.join(cmds)+'\n').encode());lit('fetch.exit',b'0\n');lit('runner.exit',b'0\n');lit('status-after.txt',b'')
 for n in ('base-source.sha256','source.sha256','preformat-source.sha256','normalized-source.sha256','formatter-origin.json','helper-pins.sha256','official-source.json','prior-r90.json','prior-r91-old.json'):lit(n,(P/n).read_bytes())
 rows=[]
 for l in read('helper-pins.sha256').decode().splitlines():
  h,n=l.split('  ',1);need(H(pathlib.Path(n).read_bytes())==h,'exact current helper '+n);rows.append(n+': OK')
 lit('helper-check.txt',('\n'.join(rows)+'\n').encode())
 lit('official-source-replay.txt',base64.b64decode((P/'official-source-replay.b64').read_bytes().strip(),validate=True))
 lit('source-check-after.json',read('source-check-before.json'))
 src=strict(read('source-check-before.json'));host=strict(read('host.json'))
 need(src['schema']=='tria-r91-diffuse-roughness-corrected-source-v1'and src['baseRows']==345 and src['canonicalRows']==350 and src['ownFixtureRows']==4 and src['crossOwnerRows']==1 and src['crossOwnerSource']=={'crates/tria-geometry/tests/r91_ply_connectivity.rs':'07493fc655edec0e5be2d9b445c573148307d3b92a359ec44a8a23e1320fde8d'} and src['allCurrentGitAndDiskExact']is True and src['priorSourceAllLiteral']is True and src['helper']['commit']==host['GITHUB_SHA'] and src['baseSource']==pair(read('base-source.sha256')) and src['canonicalSource']==pair(read('source.sha256')) and src['preformatSource']==pair(read('preformat-source.sha256')) and src['normalizedSource']==pair(read('normalized-source.sha256')) and src['formatterOrigin']==pair(read('formatter-origin.json')),'exact actual current hosted source before and after')
 need(host['GITHUB_JOB']=='r91-diffuse-roughness-corrected'and host['RUNNER_OS']=='Linux'and host['RUNNER_ARCH']=='X64'and int(host['GITHUB_RUN_ID'])>52452975914 and int(host['GITHUB_RUN_ATTEMPT'])>0,'new exact hosted job')
 need(read('rustc.txt').startswith(b'rustc 1.101.0 ')and read('cargo.txt').startswith(b'cargo 1.101.0 '),'exact native toolchain')
 metadata={'helper-pins.sha256','helper-check.txt','base-source.sha256','source.sha256','official-source.json','prior-r90.json','source-check-before.json','source-check-after.json','official-source-replay.txt','pure-oracle.json','parser-pure.log','host.json','rustc.txt','cargo.txt','commands.txt','status-after.txt','runner.exit','verified.json','verify.stderr','preformat-source.sha256','normalized-source.sha256','formatter-origin.json','prior-r91-old.json'}
 capture={'fetch.'+e for e in ('exit','stdout','stderr')}|{f'{p}/{phase}.{e}'for p in ('debug','release')for phase in ('api','legacy','desired','r90-legacy','r90-desired')for e in ('exit','stdout','stderr')}
 raw={'primary/'+n for n in observed['actualOldRawSha256']}|{'desired/'+n for n in observed['actualDesiredRawSha256']}|{'retained-r90/'+n for n in retained}
 paths={p.relative_to(E).as_posix()for p in E.rglob('*')if p.is_file()}
 need(len(metadata)==23 and len(capture)==33 and len(raw)==3008 and paths==metadata|capture|raw and len(paths)==3064,'complete actual unfinalized inventory')
 need(all(not p.is_symlink()for p in E.rglob('*')),'no symlink evidence')
 print(json.dumps({'schema':'tria-r91-diffuse-roughness-corrected-actual-v1','source':src,'host':host,'actualCurrentApiBothGreen':True,'actualLegacyBothGreen':True,'actualR91DesiredBothGreen':True,'actualOldR91RawLiteral':584,'actualDesiredR91Raw':968,'actualR91TypedAtomicDenials':324,'actualAdjacentR90BothLegacyAndDesiredGreen':True,'actualR90RawLiteral':1456,'actualR90MarkersPerProfile':282,'priorR91Old':{k:v for k,v in old.items()if k!='primaryRaw'},'priorR91OldCompact':pair(oldbytes),'priorR90':{k:v for k,v in prior.items()if k not in ('raw','markers')},'priorCompactReceipt':pair(prior_bytes),'observed':observed,'compilerGreen':compiler,'markers':markers,'capturePins':{n:pair(read(n))for n in sorted(capture)},'commands':pair(read('commands.txt')),'artifactExpectedMembers':3066},sort_keys=True,indent=2))
if __name__=='__main__':
 if sys.argv[1:]==['--self-test']:self_test()
 else:main(pathlib.Path(sys.argv[1]))
