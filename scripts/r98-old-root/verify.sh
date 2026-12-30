#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
cd "$(git rev-parse --show-toplevel)"
: "${GITHUB_SHA:?missing exact helper commit}"
: "${TRIA_R98_OLD_HELPER_MAP_SHA:?missing helper manifest pin}"
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ && "$TRIA_R98_OLD_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
p=scripts/r98-old-root
printf '%s  %s\n' "$TRIA_R98_OLD_HELPER_MAP_SHA" "$p/helper-pins.sha256" | sha256sum --strict -c -
sha256sum --strict -c "$p/helper-pins.sha256"
python3 -B - <<'PY'
from pathlib import Path
import hashlib,json,os,re,subprocess
root=Path.cwd(); base='461e4883af1b18bb211d16abf94818899ffabd11'; bt='c61b7de3ba830896114483296b9b1de8b1bd1b1b'; canon='072a357ee3d71b2f980ef3ae8e5e347e72c7f54d'; ct='fe6867b98237bd60ed9629ca2531130405c8c418'; p=Path('scripts/r98-old-root'); head=os.environ['GITHUB_SHA']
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
ident(base,bt,['a6b6d623b1d6700176c7f730949b08021e738544','625189850d364b0853a671a27b2bd8ef8a6f7da4']);ident(canon,ct,[base]);ident(head,g('rev-parse','HEAD^{tree}').decode().strip(),[canon]);need(not g('status','--porcelain','--untracked-files=all'),'exact clean helper checkout')

def no_locators(x):
 if isinstance(x,dict):return 'path' not in x and all(no_locators(v)for v in x.values())
 if isinstance(x,list):return all(no_locators(v)for v in x)
 return not isinstance(x,str) or not x.startswith('/')
a=read(str(p/'main-admission.json')); l=read(str(p/'main-independent-ledger.json')); need(sha(a)=='fa29ab82f930a1c2a58311b7d43eec8ec45b4dcca684c2ae9c2bdf722a756523' and sha(l)=='2c1e278c36e878f639afe906f633f9a5e3dcd7ad95e7099997294e3c71cd2773','exact R97 root accepted admission and independent ledger'); aj=json.loads(a); lj=json.loads(l); need(aj['accepted'] is True and aj['commit']==base and aj['tree']==bt and aj['evidence']['independentLedger']=={'bytes':len(l),'sha256':sha(l)} and lj['source']['commit']==base and lj['source']['tree']==bt and lj['allCurrentIndependentGatesPassed'] is True and lj['pendingIndependentScopes']==[],'accepted R97 evidence scope and identity'); need(no_locators(lj),'public ledger projection without locator fields')
raw=read(str(p/'canonical-path-map.json'));need(sha(raw)=='ccb36eb26a50743406bb7717bc83aa3bc33300279728b666037c4742d1f4fd0d','exact 42 immutable canonical map')
rows=json.loads(raw);d=diff(base,canon);need(d=={n:x['status']for n,x in rows.items()} and len(rows)==42 and list(d.values()).count('A')==37,'only 37 new test files and 5 reg suffixes')
reg={k:v.encode() for k,v in {"apps/studio/src/lib.rs":"\n#[cfg(test)]\nmod r98_glb_readiness_tests;\n","crates/tria-render/src/raster.rs":"\n#[cfg(test)]\n#[path = \"r98_static_frustum_tests.rs\"]\nmod r98_static_frustum_tests;\n","crates/tria-scene/src/scene.rs":"\n#[cfg(test)]\nmod r98_world_matrix_controls;\n\n#[cfg(test)]\nmod r98_world_matrix_tests;\n","crates/tria-wasm/src/graph.rs":"\n#[cfg(test)]\nmod r98_world_matrix_controls;\n\n#[cfg(test)]\nmod r98_world_matrix_tests;\n","crates/tria-wasm/src/models.rs":"\n#[cfg(test)]\nmod r98_scene_selection_controls;\n\n#[cfg(test)]\nmod r98_scene_selection_tests;\n"}.items()};need(set(n for n,s in d.items()if s=='M')==set(reg),'exact test registration paths')
for n,pin in rows.items():
 b=read(n);oldcanon=g('show',canon+':'+n);need(b==oldcanon and len(b)==pin['bytes'] and sha(b)==pin['sha256'] and rawhash('blob',b)==pin['blob'],'frozen fixture '+n)
 need(g('ls-tree',canon,'--',n).decode().split()[0]==pin['mode'],'file mode '+n)
 if n in reg:need(oldcanon==g('show',base+':'+n)+reg[n] and pin['suffix'].encode()==reg[n],'literal cfg suffix '+n)
 else:need('suffix' not in pin,'no suffix on new fixture '+n)
manifest={}
for l in read(str(p/'helper-pins.sha256')).decode().splitlines():
 h,n=l.split('  ',1);need(re.fullmatch('[0-9a-f]{64}',h) and n.startswith('scripts/') and n not in manifest and not '..' in Path(n).parts,'safe unique helper manifest');manifest[n]=h
for n,h in manifest.items():
 b=read(n);need(sha(b)==h and b==g('show',head+':'+n),'exact helper '+n)
helper=diff(canon,head);expected={n:'A'for n in manifest};expected[str(p/'helper-pins.sha256')]='A';expected['.github/workflows/ci.yml']='M';need(helper==expected,'exact helper-only addition scope and workflow')
need(all(str(p/n)in manifest for n in ('verify.sh','canonical-path-map.json','main-admission.json','main-independent-ledger.json')),'root guard, fixture map and accepted evidence included')
print('R98_COMMON_OLD_ROOT_EXACT base='+base+' canonical='+canon+' fixtures=42 helpers='+str(len(manifest)))
PY
