#!/usr/bin/env python3
"""Actual R88 CPU old-only red gate with independent full attachments."""
import importlib.util,hashlib,json,re,sys
from pathlib import Path
if not __debug__:raise RuntimeError('strict assertions required')
here=Path(__file__).resolve().parent;out=Path(sys.argv[1]).resolve()
H=lambda b:hashlib.sha256(b).hexdigest()
def strict(b):
 def uq(rows):
  d={}
  for k,v in rows:assert k not in d,k;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=uq,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
spec=importlib.util.spec_from_file_location('oracle',here/'oracle.py');o=importlib.util.module_from_spec(spec);spec.loader.exec_module(o)
frozen=strict((here/'expected.json').read_bytes());actual_oracle=o.expected();assert actual_oracle==frozen
prior=strict((here/'admitted-r87-primary.json').read_bytes());assert len(prior['raw'])==1296
assert prior['origin']['artifact']==18067671436 and prior['origin']['verified']['sha256']=='0e22875ad86f9a83a24a4c925dc1f8f1283cbc536c1896b20559df9d57e4e2c1'
def text(p):return p.read_text(encoding='utf-8')
def rc(p,r,want):
 assert (out/p/(r+'.exit')).read_bytes()==(str(want)+'\n').encode()
def lines(p,r,prefix):
 return [l for l in text(out/p/(r+'.stdout')).splitlines() if l.startswith(prefix)]
def healthy(p,r):
 rc(p,r,0);s=text(out/p/(r+'.stderr'));assert not re.search(r'(?m)^error(?:\[|:)',s)
 t=text(out/p/(r+'.stdout'));assert re.search(r'(?m)^test result: ok\. 1 passed; 0 failed;',t)
def api(p):
 rc(p,'api',101);s=text(out/p/'api.stderr')
 assert re.findall(r'(?m)^error\[([^\]]+)\]: (.+)$',s)==[('E0599','no method named `render_with_clearcoat_normal_maps` found for mutable reference `&mut SoftwareFramebuffer` in the current scope')]
 assert len(re.findall(r'(?m)^\s*--> crates/tria-render/tests/r88_clearcoat_normal_api\.rs:6:20\s*$',s))==1
 assert all(x.startswith('error: could not compile `tria-render`') for x in s.splitlines() if x.startswith('error:'))
 assert not re.search(r'(?m)^test result:',text(out/p/'api.stdout'))
assert (out/'fetch.exit').read_bytes()==b'0\n'
own={};retained={}
for p in ('debug','release'):
 api(p);healthy(p,'legacy');healthy(p,'r87-legacy');healthy(p,'r87-desired')
 expected=[]
 for w in (1,4):
  for c in o.CASES:
   expected.append(f'R88_COAT_NORMAL_LEGACY case=legacy-{c} workers={w} attachments=exact')
   if c in o.BAKED:expected.append(f'R88_COAT_NORMAL_LEGACY case=legacy-baked-{c} workers={w} attachments=exact')
  expected.append(f'R88_COAT_NORMAL_LEGACY case=legacy-invalid-camera workers={w} attachments=exact')
 expected.append('R88_COAT_NORMAL_LEGACY_TERMINAL cases=30 baked=22 images=106 raw_buffers=212 constructors=4 uv=2 tangent=2')
 assert len(expected)==107 and lines(p,'legacy','R88_COAT_NORMAL_')==expected
 result=o.check_profile(out/p/'clearcoat','old');assert result['completeRaw']==212
 own.update({p+'/clearcoat/'+n:h for n,h in result['rawSha256'].items()})
 for new_role,old_role in (('r87-legacy','legacy'),('r87-desired','desired')):
  assert lines(p,new_role,'R87_ANISOTROPY_')==prior['markers'][p+'/'+old_role]
 d=out/p/'anisotropy';files={p+'/anisotropy/'+f.name for f in d.iterdir() if f.is_file() and not f.is_symlink()}
 wanted={n for n in prior['raw'] if n.startswith(p+'/anisotropy/')}
 assert files==wanted and len(files)==648 and len(list(d.iterdir()))==648
 for n in sorted(files):
  b=(out/n).read_bytes();pin=prior['raw'][n];assert len(b)==pin['bytes']==16384 and H(b)==pin['sha256'],n;retained[n]=H(b)
assert len(own)==424 and len(retained)==1296
allactual={f.relative_to(out).as_posix() for f in out.rglob('*') if f.is_file() and f.suffix in ('.rgba','.depth')}
assert allactual==set(own)|set(retained)
assert {n.removeprefix('debug/'):h for n,h in own.items() if n.startswith('debug/')}=={n.removeprefix('release/'):h for n,h in own.items() if n.startswith('release/')}
print(json.dumps({'schema':'tria-r88-clearcoat-normal-old-actual-v1','phase':'old','soleMissingApiBoth':True,'allHealthyRuntimePassed':True,'allAnalyticAndBakedRawExact':True,'allWorkerProfilesExact':True,'rawOwn':424,'rawRetainedR87':1296,'rawTotal':1720,'ownRawSha256':dict(sorted(own.items())),'retainedR87Sha256':dict(sorted(retained.items())),'priorActualOrigin':prior['origin']},sort_keys=True,indent=2))
