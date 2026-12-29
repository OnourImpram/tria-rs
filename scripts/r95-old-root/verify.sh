#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
cd "$(git rev-parse --show-toplevel)"
: "${GITHUB_SHA:?missing exact helper commit}"
: "${TRIA_R95_OLD_HELPER_MAP_SHA:?missing helper manifest pin}"
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ && "$TRIA_R95_OLD_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
p=scripts/r95-old-root
printf '%s  %s\n' "$TRIA_R95_OLD_HELPER_MAP_SHA" "$p/helper-pins.sha256" | sha256sum --strict -c -
sha256sum --strict -c "$p/helper-pins.sha256"
python3 -B - <<'PY'
from pathlib import Path
import hashlib,json,os,re,subprocess
root=Path.cwd(); base='0731e1a952ef822f22d5fb06f9b22034133d00d1'; bt='fba0c244d55cec7f75e333a726ad1a1f27dfd27b'; canon='e0ac98b310f71cc1a9965a564c9c57d208a52043'; ct='fbc1d1b15370dd1ee43030f994654a14009f5b40'; p=Path('scripts/r95-old-root'); head=os.environ['GITHUB_SHA']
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
ident(base,bt,['3b525c95b7b272b73f0997abf4ec4d05ad6b2012','91f0577899ab085e36129fde8802df24066a8734']);ident(canon,ct,[base]);ident(head,g('rev-parse','HEAD^{tree}').decode().strip(),[canon]);need(not g('status','--porcelain','--untracked-files=all'),'exact clean helper checkout')

def no_locators(x):
 if isinstance(x,dict):return 'path' not in x and all(no_locators(v)for v in x.values())
 if isinstance(x,list):return all(no_locators(v)for v in x)
 return not isinstance(x,str) or not x.startswith('/')
a=read(str(p/'main-admission.json')); l=read(str(p/'main-independent-ledger.json')); need(sha(a)=='8e7925a2264d0775e5b06e50b9cec5f40587aa21b985ca8bb8615d35534f3587' and sha(l)=='1013c4f8bb503f35a3206d05382b89eb6a756fda3d4662c119d46843ad1ced97','exact R94 root accepted admission and independent ledger'); aj=json.loads(a); lj=json.loads(l); need(aj['accepted'] is True and aj['commit']==base and aj['tree']==bt and aj['evidence']['independentLedger']==lj['rootOriginalIndependentLedger'] and lj['source']['commit']==base and lj['source']['tree']==bt and lj['allCurrentIndependentGatesPassed'] is True and lj['pendingIndependentScopes']==[],'accepted R94 evidence scope and identity'); need(no_locators(lj),'public ledger projection without locator fields')
raw=read(str(p/'canonical-path-map.json'));need(sha(raw)=='5231525bfa3859be008b6e4f5abebeb0c23a119f05357d365f5c5c3597de47ab','exact 32 immutable canonical map')
rows=json.loads(raw);d=diff(base,canon);need(d=={n:x['status']for n,x in rows.items()} and len(rows)==32 and list(d.values()).count('A')==30,'only 30 new test files and 2 reg suffixes')
reg={'apps/studio/src/lib.rs': b'\n#[cfg(test)]\nmod r95_restore_imported_transform_tests;\n', 'crates/tria-wasm/src/geometry.rs': b'\n#[cfg(test)]\nmod r95_vertex_attribute_range_controls;\n\n#[cfg(test)]\nmod r95_vertex_attribute_range_tests;\n\n#[cfg(test)]\nmod r95_xyz_import_controls;\n\n#[cfg(test)]\nmod r95_xyz_import_tests;\n'};need(set(n for n,s in d.items()if s=='M')==set(reg),'exact test registration paths')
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
print('R95_COMMON_OLD_ROOT_EXACT base='+base+' canonical='+canon+' fixtures=32 helpers='+str(len(manifest)))
PY
