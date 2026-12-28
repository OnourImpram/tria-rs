#!/usr/bin/env python3
"""R89 corrected actual: all frozen current and archived old/R88 complete raw joins."""
import base64,hashlib,json,pathlib,re,sys,zlib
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
def compile_green(profile):
 status(profile+'/api',0)
 out=b(profile+'/api.stdout').decode();err=b(profile+'/api.stderr').decode()
 assert 'test result:' not in out+err and not re.search(r'(?m)^error(?:\[|:)',out+err)
 assert len(re.findall(r'(?m)^\s*Executable tests/r89_iridescence_map_api\.rs \([^\n]+\)$',err))==1
 return pair(b(profile+'/api.stderr'))
def compact(name,origin):
 enc=(P/name).read_bytes();assert pair(enc)==origin['compactEncoded']
 dec=zlib.decompress(base64.b64decode(enc.strip(),validate=True));assert pair(dec)==origin['compactDecoded']
 return json.loads(dec)
prior=json.loads((P/'admitted-r88-origin.json').read_bytes())
ret=compact('admitted-r88-primary.b64',prior)
assert prior['run']==52377253073 and prior['job']==162008613586 and prior['artifact']==18085020961 and prior['members']==2723 and prior['manifestRows']==2722
assert prior['rawOwn']==1376 and prior['rawLiteralOld']==424 and prior['rawDesiredOnly']==952 and prior['priorOldActualProviderFailurePreserved'] is True and prior['priorOldParserSupplementalPureReplayOnly'] is True
assert ret['schema']=='tria-r89-admitted-r88-actual-primary-v1' and len(ret['rawSha256'])==1376
assert pair((P/'accepted-r88-source.sha256').read_bytes())==prior['priorSource']
old=json.loads((P/'admitted-r89-old-origin.json').read_bytes())
oldraw=compact('admitted-r89-old-primary.b64',old)
assert old['run']==52404577821 and old['job']==162101523605 and old['artifact']==18096365916 and old['members']==1972 and old['manifestRows']==1971 and old['rawOwn']==552 and old['rawRetainedR88']==1376
assert old['actualProviderSuccess'] is True and old['genuineSoleE0599Both'] is True and old['oldDesiredNotRun'] is True
assert old['original']=={"bytes":563866,"sha256":"a2394c7441876190335b4444adc4e5939b779e6ae7d9e370dfee31b2d41c5a18"}
assert old['verified']=={"bytes":231906,"sha256":"fce06a71d20845b167bafd81d70f64f6f6347ab3a4cd6d824808dbd0b9100426"}
assert old['independentReceipt']=={"bytes":345963,"sha256":"317b63051faa13570df28997b71eed6b1c47b51a013678e00a1a70b45f5b4295"}
assert oldraw['schema']=='tria-r89-admitted-old-primary-v1' and len(oldraw['rawSha256'])==552 and oldraw['retainedR88Sha256']==ret['rawSha256']
assert pair((P/'canonical-old-source.sha256').read_bytes())==old['canonicalSource']
old_markers=[]
for worker in (1,4):
 for case in oracle.CASES:
  old_markers.append(f'R89_IRIDESCENCE_LEGACY case=legacy-{case} workers={worker} attachments=exact')
  if case in oracle.BAKED:old_markers.append(f'R89_IRIDESCENCE_LEGACY case=legacy-baked-{case} workers={worker} attachments=exact')
 old_markers.append(f'R89_IRIDESCENCE_LEGACY case=legacy-invalid-camera workers={worker} attachments=exact')
old_markers.append('R89_IRIDESCENCE_LEGACY_TERMINAL cases=35 baked=33 images=138 raw_buffers=276 constructors=4 uv=2')
assert len(old_markers)==139 and oldraw['legacyMarkers']==old_markers
# Literal observed order follows the four frozen test functions' source; the
# independent oracle set must additionally agree exactly (not count only).
denials=['invalid-'+x for x in ('over-budget','ordinal','duplicate','missing-maps','valid-first-invalid-later','valid-first-second-source','hidden-source','zero-strength-source','zero-thickness-source','invalid-later-nonuniform')]
denials+=['invalid-range-'+x for x in ('negative-minimum','negative-maximum','reversed','nan-minimum','nan-maximum','inf-minimum','inf-maximum','above-limit')]
denials+=['invalid-'+x for x in ('hidden-range','scalar-too-large','scalar-too-large-with-map','ior-too-large','hidden-ior-too-large')]
for slot in ('intensity','thickness'):
 denials += ['invalid-'+slot+'-'+x for x in ('srgb','filter','mips','cpu-mip','cpu-nearest-mip','compressed','missing-complement','nan-transform','inf-offset','scale-bound','offset-bound','selected-complement-domain','selected-primary-domain')]
denials+=['invalid-'+x for x in ('double-sided','legacy-unlit','authored-unlit','normal','depth','matcap','toon','blend','mask','alpha','transmission','anisotropy','sheen','clearcoat','emissive','custom','custom-legacy-unlit','base-texture','normal-texture','mr-texture','ao-texture','emissive-texture','matcap-texture','selected','caster','lines','points','morph','skin','reflected','normal-mismatch','hidden-unsupported','strength-nan','strength-negative','strength-over','ior-nan','ior-below','thickness-nan','thickness-negative','thickness-inf','combined-camera','jitter','tone-map','exposure','bloom','ambient','hemisphere','environment-sh','five-directional','radiance-overflow','sun-overflow','camera')]
assert len(denials)==len(set(denials))==101 and set(denials)==set(oracle.DENIALS)
desired_markers=[]
for worker in (1,4):
 for label in ['desired-'+c for c in oracle.CASES]+['desired-empty','desired-worker-clamp','desired-alternating']:
  desired_markers.append(f'R89_IRIDESCENCE_DESIRED case={label} workers={worker} attachments=exact')
 for label in denials:
  desired_markers.append(f'R89_IRIDESCENCE_DESIRED case={label} workers={worker} attachments=exact')
  desired_markers.append(f'R89_IRIDESCENCE_DENIAL case={label} workers={worker} typed=exact atomic=exact')
desired_markers.append('R89_IRIDESCENCE_DESIRED_TERMINAL cases=35 unchanged=4 baked=33 denials=202 images=278 raw_buffers=556')
assert len(desired_markers)==481
status('fetch',0)
compiled={};counts={}
for pr in ('debug','release'):
 compiled[pr]=compile_green(pr)
 status(pr+'/legacy',0);status(pr+'/desired',0)
 got=markers(pr,'legacy','r89_legacy_iridescence_scalar_and_baked_controls','R89_IRIDESCENCE_')
 assert got==old_markers
 current=markers(pr,'desired','r89_desired_iridescence_maps_and_atomic_admission','R89_IRIDESCENCE_')
 assert current==desired_markers and sum(x.startswith('R89_IRIDESCENCE_DENIAL ') for x in current)==202
 counts[pr]={"legacy":len(got),"desired":len(current),"typedDenials":202}
 for phase,test in [('legacy','r88_legacy_clearcoat_scalar_and_baked_controls'),('desired','r88_desired_clearcoat_normal_maps_and_atomic_admission')]:
  status(pr+'/r88-'+phase,0)
  got=markers(pr,'r88-'+phase,test,'R88_COAT_NORMAL_')
  assert got==ret['markers'][phase] and len(got)==ret['profileMarkerCount'][pr+'/'+phase]
  counts[pr]['r88-'+phase]=len(got)
current=oracle.verify(E/'primary',E/'desired')
assert current['oldOwn']==552 and current['desiredOwn']==1112 and current['oldRawSha256']==oldraw['rawSha256']
old_paths={p.relative_to(E/'retained').as_posix():p for p in (E/'retained').rglob('*') if p.is_file()}
assert set(old_paths)==set(ret['rawSha256'])
assert all(not p.is_symlink() and len(p.read_bytes())==16384 and h(p.read_bytes())==ret['rawSha256'][n] for n,p in old_paths.items())
for folder in (E/'primary',E/'desired',E/'retained'):
 assert all(not p.is_symlink() for p in folder.rglob('*'))
assert b('status-after.txt')==b'' and json.loads(b('pure-oracle.json'))==oracle.self_test()
expected_model=json.loads((P/'oracle-expected.json').read_bytes());observed_model=json.loads(b('pure-oracle.json'))
assert set(expected_model)==set(observed_model)==set(oracle.CASES)
for name,expected_row in expected_model.items():
 got=observed_model[name];assert all(got[k]==expected_row[k] for k in ('ordinary','mapped','depth_analytic')) and got['color_margin']>0.001
src=json.loads(b('source-check.json'));assert src['allCurrentGitAndDiskExact'] is True and src['priorCanonicalSourceAllLiteral'] is True and src['baseRows']==333 and src['canonicalRows']==340
assert src['canonicalSource']==old['canonicalSource'] and src['normalizedSource']==pair(b('source.sha256'))
assert b('formatter-origin.json')==(P/'formatter-origin.json').read_bytes() and src['formatter']==json.loads(b('formatter-origin.json'))
host=json.loads(b('host.json'));assert host['GITHUB_JOB']=='r89-iridescence-map-corrected' and host['GITHUB_SHA']==src['helper']['commit'] and host['RUNNER_OS']=='Linux' and host['RUNNER_ARCH']=='X64' and int(host['GITHUB_RUN_ID'])>old['run'] and int(host['GITHUB_RUN_ATTEMPT'])>0
assert b('rustc.txt').splitlines()[0].startswith(b'rustc 1.101.0 ') and b('cargo.txt').startswith(b'cargo 1.101.0 ')
assert b('official-source.json')==(P/'official-source.json').read_bytes()
assert b('official-source-replay.txt')==base64.b64decode((P/'official-source-replay.b64').read_bytes().strip(),validate=True)
assert b('admitted-r88-origin.json')==(P/'admitted-r88-origin.json').read_bytes() and b('admitted-r89-old-origin.json')==(P/'admitted-r89-old-origin.json').read_bytes()
# Verifier stdout/stderr destinations exist, while final verify and runner
# exits and the complete manifest are written after this verifier returns.
meta={'helper-pins.sha256','helper-check.txt','source.sha256','source-check.json','host.json','rustc.txt','cargo.txt','official-source.json','official-source-replay.txt','admitted-r88-origin.json','admitted-r89-old-origin.json','formatter-origin.json','pure-oracle.json','fetch.stdout','fetch.stderr','fetch.exit','status-after.txt','verified.json','verify.stderr'}
for pr in ('debug','release'):
 for phase in ('api','legacy','desired','r88-legacy','r88-desired'):
  meta.update(f'{pr}/{phase}.{suffix}'for suffix in ('stdout','stderr','exit'))
files={p.relative_to(E).as_posix()for p in E.rglob('*')if p.is_file()}
expected=meta|{'primary/'+n for n in current['oldRawSha256']}|{'desired/'+n for n in current['desiredRawSha256']}|{'retained/'+n for n in ret['rawSha256']}
assert files==expected and len(files)==3089
print(json.dumps({"schema":"tria-r89-iridescence-map-corrected-actual-v1","phase":"corrected","apiCompilesBoth":True,"allHealthyRuntimePassed":True,"actualMarkerCounts":counts,"typedDenialsActual":404,"allAnalyticAndBakedRawExact":True,"allWorkerProfilesExact":True,"rawOwn":1664,"rawLiteralOld":552,"rawDesiredOnly":1112,"rawRetainedR88":1376,"rawTotal":3040,"apiLogs":compiled,"priorActualOrigin":prior,"oldActualOrigin":old,"oldRawSha256":current['oldRawSha256'],"desiredRawSha256":current['desiredRawSha256'],"retainedR88Sha256":ret['rawSha256'],"host":host,"source":src},sort_keys=True,indent=2))
