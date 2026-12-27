#!/usr/bin/env python3
"""Exact actual old versus corrected R80 native+reference guard comparison."""
from pathlib import Path
import argparse,hashlib,json,re
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
p=argparse.ArgumentParser();p.add_argument('--helper',type=Path,required=True);p.add_argument('--current',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
K=a.helper;meta=json.loads((K/'old-actual.json').read_bytes())
oldb=(K/'old-guard.json').read_bytes()
assert M(oldb)==meta['guard']==dict(bytes=39354,sha256='b4c6970c8a4274548f75a1e2fd271a1980439f2658e0652cc7ef3e95bed05673')
assert meta['run']==52103142136 and meta['job']==161108681610 and meta['artifact']==17973996326 and meta['canonical']=='945b3df848d97765d74be01420bf1ff7710e8a65'
curb=a.current.read_bytes();old=json.loads(oldb);cur=json.loads(curb);expected=json.loads((K/'expected.json').read_bytes())
assert old['classification']=='intended_old_runtime_gap' and old['mode']=='old' and old['allExact'] and old['newDesiredFailures']==10 and old['newDesiredPasses']==0
assert cur['classification']=='no_gap_observed' and cur['mode']=='corrected' and cur['allExact'] and cur['newDesiredFailures']==0 and cur['newDesiredPasses']==10
for x in (old,cur):
 assert x['newHealthyTests']==4 and x['newDesiredExecutions']==10 and x['retainedNativeTests']==6 and x['denials']==88 and x['officialRows']==4
 assert x['expected']==M((K/'expected.json').read_bytes()) and x['priorActual']==M((K/'prior-r78.json').read_bytes())
assert old['official']==cur['official']
old_error='PCD only ascii and uncompressed binary DATA are supported'
cases={x['case']:x for x in expected['positive']};assert len(cases)==5
rows={}
for profile in ('debug','release'):
 o=old['profiles'][profile];n=cur['profiles'][profile]
 assert o['healthy']['healthy']==n['healthy']['healthy'] and o['healthy']['rc']==n['healthy']['rc']==0
 assert o['healthy']['passed']==n['healthy']['passed']==2
 retained={}
 for k in ('legacy','desired'):
  a0=o['retainedR78'][k];a1=n['retainedR78'][k]
  assert a0['rc']==a1['rc']==0 and a0['passed']==a1['passed'] and a0['markers']==a1['markers']
  retained[k]=a1['markers']
 denials={}
 assert set(o['healthy']['denials'])==set(n['healthy']['denials'])=={x['case'] for x in expected['negative']} and len(o['healthy']['denials'])==44
 for k,v in sorted(o['healthy']['denials'].items()):
  w=n['healthy']['denials'][k]
  assert (v['bytes'],v['wireFnv'])==(w['bytes'],w['wireFnv'])
  denials[k]=dict(bytes=w['bytes'],wireFnv=w['wireFnv'],oldError=v['message'],correctedError=w['message'])
 assert o['desired']['rc']==101 and n['desired']['rc']==0 and o['desired']['failed']==5 and n['desired']['passed']==5 and n['desired']['failed']==0
 red=o['desired']['markers']['rows'];green=n['desired']['markers']['rows'];assert len(red)==5 and len(green)==8
 changes={}
 for k,x in sorted(cases.items()):
  redrow=f'R80_PCD_LZF_RED case={k} wire_fnv={x["wireFnv"]} error={old_error}'
  greenrow=f'R80_PCD_LZF_GREEN case={k} points={x["points"]} bytes={x["bytes"]} encoded={x["compressedBytes"]} decoded={x["decodedBytes"]} wire_fnv={x["wireFnv"]} stream_fnv={x["streamFnv"]} exact_bits=true owned=true'
  assert red.count(redrow)==green.count(greenrow)==1
  changes[k]=dict(old=redrow,corrected=greenrow)
 headers=sorted(r for r in green if r.startswith('R80_PCD_LZF_HEADER '))
 assert len(headers)==3
 rows[profile]=dict(healthyExact=n['healthy']['healthy'],retainedR78Exact=retained,deniedWireExact=denials,gapCorrected=changes,correctedHeaderVariants=headers)
assert rows['debug']==rows['release']
result=dict(allExact=True,classification='no_gap_observed',oldActual=meta,oldGuard=M(oldb),correctedGuard=M(curb),profiles=rows,oldRuntimeRed=10,correctedValid=10,healthyControlsExact=10,malformedWireControlsExact=88,retainedR78MarkerRowsExact=100,officialRowsExact=4,official=cur['official'],scope='Old valid compressed native calls genuinely rejected; corrected same exact bytes accepted with full ordered bits+ownership, malformed controls and retained R78/Genuine r188 stored attributes unchanged. No broader PCD/Web/renderer claim.')
a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print('R80_PCD_LZF_OLD_NEW allExact=true oldRed=10 newGreen=10 denials=88 retainedR78Markers=100 official=4')
