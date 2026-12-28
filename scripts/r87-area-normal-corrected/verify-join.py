#!/usr/bin/env python3
"""Join independently admitted old native raw and new actual corrected native raw."""
import collections,hashlib,json,pathlib,re,sys
import importlib.util
assert __debug__
D=pathlib.Path(__file__).resolve().parent
H=lambda b:hashlib.sha256(b).hexdigest()
R=lambda b:{'bytes':len(b),'sha256':H(b)}
def strict(raw):
 def pairs(xs):
  d={}
  for k,v in xs:assert k not in d;d[k]=v
  return d
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
spec=importlib.util.spec_from_file_location('r87_strict_raw',D/'verify-raw.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
E=strict((D/'expected.json').read_bytes())
OLD=strict((D/'admitted-old.json').read_bytes())
def raw_files(root):
 assert root.is_dir()
 assert all(x.is_file() and not x.is_symlink() for x in root.iterdir())
 files={x.name:R(x.read_bytes()) for x in root.iterdir()}
 assert len(files)==53 and strict((root/'manifest.json').read_bytes())=={k:v for k,v in files.items() if k!='manifest.json'}
 assert (root/'guard.exit').read_bytes()==(root/'official.exit').read_bytes()==b'0\n' and not (root/'official.stderr').read_bytes()
 return files
def replay(root,phase):
 files=raw_files(root);v=mod.verify(root,E,phase)
 assert (root/'guard.log').read_bytes()==(json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
 return files,v
def verify_old(root):
 files,v=replay(root,'old');assert files==OLD['all53Members'] and OLD['terminal']=='success'
 s=strict((root/'source.json').read_bytes());assert s['helper']['commit']=='758ad1982d4414b66e5e156eab6db813b94ee16b' and s['helper']['tree']=='0368508b17db6e0537765396910b6ae8c8bab54b'
 assert s['canonical']['commit']=='29de6b10a490806515af308d08c1f45a199c6707'
 assert s['base']['commit']=='92d12cbbfe4c77533b3a1467ae7dcac908418f69'
 return dict(classification='R87_admitted_prior_actual_replay',prior=OLD,oldGuard=v,memberPins=files)
def difference(a,b):
 assert len(a)==len(b)
 return [(i,x,y) for i,(x,y) in enumerate(zip(a,b,strict=True)) if x!=y]
def verify_join(old,current):
 old_v=verify_old(old);nowfiles,v=replay(current,'corrected')
 assert (old/'official-source.json').read_bytes()==(current/'official-source.json').read_bytes()
 assert (old/'official.json').read_bytes()==(current/'official.json').read_bytes()
 now_source=strict((current/'source.json').read_bytes());B=strict((D/'binding.json').read_bytes());assert now_source['classification']=='R87_exact_corrected_source_only'
 assert all(now_source[k]==B[k] for k in ('base','canonical','oldHelper','preformat','normalized','normalizedProjection','normalizedPins','formatter'))
 assert now_source['binding']==R((D/'binding.json').read_bytes())
 expected={};red_cases={n for n,c in E['cases'].items() if c['red']};assert len(red_cases)==5
 for name,c in E['cases'].items():
  for mode,a in c['expected_old'].items():
   b=c['expected_corrected'][mode];delta=difference(a,b)
   if name in red_cases and mode in ('constructor','recomputed'):
    assert delta and all(i in range(5+a[4]+3,5+a[4]+6) for i,_,_ in delta);expected[(name,mode)]=delta
   else:assert not delta
 assert len(expected)==10
 profiles={}
 for profile in ('debug','release'):
  ro={};rn={};co={};cn={};do={};dn={}
  for test in E['tests']:
   for dest,rows in [( (ro,co,do),mod.records(mod.runlog(old,profile,test)[0])),((rn,cn,dn),mod.records(mod.runlog(current,profile,test)[0]))]:
    for d,r in zip(dest,rows,strict=True):
     assert not (d.keys()&r.keys());d.update(r)
  assert ro.keys()==rn.keys() and len(ro)==67 and co.keys()==cn.keys() and len(co)==12 and do==dn and len(do)==9
  actual={k:difference(a,rn[k]) for k,a in ro.items() if a!=rn[k]};assert actual==expected
  assert {k for k,a in co.items() if a!=cn[k]}==red_cases
  r60={}
  for target in mod.RETAINED:
   def markers(root):
    t=mod.runlog(root,profile,target)[0]
    return [line[line.index('R60_'):] for line in t.splitlines() if 'R60_' in line]
   a,b=markers(old),markers(current);assert collections.Counter(a)==collections.Counter(b);r60[target]=len(a)
  assert sum(r60.values())==23
  profiles[profile]=dict(rawRecords=67,centerRows=12,typedDenials=9,changedRows=[{'case':k[0],'mode':k[1],'words':x} for k,x in sorted(actual.items())],changedWords=sum(map(len,actual.values())),unchangedRaw=57,unchangedCenters=7,retainedMarkers=r60)
  # Compare each profile's complete current logical raw semantics, not timing output.
  if profile=='debug':first=(rn,cn,dn)
  else:assert first==(rn,cn,dn)
 return dict(classification='R87_corrected_actual_joined_raw_scope',oldActual=old_v,correctedGuard=v,correctedFiles=nowfiles,correctedSource=now_source,profiles=profiles,officialReferenceRows=8,officialRawDirectEqual=True,officialSourceDirectEqual=True,rawProfilesDirectEqual=True)
if __name__=='__main__':
 if len(sys.argv)==3 and sys.argv[1]=='--old-only':out=verify_old(pathlib.Path(sys.argv[2]))
 else:
  assert len(sys.argv)==3;out=verify_join(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
 print(json.dumps(out,sort_keys=True,indent=2))
