#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
cd "$(git rev-parse --show-toplevel)"
: "${GITHUB_SHA:?missing exact helper commit}"
: "${TRIA_R96_OLD_HELPER_MAP_SHA:?missing helper manifest pin}"
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ && "$TRIA_R96_OLD_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
p=scripts/r96-old-root
printf '%s  %s\n' "$TRIA_R96_OLD_HELPER_MAP_SHA" "$p/helper-pins.sha256" | sha256sum --strict -c -
sha256sum --strict -c "$p/helper-pins.sha256"
python3 -B - <<'PY'
from pathlib import Path
import hashlib,json,os,re,subprocess
root=Path.cwd(); base='d7da43f150bd43a88bb3b0325ce34152840814c6'; bt='db55b58e6f302ae1adfcb36ed650deeb72778d31'; canon='bba91041f6e66e7aeda3653d8ce0d0a5c39e5c79'; ct='a2e96d9635c45e06477097aca02c879badaf15ec'; p=Path('scripts/r96-old-root'); head=os.environ['GITHUB_SHA']
def need(x,msg):
 if not x: raise AssertionError(msg)
def g(*a):return subprocess.check_output(['git',*a])
def sha(b):return hashlib.sha256(b).hexdigest()
def rawhash(typ,b):return hashlib.sha1(typ.encode()+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()
def ident(c,t,parents):
 b=g('cat-file','commit',c); hs=b.split(b'\n\n',1)[0].splitlines(); need(rawhash('commit',b)==c and hs[0]==b'tree '+t.encode(),'commit tree '+c); need([x[7:].decode() for x in hs if x.startswith(b'parent ')]==parents,'sole/ordered parents '+c)
def diff(a,b):
 m={}
 for l in g('diff','--name-status','--no-renames',a,b).decode().splitlines():
  s,n=l.split('\t');need(n not in m and s in ('A','M'),'safe delta '+l);m[n]=s
 return m
def read(n):
 f=root/n;need(f.is_file() and not f.is_symlink() and f.resolve()==f,'safe file '+n);return f.read_bytes()
ident(base,bt,['0731e1a952ef822f22d5fb06f9b22034133d00d1','7e6af450d0ca9b3cb2981cd956347fc719072e8a']);ident(canon,ct,[base]);ident(head,g('rev-parse','HEAD^{tree}').decode().strip(),[canon]);need(not g('status','--porcelain','--untracked-files=all'),'exact clean helper checkout')

def no_locators(x):
 if isinstance(x,dict):return 'path' not in x and all(no_locators(v)for v in x.values())
 if isinstance(x,list):return all(no_locators(v)for v in x)
 return not isinstance(x,str) or not x.startswith('/')
a=read(str(p/'main-admission.json')); l=read(str(p/'main-independent-ledger.json')); need(sha(a)=='b618c8273ff066cf905398ab887bc5426976083a8bc0dd7c0822e0d6ebaf45d1' and sha(l)=='8d8e30e4c3b3811e1969e79cee3740655f9ab9cbc5d51e4586f339cd4a57df6e','exact R95 root accepted admission and independent ledger'); aj=json.loads(a); lj=json.loads(l); need(aj['accepted'] is True and aj['commit']==base and aj['tree']==bt and aj['evidence']['independentLedger']=={'bytes':len(l),'sha256':sha(l)} and lj['source']['commit']==base and lj['source']['tree']==bt and lj['allCurrentIndependentGatesPassed'] is True and lj['pendingIndependentScopes']==[],'accepted R95 evidence scope and identity'); need(no_locators(lj),'public ledger projection without locator fields')
raw=read(str(p/'canonical-path-map.json'));need(sha(raw)=='bbc920fee9030bf4df4d9c831aaf0752b0db2899294ce3060b6334b8e2b4616f','exact 32 immutable canonical map')
prior='7b95a74b82483605d5a48d68efc9426ca6cbc601'; ident(prior,'2d93a058a61005eedf65e9984d922b32a26387ca',[base])
v3={'crates/tria-wgpu/tests/r96_gpu_view_depth_fog_support/mod.rs':'M','scripts/r96-gpu-view-depth-fog/verify.py':'M'}
need(diff(prior,canon)==v3,'only authorized two GPU fixtures differ from original canonical; no product')
prev='16052fdee92c183db97ee680232a52a4716eabbf'; ident(prev,'7cce0fec5f1d722b681f9193cdd1e35ce343dfdc',[base])
need(diff(prior,prev)==v3 and diff(prev,canon)==v3,'V1 to V3 and V3 to V4 only authorized fixture paths')
prevraw={'crates/tria-wgpu/tests/r96_gpu_view_depth_fog_support/mod.rs':'5b9986995b81512b0fa60e98c836123d9d6a897b82ec7a3600a450cec0ba809a','scripts/r96-gpu-view-depth-fog/verify.py':'73100177e39cb73f5afa917d73751b43ab4b555cdedfbaef760c853634197d01'}
need(all(sha(g('show',prev+':'+n))==v for n,v in prevraw.items()),'literal V3 failed source retained')

oldraw={next(iter(v3)): 'e09dcb9443497ac2654d25cbfc64f6cf2777d073bef325971c0632447b1ff6bc', list(v3)[1]:'41144fbc1834c78aed6aa0c4e8c42e5fa81194470b99eddd7e2b169942a04b74'}
need(all(sha(g('show',prior+':'+n))==v for n,v in oldraw.items()),'literal original failed fixture sources retained')
rows=json.loads(raw);d=diff(base,canon);need(d=={n:x['status']for n,x in rows.items()} and len(rows)==32 and list(d.values()).count('A')==30,'only 30 new test files and 2 reg suffixes')
reg={'crates/tria-wasm/src/graph.rs': b'\n#[cfg(test)]\nmod r96_resource_uses_controls;\n\n#[cfg(test)]\nmod r96_resource_uses_tests;\n', 'crates/tria-wasm/src/geometry.rs': b'\n#[cfg(test)]\nmod r96_vtk_import_controls;\n\n#[cfg(test)]\nmod r96_vtk_import_tests;\n'};need(set(n for n,s in d.items()if s=='M')==set(reg),'exact test registration paths')
for n,pin in rows.items():
 b=read(n);oldcanon=g('show',canon+':'+n);need(b==oldcanon and len(b)==pin['bytes'] and sha(b)==pin['sha256'] and rawhash('blob',b)==pin['blob'],'frozen fixture '+n)
 need(g('ls-tree',canon,'--',n).decode().split()[0]==pin['mode'],'file mode '+n)
 if n in reg:need(oldcanon==g('show',base+':'+n)+reg[n],'literal cfg suffix '+n)
manifest={}
for l in read(str(p/'helper-pins.sha256')).decode().splitlines():
 h,n=l.split('  ',1);need(re.fullmatch('[0-9a-f]{64}',h) and n.startswith('scripts/') and n not in manifest and not '..' in Path(n).parts,'safe unique helper manifest');manifest[n]=h
for n,h in manifest.items():
 b=read(n);need(sha(b)==h and b==g('show',head+':'+n),'exact helper '+n)
helper=diff(canon,head);expected={n:'A'for n in manifest};expected[str(p/'helper-pins.sha256')]='A';expected['.github/workflows/ci.yml']='M';need(helper==expected,'exact helper-only addition scope and workflow')
need(all(str(p/n)in manifest for n in ('verify.sh','canonical-path-map.json','main-admission.json','main-independent-ledger.json')),'root guard, fixture map and accepted evidence included')
print('R96_COMMON_OLD_ROOT_EXACT base='+base+' canonical='+canon+' fixtures=32 helpers='+str(len(manifest)))
PY
