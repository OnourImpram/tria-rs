#!/usr/bin/env python3
"""Verify the actual corrected native anisotropy source before compiler use."""
import hashlib,json,os,re,subprocess
from pathlib import Path
if not __debug__: raise RuntimeError("strict assertions required")
here=Path(__file__).resolve().parent
root=Path.cwd().resolve()
H=lambda b:hashlib.sha256(b).hexdigest()
R=lambda b:dict(bytes=len(b),sha256=H(b))
G=lambda *a:subprocess.check_output(['git','-C',str(root),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
BASE='92d12cbbfe4c77533b3a1467ae7dcac908418f69'
BASE_TREE='713be7e1139f384a3cbd9c2cfbd5a901301d721b'
CAN='29de6b10a490806515af308d08c1f45a199c6707'
CAN_TREE='b8ec40f58e573b6f1b6355322b6727271290923e'
PRODUCT_PATHS={
 'crates/tria-geometry/src/mesh.rs':'M',
 'crates/tria-render/src/anisotropy_map.rs':'A',
 'crates/tria-render/src/lib.rs':'M',
 'crates/tria-render/src/raster.rs':'M',
}
def strict(b):
 def pairs(v):
  d={}
  for k,x in v:assert k not in d,k;d[k]=x
  return d
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
def paths(ref):
 ns=G('ls-tree','-r','--name-only','-z',ref).decode().rstrip('\0').split('\0')
 assert len(ns)==len(set(ns))
 prefixes=tuple(f'crates/tria-{n}/' for n in ('render','geometry','math','scene','camera'))
 return sorted(n for n in ns if n.startswith(prefixes) or n in ('Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml') or n.startswith('.cargo/') or ((n.startswith('apps/') or n.startswith('crates/')) and n.endswith('/Cargo.toml')))
def tree(c):return G('rev-parse',c+'^{tree}').decode().strip()
def parents(c):return G('show','-s','--format=%P',c).decode().strip().split()
def manifest(b):
 d={}
 for line in b.decode().splitlines():
  m=re.fullmatch(r'([a-f0-9]{64})  (.+)',line)
  assert m and m[2] not in d,line
  d[m[2]]=m[1]
 assert list(d)==sorted(d)
 return d
def direct(c,n):return G('show',c+':'+n)
def verify():
 raw=(here/'binding.json').read_bytes();b=strict(raw)
 assert b['schema']=='tria-r87-native-anisotropy-corrected-source-binding-v1'
 p=b['preformat'];n=b['normalized'];head,ht=G('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
 assert all(re.fullmatch('[a-f0-9]{40}',v) for v in (head,ht,p['commit'],p['tree'],n['commit'],n['tree']))
 assert os.environ.get('GITHUB_SHA',head)==head and parents(head)==[n['commit']]
 assert b['acceptedMain']==BASE and b['acceptedTree']==BASE_TREE and b['canonical']==CAN and b['canonicalTree']==CAN_TREE
 assert tree(BASE)==BASE_TREE and tree(CAN)==CAN_TREE and parents(CAN)==[BASE]
 assert tree(p['commit'])==p['tree'] and parents(p['commit'])==[CAN]
 assert tree(n['commit'])==n['tree'] and parents(n['commit'])==[p['commit']]
 assert not G('status','--porcelain','--untracked-files=no')
 old=manifest((here/'canonical-native-source.sha256').read_bytes())
 assert R((here/'canonical-binding.json').read_bytes())==b['canonicalBinding'] and H((here/'canonical-binding.json').read_bytes())=='b47a1053c44e0614cf887150200ab84f22af1afb483cf9332c08b8e4cd72dc66'
 assert H((here/'canonical-native-source.sha256').read_bytes())=='0ff51c4121ac6169f059ca380cf874170a4fd85945249f723c844e05bd177baf'
 assert H((here/'canonical-native-source-paths.txt').read_bytes())=='9b07567a6e00beb943038a767a06468f38677c955b4fe1669ee20846992d8c92'
 assert list(old)==paths(CAN)==(here/'canonical-native-source-paths.txt').read_text().splitlines() and len(old)==327
 pre=paths(p['commit']);now=paths(n['commit'])
 assert now==pre==paths(head) and len(now)==328 and set(now)==set(old)|{'crates/tria-render/src/anisotropy_map.rs'}
 assert b['sourceCount']==328 and b['canonicalSourceCount']==327
 for k,v in old.items():assert H(direct(CAN,k))==v,k
 changed={}
 for k in now:
  if k not in old:changed[k]='A'
  elif direct(p['commit'],k)!=direct(CAN,k):changed[k]='M'
 assert changed==PRODUCT_PATHS
 assert set(b['preformatProductPins'])==set(PRODUCT_PATHS)
 for k,v in b['preformatProductPins'].items():
  a=direct(p['commit'],k)
  assert R(a)=={j:v[j] for j in ('bytes','sha256')} and G('rev-parse',p['commit']+':'+k).decode().strip()==v['blob'],k
 source=(here/'source.sha256').read_bytes();rows=manifest(source)
 assert H(source)==b['sourceSha256'] and list(rows)==now
 assert (here/'source-paths.txt').read_text().splitlines()==now and H((here/'source-paths.txt').read_bytes())==b['sourcePathsSha256']
 fmt={}
 for k,v in rows.items():
  a=direct(p['commit'],k);c=direct(n['commit'],k)
  assert c==direct(head,k)==(root/k).read_bytes() and H(c)==v,k
  if a!=c:
   assert k.endswith('.rs')
   fmt[k]={'before':R(a),'after':R(c)}
 assert fmt==b['formatScopeChanges']
 # Every formatter-changed projected source path is tied to the exact actual
 # admitted formatter before/after pin set when the helper was bound.
 assert all(b['formatter']['scope'][k]==v for k,v in fmt.items())
 for k,v in b['frozenFixtureFiles'].items():
  a=direct(CAN,k);assert a==direct(p['commit'],k) and R(a)=={i:v[i] for i in ('bytes','sha256')} and G('rev-parse',CAN+':'+k).decode().strip()==v['blob'],k
  if a!=direct(n['commit'],k):assert k in fmt
 actual=(here/'admitted-old-raw.json').read_bytes();o=strict((here/'admitted-old-origin.json').read_bytes());j=strict(actual)
 assert R(actual)==o['verifier']==b['admittedOldVerifier']=={'bytes':245722,'sha256':'947ac635ec0357cd34cdfb154cd4f04df09a1e0c9ead96dc688710501ab422bb'}
 assert R((here/'admitted-old-origin.json').read_bytes())==b['admittedOldOrigin']
 assert (o['run'],o['job'],o['artifact'])==(52329903512,161846334216,18063333263)
 assert o['proof']=='758ad1982d4414b66e5e156eab6db813b94ee16b' and o['proofTree']=='0368508b17db6e0537765396910b6ae8c8bab54b'
 assert (j['rawOwn'],j['rawRetained'],j['rawTotal'],j['phase'])==(440,1592,2032,'old') and j['soleMissingApiBoth'] is True and j['allRgbaExact'] is True and j['allDepthAnalytic'] is True and j['allWorkerProfilesExact'] is True
 assert len(j['oldRawSha256'])==440 and len(j['retainedR86Sha256'])==1592 and j['newRawSha256']=={}
 for key,out in [('oldRawSha256','oldOwnMapSha256'),('retainedR86Sha256','retainedMapSha256')]:
  assert H(json.dumps(j[key],sort_keys=True,separators=(',',':')).encode())==o[out]
 prior=(here/'admitted-r86-raw.json').read_bytes();assert R(prior)==b['admittedR86Verifier'] and H(prior)=='c1e33fd612aabc05a5b5300b0806846391401ab525ea3efd52d3fc0671df5159'
 prior=strict(prior);expected={k.replace('/sheen/','/r86/',1):v for k,v in prior['rawSha256'].items() if '/sheen/' in k};assert expected==j['retainedR86Sha256'] and len(expected)==1592
 # Original frozen old owner helper files are byte-identical, except only
 # the new corrected outer runner/source wrapper and normalized binding.
 oldpins=manifest((here/'old-helper-pins.sha256').read_bytes())
 assert H((here/'old-helper-pins.sha256').read_bytes())=='61e7844b59b79e6777b7f131d0231be5cab5edad0f666789eb2f1bce09b7d089'
 for k in ('admitted-r86-origin.json','admitted-r86-raw.json','analytic.py','denials.json','official-r188-source-replay.b64','official-r188-source.json','pure-analytic.json','pure-guard.json','run.sh','verify-official.py','verify.py'):
  assert H((here/k).read_bytes())==oldpins['scripts/r87-anisotropy-map-old/'+k],k
 print(head);print(ht);print(n['commit']);print(n['tree']);print(CAN);print(CAN_TREE)
 print(f'R87_CORRECTED_SOURCE_CHECK_PASS closure={len(now)} canonical={len(old)} product={len(changed)} formatted={len(fmt)} prior_raw=2032')
if __name__=='__main__':verify()
