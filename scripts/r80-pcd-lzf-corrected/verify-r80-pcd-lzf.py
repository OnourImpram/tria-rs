#!/usr/bin/env python3
"""Strict raw native/official PCD test-first classifier, separate from the product parser."""
from pathlib import Path
import argparse, collections, hashlib, json, re
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def require(condition,message):
 if not condition:raise ValueError(message)
pa=argparse.ArgumentParser();pa.add_argument('--mode',choices=['old','corrected'],required=True);pa.add_argument('--dir',type=Path,required=True);pa.add_argument('--helper',type=Path,required=True);pa.add_argument('--out',type=Path,required=True);args=pa.parse_args()
mode=args.mode;E=args.dir;K=args.helper
expected=json.loads((K/'expected.json').read_bytes());prior=json.loads((K/'prior-r78.json').read_bytes())
positive=expected['positive'];negative=expected['negative'];require(len(positive)==5 and len(negative)==44,'frozen fixture inventory')
old_error='PCD only ascii and uncompressed binary DATA are supported'
cap_errors={'header-cap-plus-one':'PCD missing DATA or header exceeds 16 KiB','file-cap-plus-one':'PCD source file exceeds 8 MiB'}
schema_errors={
 'unknown-field':'PCD unsupported FIELDS entry','duplicate-field':'PCD duplicate or excessive fields',
 'organized':'PCD requires an unorganized cloud of 1 to 250000 points with WIDTH equal to POINTS',
 'width-mismatch':'PCD requires an unorganized cloud of 1 to 250000 points with WIDTH equal to POINTS',
 'nonidentity-viewpoint':'PCD only omitted or identity VIEWPOINT is supported',
 'wrong-count':'PCD requires scalar SIZE 4 fields and COUNT 1 (or omitted COUNT)',
 'partial-normal':'PCD requires complete xyz and optional complete normal triples',
 'point-cap-plus-one':'PCD requires an unorganized cloud of 1 to 250000 points with WIDTH equal to POINTS'
}
summary_rx=re.compile(r'^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;',re.M)
def read_actual(stem,rc,passed,failed,filtered):
 stdout=(E/(stem+'.stdout')).read_bytes();stderr=(E/(stem+'.stderr')).read_bytes();exitb=(E/(stem+'.exit')).read_bytes()
 require(exitb==f'{rc}\n'.encode(),f'{stem} exact exit')
 raw=stdout.decode('utf-8'); err=stderr.decode('utf-8')
 want='ok' if rc==0 else 'FAILED'
 summaries=summary_rx.findall(raw)
 require(summaries==[(want,str(passed),str(failed),'0','0',str(filtered))],f'{stem} exact actual test summary {summaries!r}')
 return raw,err,dict(stdout=M(stdout),stderr=M(stderr),exit=M(exitb),passed=passed,failed=failed,filtered=filtered,rc=rc)
def markers(txt,version):return sorted(re.findall(rf'R{version}_PCD_[A-Z_]+ [^\r\n]+',txt))
def exact_rows(actual,want,label):
 require(collections.Counter(actual)==collections.Counter(want) and len(set(actual))==len(actual),f'{label} exact marker set')
 return dict(count=len(actual),sha256=H('\n'.join(sorted(actual)).encode()),rows=sorted(actual))
profiles={}
for profile in ['debug','release']:
 raw,err,receipt=read_actual('legacy-'+profile,0,2,0,5)
 actual=markers(raw,'80')
 hs=[f'R80_PCD_LZF_HEALTHY case={x["case"]} points={x["points"]} aos_bytes={x["aosBytes"]} aos_fnv={x["aosFnv"]} wire_fnv={x["wireFnv"]} stream_fnv={x["streamFnv"]} exact_bits=true owned=true' for x in positive]
 healthy=[s for s in actual if s.startswith('R80_PCD_LZF_HEALTHY ')]
 receipt['healthy']=exact_rows(healthy,hs,'healthy')
 dn=[s for s in actual if s.startswith('R80_PCD_LZF_DENY ')]
 require(len(actual)==len(healthy)+len(dn)==49,'no other legacy markers')
 got={}
 for row in dn:
  mm=re.fullmatch(r'R80_PCD_LZF_DENY case=([^ ]+) bytes=(\d+) wire_fnv=(\d+) error=(PCD .+)',row)
  require(mm is not None and mm[1] not in got,'unique format denial marker')
  got[mm[1]]=dict(bytes=int(mm[2]),wireFnv=int(mm[3]),message=mm[4])
 require(set(got)=={x['case'] for x in negative},'44 independent denial cases')
 for x in negative:
  n=x['case']; v=got[n]
  require(v['bytes']==x['bytes'] and v['wireFnv']==x['wireFnv'],f'{n} exact denied wire')
  if mode=='old':require(v['message']==cap_errors.get(n,old_error),f'{n} exact old denial')
  else:
   if n in cap_errors or n in schema_errors:require(v['message']==(cap_errors|schema_errors)[n],f'{n} retained schema denial')
   # A newly admitted encoding must not reject every fixture simply as an unsupported encoding.
   require(v['message']!=old_error,f'{n} compressed branch reached')
 receipt['denials']=got
 desired_rc=101 if mode=='old' else 0
 raw,err,desired=read_actual('desired-'+profile,desired_rc,0 if mode=='old' else 5,5 if mode=='old' else 0,2)
 actual=markers(raw,'80')
 if mode=='old':
  want=[f'R80_PCD_LZF_RED case={x["case"]} wire_fnv={x["wireFnv"]} error={old_error}' for x in positive]
  for x in positive:require(f'R80 PCD LZF required valid compressed input: {x["case"]}: {old_error}' in raw or f'R80 PCD LZF required valid compressed input: {x["case"]}: {old_error}' in err,f'{x["case"]} actual expected panic')
  desired['markers']=exact_rows(actual,want,'old intended five runtime failures')
 else:
  want=[f'R80_PCD_LZF_GREEN case={x["case"]} points={x["points"]} bytes={x["bytes"]} encoded={x["compressedBytes"]} decoded={x["decodedBytes"]} wire_fnv={x["wireFnv"]} stream_fnv={x["streamFnv"]} exact_bits=true owned=true' for x in positive]
  want += [f'R80_PCD_LZF_HEADER case={name} points=3 stream_fnv={positive[0]["streamFnv"]} exact_bits=true owned=true' for name in ['crlf','omitted-count-identity','header-cap-exact']]
  desired['markers']=exact_rows(actual,want,'corrected five valid and three header variants')
 retained={}
 for target,passed in [('legacy',1),('desired',2)]:
  rs,er,prior_receipt=read_actual('r78-'+target+'-'+profile,0,passed,0,0)
  old=prior['profiles'][profile][target];now=markers(rs,'78')
  prior_receipt['markers']=exact_rows(now,old,'actual R78 retained '+target)
  want_digest=prior['source']['markerDigest'][target+'Sha256']
  require(prior_receipt['markers']['sha256']==want_digest,'independent prior actual marker digest')
  retained[target]=prior_receipt
 profiles[profile]={'healthy':receipt,'desired':desired,'retainedR78':retained}
# Compare both profiles' actual native data independent of nondeterministic harness timings.
for k in ['healthy','denials']:
 require(profiles['debug']['healthy'][k]==profiles['release']['healthy'][k],'debug/release exact '+k)
require(profiles['debug']['desired']['markers']==profiles['release']['desired']['markers'],'debug/release exact desired')
official_exit=(E/'official.exit').read_bytes();official=(E/'official.stdout').read_bytes();official_err=(E/'official.stderr').read_bytes()
require(official_exit==b'0\n' and not official_err,'official actual exact return')
refs=[dict(officialRevision='188',case=x['case'],points=x['points'],wire=dict(bytes=x['bytes'],sha256=x['sha256']),attributes=x['referenceAttributes'],indexed=False) for x in positive if x['case']!='cap']
actual_refs=[json.loads(line) for line in official.decode('utf-8').splitlines()]
require(actual_refs==refs and len(refs)==4,'genuine r188 storage attributes all four exact (not malformed/renderer parity)')
result=dict(mode=mode,classification='intended_old_runtime_gap' if mode=='old' else 'no_gap_observed',profiles=profiles,official=dict(rows=actual_refs,stdout=M(official),stderr=M(official_err),exit=M(official_exit)),expected=M((K/'expected.json').read_bytes()),priorActual=M((K/'prior-r78.json').read_bytes()),retainedNativeTests=6,newHealthyTests=4,newDesiredExecutions=10,newDesiredFailures=10 if mode=='old' else 0,newDesiredPasses=0 if mode=='old' else 10,denials=88,officialRows=4,allExact=True)
args.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
print(result['classification'],json.dumps({'healthy':4,'desired':10,'retainedR78':6,'denials':88,'official':4},sort_keys=True))
