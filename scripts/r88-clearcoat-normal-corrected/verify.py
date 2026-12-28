#!/usr/bin/env python3
"""Actual R88 corrected CPU proof with complete old/new and R87 raw joins."""
import base64,importlib.util,hashlib,json,re,sys,zlib
from pathlib import Path
if not __debug__:raise RuntimeError('strict assertions required')
here=Path(__file__).resolve().parent;out=Path(sys.argv[1]).resolve()
H=lambda b:hashlib.sha256(b).hexdigest()
def rec(b):return dict(bytes=len(b),sha256=H(b))
def strict(b):
 def uq(rows):
  d={}
  for k,v in rows:assert k not in d,k;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=uq,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
spec=importlib.util.spec_from_file_location('oracle',here/'oracle.py');o=importlib.util.module_from_spec(spec);spec.loader.exec_module(o)
frozen=strict((here/'expected.json').read_bytes());assert o.expected()==frozen
prior=strict((here/'admitted-r87-primary.json').read_bytes());assert len(prior['raw'])==1296
assert prior['origin']['artifact']==18067671436 and prior['origin']['verified']['sha256']=='0e22875ad86f9a83a24a4c925dc1f8f1283cbc536c1896b20559df9d57e4e2c1'
oldorigin=strict((here/'admitted-r88-old-origin.json').read_bytes())
assert oldorigin['run']==52366770775 and oldorigin['job']==161972598966 and oldorigin['artifact']==18080191676 and oldorigin['original']==dict(bytes=479979,sha256='d2286ca2cbd21a5e9e31377fae9d856fa3df12eb50619534cc9501bf7e751619') and oldorigin['originalRunnerExit']==oldorigin['originalGuardExit']==1 and oldorigin['supplementalOwnerParserExit']==0
rawsupp=zlib.decompress(base64.b64decode((here/'admitted-r88-old-supplement.b64').read_text().strip(),validate=True))
assert rec(rawsupp)==oldorigin['independentSupplementalReceipt']==dict(bytes=210705,sha256='e12c86310ebd524ed9a21b8d7c1de236db7d706c9432d609d889ed376c8ef8d9')
old=strict(rawsupp)
assert old['schema']=='tria-r88-clearcoat-normal-old-actual-v1' and old['phase']=='old' and all(old[k] for k in ('soleMissingApiBoth','allHealthyRuntimePassed','allAnalyticAndBakedRawExact','allWorkerProfilesExact')) and (old['rawOwn'],old['rawRetainedR87'],old['rawTotal'])==(424,1296,1720)
assert old['priorActualOrigin']==prior['origin'] and old['retainedR87Sha256']=={n:p['sha256']for n,p in prior['raw'].items()}
def text(p):return p.read_text(encoding='utf-8')
def rc(p,r,want):
 assert (out/p/(r+'.exit')).read_bytes()==(str(want)+'\n').encode()
def lines(p,r,prefix):
 # Exact independently admitted old parser rule: first libtest --nocapture
 # marker may share only its named test header, never a generic prefix.
 test={('legacy','R88_COAT_NORMAL_'):'r88_legacy_clearcoat_scalar_and_baked_controls',
       ('desired','R88_COAT_NORMAL_'):'r88_desired_clearcoat_normal_maps_and_atomic_admission',
       ('r87-legacy','R87_ANISOTROPY_'):'r87_legacy_anisotropy_scalar_and_baked_controls',
       ('r87-desired','R87_ANISOTROPY_'):'r87_desired_anisotropy_maps_and_atomic_admission'}[r,prefix]
 header='test '+test+' ... '
 rows=[];joined=0
 for l in text(out/p/(r+'.stdout')).splitlines():
  if l.startswith(header+prefix):
   assert not rows and joined==0
   rows.append(l[len(header):]);joined+=1
  elif l.startswith(prefix):
   rows.append(l)
  else:
   assert prefix not in l
 assert joined==1
 return rows
def healthy(p,r):
 rc(p,r,0);s=text(out/p/(r+'.stderr'));assert not re.search(r'(?m)^error(?:\[|:)',s)
 t=text(out/p/(r+'.stdout'));assert len(re.findall(r'(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored;',t))==1
 assert not re.search(r'(?m)^test result: FAILED|^thread .*panicked',t+s)
def api(p):
 rc(p,'api',0);s=text(out/p/'api.stderr')
 assert not re.search(r'(?m)^error(?:\[|:)',s)
 assert 'r88_clearcoat_normal_api' in s
 assert not re.search(r'(?m)^test result:',text(out/p/'api.stdout'))
assert (out/'fetch.exit').read_bytes()==b'0\n'
own={};retained={};allmarks={}
for p in ('debug','release'):
 api(p)
 for r in ('legacy','desired','r87-legacy','r87-desired'):healthy(p,r)
 expected=[]
 for w in (1,4):
  for c in o.CASES:
   expected.append(f'R88_COAT_NORMAL_LEGACY case=legacy-{c} workers={w} attachments=exact')
   if c in o.BAKED:expected.append(f'R88_COAT_NORMAL_LEGACY case=legacy-baked-{c} workers={w} attachments=exact')
  expected.append(f'R88_COAT_NORMAL_LEGACY case=legacy-invalid-camera workers={w} attachments=exact')
 expected.append('R88_COAT_NORMAL_LEGACY_TERMINAL cases=30 baked=22 images=106 raw_buffers=212 constructors=4 uv=2 tangent=2')
 assert len(expected)==107 and lines(p,'legacy','R88_COAT_NORMAL_')==expected
 desired=[]
 for w in (1,4):
  for c in o.CASES:
   desired.append(f'R88_COAT_NORMAL_DESIRED case=desired-{c} workers={w} attachments=exact')
  for c in ('desired-empty','desired-empty-ordinary-profile','desired-worker-clamp','desired-alternating-prior-anisotropy'):
   desired.append(f'R88_COAT_NORMAL_DESIRED case={c} workers={w} attachments=exact')
  for c in o.DENIALS:
   desired.append(f'R88_COAT_NORMAL_DESIRED case={c} workers={w} attachments=exact')
   desired.append(f'R88_COAT_NORMAL_DENIAL case={c} workers={w} typed=exact atomic=exact')
 desired.append('R88_COAT_NORMAL_DESIRED_TERMINAL cases=30 baked=22 positives=34 denials=85')
 assert len(desired)==409 and lines(p,'desired','R88_COAT_NORMAL_')==desired
 allmarks[p]=dict(legacy=expected,desired=desired)
 result=o.check_profile(out/p/'clearcoat','corrected');assert result['completeRaw']==688
 own.update({p+'/clearcoat/'+n:h for n,h in result['rawSha256'].items()})
 for new_role,old_role in (('r87-legacy','legacy'),('r87-desired','desired')):
  assert lines(p,new_role,'R87_ANISOTROPY_')==prior['markers'][p+'/'+old_role]
 d=out/p/'anisotropy';files={p+'/anisotropy/'+f.name for f in d.iterdir() if f.is_file() and not f.is_symlink()}
 wanted={n for n in prior['raw'] if n.startswith(p+'/anisotropy/')}
 assert files==wanted and len(files)==648 and len(list(d.iterdir()))==648
 for n in sorted(files):
  b=(out/n).read_bytes();pin=prior['raw'][n];assert len(b)==pin['bytes']==16384 and H(b)==pin['sha256'],n;retained[n]=H(b)
assert len(own)==1376 and len(retained)==1296
literal={n:h for n,h in own.items() if n in old['ownRawSha256']}
assert literal==old['ownRawSha256'] and len(literal)==424 and len(set(own)-set(literal))==952
assert {n.removeprefix('debug/'):h for n,h in own.items() if n.startswith('debug/')}=={n.removeprefix('release/'):h for n,h in own.items() if n.startswith('release/')}
allactual={f.relative_to(out).as_posix() for f in out.rglob('*') if f.is_file() and f.suffix in ('.rgba','.depth')}
assert allactual==set(own)|set(retained)
assert not (out/'verify.stderr').read_bytes() if (out/'verify.stderr').exists() else True
print(json.dumps({'schema':'tria-r88-clearcoat-normal-corrected-actual-v1','phase':'corrected','apiCompilesBoth':True,'allHealthyRuntimePassed':True,'allAnalyticAndBakedRawExact':True,'allWorkerProfilesExact':True,'rawOwn':1376,'rawLiteralOld':424,'rawDesiredOnly':952,'rawRetainedR87':1296,'rawTotal':2672,'typedDenialsActual':340,'oldOriginalProviderFailurePreserved':True,'oldSupplementalParserPureReplayOnly':True,'oldActualOrigin':oldorigin,'priorActualOrigin':prior['origin'],'ownRawSha256':dict(sorted(own.items())),'retainedR87Sha256':dict(sorted(retained.items())),'actualMarkerCounts':{p:{r:len(a)for r,a in b.items()}for p,b in allmarks.items()}},sort_keys=True,indent=2))
