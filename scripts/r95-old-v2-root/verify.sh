#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
cd "$(git rev-parse --show-toplevel)"
: "${GITHUB_SHA:?missing exact helper commit}"
: "${TRIA_R95_OLD_V2_HELPER_MAP_SHA:?missing helper manifest pin}"
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ && "$TRIA_R95_OLD_V2_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
p=scripts/r95-old-v2-root
printf '%s  %s\n' "$TRIA_R95_OLD_V2_HELPER_MAP_SHA" "$p/helper-pins.sha256" | sha256sum --strict -c -
sha256sum --strict -c "$p/helper-pins.sha256"
python3 -B - <<'PY'
from pathlib import Path
import hashlib,json,os,re,subprocess
root=Path.cwd(); p=Path('scripts/r95-old-v2-root'); head=os.environ['GITHUB_SHA']
base='0731e1a952ef822f22d5fb06f9b22034133d00d1'; bt='fba0c244d55cec7f75e333a726ad1a1f27dfd27b'
v1='e0ac98b310f71cc1a9965a564c9c57d208a52043'; v1t='fbc1d1b15370dd1ee43030f994654a14009f5b40'
h1='13d5c0e9ad16fde2a9d873ceeb3236c366701212'; h1t='6079cd90dd5b9ccda58c9077bca73fd6e39859f9'
canon='7d15aded588f780d98c9562ab13826fd7a444203'; ct='c26c92f4cf0bc4837676e65caf8d18ca364766fb'
def need(x,m):
 if not x:raise AssertionError(m)
def g(*a):return subprocess.check_output(['git',*a])
def sha(b):return hashlib.sha256(b).hexdigest()
def rawhash(typ,b):return hashlib.sha1(typ.encode()+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()
def ident(c,t,parents):
 b=g('cat-file','commit',c); hs=b.split(b'\n\n',1)[0].splitlines(); need(rawhash('commit',b)==c and hs[0]==b'tree '+t.encode(),'commit tree '+c);need([x[7:].decode()for x in hs if x.startswith(b'parent ')]==parents,'sole/ordered parent '+c)
def diff(a,b):
 d={}
 for l in g('diff','--name-status','--no-renames',a,b).decode().splitlines():
  s,n=l.split('\t');need(n not in d and s in ('A','M'),'safe delta '+l);d[n]=s
 return d
def read(n):
 f=root/n;need(f.is_file() and not f.is_symlink() and f.resolve()==f,'safe file '+n);return f.read_bytes()
ident(base,bt,['3b525c95b7b272b73f0997abf4ec4d05ad6b2012','91f0577899ab085e36129fde8802df24066a8734'])
ident(v1,v1t,[base]);ident(h1,h1t,[v1]);ident(canon,ct,[v1]);ident(head,g('rev-parse','HEAD^{tree}').decode().strip(),[canon])
need(not g('status','--porcelain','--untracked-files=all'),'exact clean helper')
data=g('show',h1+':scripts/r95-old-root/canonical-path-map.json')
need(sha(data)=='5231525bfa3859be008b6e4f5abebeb0c23a119f05357d365f5c5c3597de47ab','exact original canonical inventory')
orig=json.loads(data);need(diff(base,v1)=={n:q['status']for n,q in orig.items()} and len(orig)==32,'32 original immutable fixtures')
raw=read(str(p/'canonical-v2-map.json'));need(sha(raw)=='c81338042594d14777452e130371ff0edcb782ed88a70448f1b8727b5e11cf45','exact independently reviewed V2 fixture map'); repair=json.loads(raw)
changes=repair['files']; expected={'scripts/r95-studio-imported-transform/browser.cjs':'M','scripts/r95-studio-imported-transform/verify-imported-transform.py':'M'}
need(repair['parentCanonical']==v1 and repair['parentTree']==v1t and diff(v1,canon)==expected and set(changes)==set(expected),'only exact Studio test repair')
for n,pin in orig.items():
 b=g('show',v1+':'+n);need(len(b)==pin['bytes'] and sha(b)==pin['sha256'] and rawhash('blob',b)==pin['blob'],'original '+n)
 a=g('show',canon+':'+n);need(a==read(n),'current frozen '+n)
 if n in changes:
  c=changes[n]
  for k,buf in [('before',b),('after',a)]:
   q=c[k];need(len(buf)==q['bytes'] and sha(buf)==q['sha256'] and rawhash('blob',buf)==q['blob'],'targeted fixture '+k+' '+n)
 else:need(a==b,'unchanged old fixture '+n)
 need(g('ls-tree',canon,'--',n).decode().split()[0]==pin['mode'],'file mode '+n)
old_manifest=g('show',h1+':scripts/r95-old-root/helper-pins.sha256')
need(sha(old_manifest)=='53b0d6fa2ef35a50732e38abeab818a31dfa42ed6099046995ddffb480b383c6','exact original public helper manifest')
prev={}
for l in old_manifest.decode().splitlines():
 h,n=l.split('  ',1);need(n not in prev and re.fullmatch('[0-9a-f]{64}',h),'original unique helper');prev[n]=h
manifest={}
for l in read(str(p/'helper-pins.sha256')).decode().splitlines():
 h,n=l.split('  ',1);need(re.fullmatch('[0-9a-f]{64}',h) and n.startswith('scripts/') and n not in manifest and '..' not in Path(n).parts,'safe unique helper manifest');manifest[n]=h
for n,h in manifest.items():
 b=read(n);need(sha(b)==h and b==g('show',head+':'+n),'exact helper '+n)
 if n in prev:need(h==prev[n] and b==g('show',h1+':'+n),'literal public V1 helper subset '+n)
helper=diff(canon,head);expected={n:'A'for n in manifest};expected[str(p/'helper-pins.sha256')]='A';expected['.github/workflows/ci.yml']='M';need(helper==expected,'exact helper-only addition scope and workflow')
need(all(str(p/n)in manifest for n in ('verify.sh','canonical-v2-map.json','v1-scoped-admission.json')),'root guard, fixture map and scoped original evidence included')
admission=json.loads(read(str(p/'v1-scoped-admission.json')))
need(admission['originalRun']==52577234163 and admission['originalHelper']==h1 and admission['originalCanonical']==v1 and admission['originalProviderSuccess']==6 and admission['originalProviderFailure']==2,'original failed overall retained')
need(admission['v2Canonical']==canon and admission['targetedJobs']==['r95-sdk-old-node-v2','r95-studio-old-v2'],'no broader rerun')
print('R95_OLD_V2_ROOT_EXACT canonical='+canon+' original='+v1+' fixtures=32 targeted=2 helpers='+str(len(manifest)))
PY
