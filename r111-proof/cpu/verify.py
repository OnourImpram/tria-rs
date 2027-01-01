#!/usr/bin/env python3
"""Strict R111 observed old/new proof: actual logical tuple counts and raw bytes."""
import argparse, hashlib, json, pathlib, re, struct
P=argparse.ArgumentParser()
P.add_argument('--phase',choices=('old','new'),required=True)
P.add_argument('--stdout',type=pathlib.Path,required=True)
P.add_argument('--stderr',type=pathlib.Path,required=True)
P.add_argument('--exit',type=int,required=True)
P.add_argument('--raw',type=pathlib.Path,required=True)
a=P.parse_args()
s=a.stdout.read_text(); e=a.stderr.read_text()
assert a.exit==(101 if a.phase=='old' else 0)
prefix='raster::r111_csm_rest_stream_tests::'
target='dense_directional_rest_casters_do_not_allocate_deformation_tuples'
healthy=['directional_dormant_and_active_casters_preserve_legacy_and_shadow_controls','directional_excluded_casters_do_not_request_positions_or_tuples']
titles=re.findall(r'^test (raster::r111_csm_rest_stream_tests::\w+) \.\.\. ',s,re.M)
assert sorted(titles)==sorted(prefix+n for n in [target,*healthy])
status='FAILED' if a.phase=='old' else 'ok'
passed=2 if a.phase=='old' else 3
failed=1 if a.phase=='old' else 0
assert len(re.findall(r'^test result: '+status+r'\. '+str(passed)+r' passed; '+str(failed)+r' failed; 0 ignored; 0 measured;',s,re.M))==1
assert len(re.findall(r'^ok$',s,re.M))==passed
assert len(re.findall(r'^FAILED$',s,re.M))==failed
sentinel='R111_CSM_REST_TARGET: certified directional static caster requested redundant full deformation tuples'
assert (s+e).count(sentinel)==failed
assert len(re.findall(r'\bpanicked at\b',e))==failed
assert 'error[E' not in e and 'could not compile' not in e
assert s.count('R111_CSM_REST_COMPLETE targets=12')==1
# First case marker can be on the libtest title prefix, exactly as prior R110.
modes=('ortho-main','ortho-shadow','perspective-main','perspective-shadow')
workers=(1,4,16)
pattern=r'R111_CSM_REST case=([\w-]+) workers=(\d+) buffers=(\d+) tuples=(\d+) capacity=(\d+) prepared=(\d+) positions=(\d+)'
rows={}
for match in re.finditer(pattern,s):
 case,w,*values=match.groups();key=(case,int(w));assert key not in rows
 rows[key]=tuple(map(int,values))
assert len(rows)==18 and s.count('R111_CSM_REST case=')==18
for case in (*modes,'dormant','active'):
 for w in workers:
  if case in modes:
   want=(1,32768,32768,1,32768) if a.phase=='old' else (0,0,0,1,32768)
  else: want=(1,4,4,1,4)
  assert rows[(case,w)]==want,(case,w,rows[(case,w)],want)
excluded=re.findall(r'R111_CSM_EXCLUDED workers=(\d+) cases=5 buffers=0 tuples=0 positions=0',s)
assert sorted(map(int,excluded))==list(workers) and s.count('R111_CSM_EXCLUDED workers=')==3
groups=[f'{mode}-{size}' for mode in modes for size in ('compact','dense')]+['healthy-rest','dormant','active','translated']+[f'excluded-{case}' for case in ('noncasting','blend','fully-masked','empty','line')]
suffixes=('maps','rgba','depth')
names={f'{case}-w{w}.{ext}' for case in groups for w in workers for ext in suffixes}
assert set(p.name for p in a.raw.iterdir())==names and len(names)==153
dig={};data={}
for case in groups:
 for w in workers:
  row={}
  for ext in suffixes:
   n=f'{case}-w{w}.{ext}';b=(a.raw/n).read_bytes();expected=(2 if case.startswith('perspective') else 1)*256*256*4 if ext=='maps' else 128*128*4
   assert len(b)==expected,(n,len(b),expected)
   if ext!='rgba':
    values=struct.iter_unpack('<f',b)
    seen=False
    for (v,) in values:
     assert 0<=v<=1,(n,v)
     seen|=v<1
    assert seen,n
   row[ext]=b;dig[n]=hashlib.sha256(b).hexdigest()
  data[(case,w)]=row
  assert row==data[(case,1)],(case,w,'worker-independent literal output')
for w in workers:
 for mode in modes:
  assert data[(mode+'-dense',w)]==data[(mode+'-compact',w)]
  if mode.startswith('ortho'):
   rgba=data[(mode+'-dense',w)]['rgba']
   assert rgba[(64*128+96)*4]>min(255,rgba[(64*128+32)*4]+30)
 assert data[('healthy-rest',w)]==data[('dormant',w)]
 assert data[('active',w)]==data[('translated',w)]
 assert data[('active',w)]['maps']!=data[('healthy-rest',w)]['maps']
 assert data[('active',w)]['rgba']!=data[('healthy-rest',w)]['rgba']
 assert data[('active',w)]['depth']==data[('healthy-rest',w)]['depth']
 for case in groups:
  if case.startswith('excluded-'): assert data[(case,w)]==data[('excluded-noncasting',w)]
print(json.dumps({'schema':'tria-r111-csm-rest-proof-v1','phase':a.phase,'status':'PASS','nativeExit':a.exit,
 'tests':{'passed':passed,'failed':failed},'workRows':len(rows),'excludedRows':len(excluded),
 'rawFiles':len(names),'rawSHA256':dig,'staticTupleRequestsPerDraw':32768 if a.phase=='old' else 0,
 'scope':'actual logical tuple counts, compact controls and complete cascade/RGBA/depth bytes; no RSS or elapsed-time claim'},sort_keys=True))
