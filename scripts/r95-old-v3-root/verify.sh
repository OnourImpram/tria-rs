#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
cd "$(git rev-parse --show-toplevel)"
: "${GITHUB_SHA:?missing exact helper commit}"
: "${TRIA_R95_OLD_V3_HELPER_MAP_SHA:?missing helper manifest pin}"
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ && "$TRIA_R95_OLD_V3_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
p=scripts/r95-old-v3-root
printf '%s  %s\n' "$TRIA_R95_OLD_V3_HELPER_MAP_SHA" "$p/helper-pins.sha256" | sha256sum --strict -c -
sha256sum --strict -c "$p/helper-pins.sha256"
python3 -B - <<'PY'
from pathlib import Path
import hashlib,json,os,re,subprocess
root=Path.cwd(); p=Path('scripts/r95-old-v3-root'); head=os.environ['GITHUB_SHA']
base='0731e1a952ef822f22d5fb06f9b22034133d00d1'; bt='fba0c244d55cec7f75e333a726ad1a1f27dfd27b'
v1='e0ac98b310f71cc1a9965a564c9c57d208a52043'; v1t='fbc1d1b15370dd1ee43030f994654a14009f5b40'
h1='13d5c0e9ad16fde2a9d873ceeb3236c366701212'; h1t='6079cd90dd5b9ccda58c9077bca73fd6e39859f9'
v2='7d15aded588f780d98c9562ab13826fd7a444203'; v2t='c26c92f4cf0bc4837676e65caf8d18ca364766fb'
h2='daa1a12d56d78009c2781d1594fbd1bf81953bc1'; h2t='da9176d35a59c3f445711509f03bcc579fc4bc6a'
canon='d1d0e15deef285e73ecb1634e075e166db0b77f2'; ct='b51b12e7bb92079ed8352d8c01a7ec896a3c7f57'
def need(x,m):
 if not x:raise AssertionError(m)
def g(*a):return subprocess.check_output(['git',*a])
def sha(b):return hashlib.sha256(b).hexdigest()
def rawhash(typ,b):return hashlib.sha1(typ.encode()+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()
def ident(c,t,parents):
 b=g('cat-file','commit',c); hs=b.split(b'\n\n',1)[0].splitlines();need(rawhash('commit',b)==c and hs[0]==b'tree '+t.encode(),'commit tree '+c);need([x[7:].decode()for x in hs if x.startswith(b'parent ')]==parents,'sole/ordered parent '+c)
def diff(a,b):
 d={}
 for l in g('diff','--name-status','--no-renames',a,b).decode().splitlines():
  s,n=l.split('\t');need(n not in d and s in ('A','M'),'safe delta '+l);d[n]=s
 return d
def read(n):
 f=root/n;need(f.is_file() and not f.is_symlink() and f.resolve()==f,'safe file '+n);return f.read_bytes()
def pin(q,b,n):need(len(b)==q['bytes'] and sha(b)==q['sha256'] and rawhash('blob',b)==q['blob'],'frozen exact '+n)
ident(base,bt,['3b525c95b7b272b73f0997abf4ec4d05ad6b2012','91f0577899ab085e36129fde8802df24066a8734']);ident(v1,v1t,[base]);ident(h1,h1t,[v1]);ident(v2,v2t,[v1]);ident(h2,h2t,[v2]);ident(canon,ct,[v2]);ident(head,g('rev-parse','HEAD^{tree}').decode().strip(),[canon])
need(not g('status','--porcelain','--untracked-files=all'),'exact clean helper')
data=g('show',h1+':scripts/r95-old-root/canonical-path-map.json');need(sha(data)=='5231525bfa3859be008b6e4f5abebeb0c23a119f05357d365f5c5c3597de47ab','original canonical inventory')
orig=json.loads(data);need(diff(base,v1)=={n:q['status']for n,q in orig.items()} and len(orig)==32,'32 original frozen fixtures')
v2data=g('show',h2+':scripts/r95-old-v2-root/canonical-v2-map.json');need(sha(v2data)=='c81338042594d14777452e130371ff0edcb782ed88a70448f1b8727b5e11cf45','exact V2 reviewed map');r2=json.loads(v2data)
v3data=read(str(p/'canonical-v3-map.json'));need(sha(v3data)=='b229950b0ee2c0242af7a909903f3f05a3a39e7d2254abc7033dbce66158e160','exact V3 reviewed map');r3=json.loads(v3data)
browser='scripts/r95-studio-imported-transform/browser.cjs'; guard='scripts/r95-studio-imported-transform/verify-imported-transform.py'; native='apps/studio/src/r95_restore_imported_transform_tests.rs'
need(r2['parentCanonical']==v1 and r2['parentTree']==v1t and diff(v1,v2)=={browser:'M',guard:'M'} and set(r2['files'])=={browser,guard},'exact V2 metadata rename test delta')
need(r3['parentCanonical']==v2 and r3['parentTree']==v2t and diff(v2,canon)=={native:'M',guard:'M'} and set(r3['files'])=={native,guard} and r3['changedStaticTargetMaterialPath']==['materials',0,'doubleSided'] and r3['old'] is True and r3['new'] is False,'exact V3 material eligibility test delta')
for n,q in orig.items():
 b=g('show',v1+':'+n);a=g('show',v2+':'+n);c=g('show',canon+':'+n);pin(q,b,n)
 for older,newer,r in ((b,a,r2),(a,c,r3)):
  if n in r['files']:pin(r['files'][n]['before'],older,n+' before');pin(r['files'][n]['after'],newer,n+' after')
  else:need(older==newer,'unchanged old fixture '+n)
 need(c==read(n) and g('ls-tree',canon,'--',n).decode().split()[0]==q['mode'],'current frozen fixture '+n)
oldh1=g('show',h1+':scripts/r95-old-root/helper-pins.sha256');oldh2=g('show',h2+':scripts/r95-old-v2-root/helper-pins.sha256')
need(sha(oldh1)=='53b0d6fa2ef35a50732e38abeab818a31dfa42ed6099046995ddffb480b383c6' and sha(oldh2)=='71afe7de11a28dbe7ae9f0c6ceecbf52f81ef1e9e6720376286274c6e6bb82d7','exact original public helper manifests')
prior=json.loads(g('show',h2+':scripts/r95-old-v2-root/v1-scoped-admission.json'));need(prior['originalRun']==52577234163 and prior['originalProviderSuccess']==6 and prior['originalProviderFailure']==2,'V1 actual overall failure preserved')
manifest={}
for l in read(str(p/'helper-pins.sha256')).decode().splitlines():
 h,n=l.split('  ',1);need(re.fullmatch('[0-9a-f]{64}',h) and n.startswith('scripts/') and n not in manifest and '..' not in Path(n).parts,'safe unique helper manifest');manifest[n]=h
for n,h in manifest.items():
 b=read(n);need(sha(b)==h and b==g('show',head+':'+n),'exact helper '+n)
helper=diff(canon,head);expected={n:'A'for n in manifest};expected[str(p/'helper-pins.sha256')]='A';expected['.github/workflows/ci.yml']='M';need(helper==expected,'exact helper-only additions and workflow')
need(all(str(p/n)in manifest for n in ('verify.sh','canonical-v3-map.json','v2-scoped-admission.json')),'root guard and reviewed V3 test map and original evidence')
a=json.loads(read(str(p/'v2-scoped-admission.json')))
need(a['originalV2Run']==52580461044 and a['originalV2Helper']==h2 and a['originalV2Canonical']==v2 and a['originalV2ProviderSuccess']==1 and a['originalV2ProviderFailure']==1 and a['v3Canonical']==canon and a['targetedJobs']==['r95-studio-old-v3'],'V2 failed overall and only new Studio affected proof')
print('R95_OLD_V3_ROOT_EXACT canonical='+canon+' original='+v1+' fixtures=32 targeted=1 helpers='+str(len(manifest)))
PY
