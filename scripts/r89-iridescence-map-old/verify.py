#!/usr/bin/env python3
"""R89 old actual: one precise compiler absence, genuine healthy visual controls, exact historical raw."""
import base64,hashlib,json,os,pathlib,re,sys,zlib
import oracle
P=pathlib.Path(__file__).resolve().parent;E=pathlib.Path(sys.argv[1])
def h(b):return hashlib.sha256(b).hexdigest()
def pair(b):return {"bytes":len(b),"sha256":h(b)}
def b(n):return (E/n).read_bytes()
def status(n,wanted):assert b(n+'.exit')==str(wanted).encode()+b'\n',n
def markers(profile,phase,test,marker_prefix):
 lines=b(profile+'/'+phase+'.stdout').decode().splitlines();found=[]
 assert lines.count('running 1 test')==1
 head='test '+test+' ... '
 for line in lines:
  if line.startswith(head):
   assert not found and line[len(head):].startswith(marker_prefix)
   line=line[len(head):]
  if line.startswith(marker_prefix):found.append(line)
  else:assert marker_prefix not in line
 assert sum(re.fullmatch(r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s',x)is not None for x in lines)==1
 assert lines.count('ok')==1
 return found
def compile_red(profile):
 status(profile+'/api',101)
 out=b(profile+'/api.stdout').decode();err=b(profile+'/api.stderr').decode()
 assert 'test result:' not in out+err
 errors=[line for line in err.splitlines() if line.startswith('error')]
 assert len(errors)==2 and re.fullmatch(r'error\[E0599\]: no method named `render_with_iridescence_maps` found for mutable reference `&mut SoftwareFramebuffer` in the current scope',errors[0])
 assert errors[1]=='error: could not compile `tria-render` (test "r89_iridescence_map_api") due to 1 previous error'
 assert len(re.findall(r'(?m)^\s*--> crates/tria-render/tests/r89_iridescence_map_api\.rs:6:\d+\s*$',err))==1
 assert set(re.findall(r'error\[E\d+\]',err))=={'error[E0599]'}
 return pair(b(profile+'/api.stderr'))
prior=json.loads((P/'admitted-r88-origin.json').read_bytes())
enc=(P/'admitted-r88-primary.b64').read_bytes()
assert pair(enc)==prior['compactEncoded']=={"bytes":15741,"sha256":"f38b1203514e5a2cc04a89593bd194ffb9ea9403b642c8c84c2d009682480118"}
decoded=zlib.decompress(base64.b64decode(enc.strip(),validate=True));assert pair(decoded)==prior['compactDecoded']
ret=json.loads(decoded)
assert prior['run']==52377253073 and prior['job']==162008613586 and prior['artifact']==18085020961 and prior['members']==2723 and prior['manifestRows']==2722
assert prior['rawOwn']==1376 and prior['rawLiteralOld']==424 and prior['rawDesiredOnly']==952 and prior['priorOldActualProviderFailurePreserved'] is True and prior['priorOldParserSupplementalPureReplayOnly'] is True
assert ret['schema']=='tria-r89-admitted-r88-actual-primary-v1' and len(ret['rawSha256'])==1376
assert pair((P/'accepted-r88-source.sha256').read_bytes())==prior['priorSource']
old_markers=[]
for worker in (1,4):
 for case in oracle.CASES:
  old_markers.append(f'R89_IRIDESCENCE_LEGACY case=legacy-{case} workers={worker} attachments=exact')
  if case in oracle.BAKED:old_markers.append(f'R89_IRIDESCENCE_LEGACY case=legacy-baked-{case} workers={worker} attachments=exact')
 old_markers.append(f'R89_IRIDESCENCE_LEGACY case=legacy-invalid-camera workers={worker} attachments=exact')
old_markers.append('R89_IRIDESCENCE_LEGACY_TERMINAL cases=35 baked=33 images=138 raw_buffers=276 constructors=4 uv=2')
assert len(old_markers)==139
status('fetch',0)
red={};counts={}
for pr in ('debug','release'):
 red[pr]=compile_red(pr)
 status(pr+'/legacy',0)
 got=markers(pr,'legacy','r89_legacy_iridescence_scalar_and_baked_controls','R89_IRIDESCENCE_')
 assert got==old_markers
 counts[pr]={"legacy":len(got)}
 for phase,test in [('legacy','r88_legacy_clearcoat_scalar_and_baked_controls'),('desired','r88_desired_clearcoat_normal_maps_and_atomic_admission')]:
  status(pr+'/r88-'+phase,0)
  got=markers(pr,'r88-'+phase,test,'R88_COAT_NORMAL_')
  assert got==ret['markers'][phase] and len(got)==ret['profileMarkerCount'][pr+'/'+phase]
  counts[pr]['r88-'+phase]=len(got)
current=oracle.verify(E/'primary')
assert current['oldOwn']==552 and current['desiredOwn']==0
old_paths={p.relative_to(E/'retained').as_posix():p for p in (E/'retained').rglob('*') if p.is_file()}
assert set(old_paths)==set(ret['rawSha256'])
assert all(not p.is_symlink() and len(p.read_bytes())==16384 and h(p.read_bytes())==ret['rawSha256'][n] for n,p in old_paths.items())
for folder in (E/'primary',E/'retained'):
 assert all(not p.is_symlink() for p in folder.rglob('*'))
assert b('status-after.txt')==b'' and json.loads(b('pure-oracle.json'))==oracle.self_test()
expected_model=json.loads((P/'oracle-expected.json').read_bytes());observed_model=json.loads(b('pure-oracle.json'))
assert set(expected_model)==set(observed_model)==set(oracle.CASES)
for name,expected_row in expected_model.items():
 got=observed_model[name];assert all(got[k]==expected_row[k] for k in ('ordinary','mapped','depth_analytic')) and got['color_margin']>0.001
src=json.loads(b('source-check.json'));assert src['allCurrentGitAndDiskExact'] is True and src['priorSourceAllLiteral'] is True and src['baseRows']==333 and src['canonicalRows']==340 and src['fixtureRows']==4 and src['adjacentGeometryTestRows']==3
assert src['canonicalSource']==pair(b('source.sha256'))
host=json.loads(b('host.json'))
assert host['GITHUB_JOB']=='r89-iridescence-map-old' and host['GITHUB_SHA']==src['helper']['commit'] and host['RUNNER_OS']=='Linux' and host['RUNNER_ARCH']=='X64' and int(host['GITHUB_RUN_ID'])>prior['run'] and int(host['GITHUB_RUN_ATTEMPT'])>0
assert b('rustc.txt').splitlines()[0].startswith(b'rustc 1.101.0 ') and b('cargo.txt').startswith(b'cargo 1.101.0 ')
assert b('official-source.json')==(P/'official-source.json').read_bytes()
assert b('official-source-replay.txt')==base64.b64decode((P/'official-source-replay.b64').read_bytes().strip(),validate=True)
assert b('admitted-r88-origin.json')==(P/'admitted-r88-origin.json').read_bytes()
# The runner emits verifier stdout/stderr and final exit/manifest after this
# process returns. Check entire evidence set already written, including the
# empty stdout/stderr destinations opened by the shell.
meta={'helper-pins.sha256','helper-check.txt','source.sha256','source-check.json','host.json','rustc.txt','cargo.txt','official-source.json','official-source-replay.txt','admitted-r88-origin.json','pure-oracle.json','fetch.stdout','fetch.stderr','fetch.exit','status-after.txt','verified.json','verify.stderr'}
for pr in ('debug','release'):
 for phase in ('api','legacy','r88-legacy','r88-desired'):
  meta.update(f'{pr}/{phase}.{suffix}'for suffix in ('stdout','stderr','exit'))
files={p.relative_to(E).as_posix()for p in E.rglob('*')if p.is_file()}
expected=meta|{'primary/'+n for n in current['oldRawSha256']}|{'retained/'+n for n in ret['rawSha256']}
assert files==expected and len(files)==1969
print(json.dumps({"schema":"tria-r89-iridescence-map-old-actual-v1","phase":"old","compileAbsentSoleE0599Both":True,"legacyPassedBoth":True,"actualMarkerCounts":counts,"allAnalyticAndBakedRawExact":True,"allWorkerProfilesExact":True,"ownRaw":552,"retainedR88Raw":1376,"rawTotal":1928,"oldDesiredNotRun":True,"redLogs":red,"priorActualOrigin":prior,"ownRawSha256":current['oldRawSha256'],"retainedR88Sha256":ret['rawSha256'],"host":host,"source":src},sort_keys=True,indent=2))
