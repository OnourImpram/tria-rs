#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
cd "$(git rev-parse --show-toplevel)"
: "${GITHUB_SHA:?missing exact helper commit}"
: "${TRIA_R97_OLD_HELPER_MAP_SHA:?missing helper manifest pin}"
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ && "$TRIA_R97_OLD_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
p=scripts/r97-old-root
printf '%s  %s\n' "$TRIA_R97_OLD_HELPER_MAP_SHA" "$p/helper-pins.sha256" | sha256sum --strict -c -
sha256sum --strict -c "$p/helper-pins.sha256"
python3 -B - <<'PY'
from pathlib import Path
import hashlib,json,os,re,subprocess
root=Path.cwd(); base='a6b6d623b1d6700176c7f730949b08021e738544'; bt='914acafaaec49b6c2f5b623f2e097f2ee1517e95'; canon='88ace41b801359808e66e1edaa4e25cb85cf5848'; ct='8f6e742a0816cb60a2cbcce993dddfeabd2cd237'; p=Path('scripts/r97-old-root'); head=os.environ['GITHUB_SHA']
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
ident(base,bt,['d7da43f150bd43a88bb3b0325ce34152840814c6','54fcfb432cab0b993f15107ece9d703027d2e2b2']);ident(canon,ct,[base]);ident(head,g('rev-parse','HEAD^{tree}').decode().strip(),[canon]);need(not g('status','--porcelain','--untracked-files=all'),'exact clean helper checkout')

def no_locators(x):
 if isinstance(x,dict):return 'path' not in x and all(no_locators(v)for v in x.values())
 if isinstance(x,list):return all(no_locators(v)for v in x)
 return not isinstance(x,str) or not x.startswith('/')
a=read(str(p/'main-admission.json')); l=read(str(p/'main-independent-ledger.json')); need(sha(a)=='293ca4f6c3056f90e37c167ea5c1044b7339d776b59fa2930a14a05481725408' and sha(l)=='fa25b3a64d0408ef2ffe43f89cd52107c31e03e9b95addd45a368289a6453af4','exact R96 root accepted admission and independent ledger'); aj=json.loads(a); lj=json.loads(l); need(aj['accepted'] is True and aj['commit']==base and aj['tree']==bt and aj['evidence']['independentLedger']=={'bytes':len(l),'sha256':sha(l)} and lj['source']['commit']==base and lj['source']['tree']==bt and lj['allCurrentIndependentGatesPassed'] is True and lj['pendingIndependentScopes']==[],'accepted R96 evidence scope and identity'); need(no_locators(lj),'public ledger projection without locator fields')
raw=read(str(p/'canonical-path-map.json'));need(sha(raw)=='f4ec9e6a1c0d1a7c7df96ea28ae0fc1cc2ef09f4222cdbd0f73d6caa5e68c1bc','exact 34 immutable canonical map')
rows=json.loads(raw);d=diff(base,canon);need(d=={n:x['status']for n,x in rows.items()} and len(rows)==34 and list(d.values()).count('A')==31,'only 31 new test files and 3 reg suffixes')
reg={'crates/tria-wasm/src/graph.rs': b'\n#[cfg(test)]\nmod r97_part_batch_controls;\n\n#[cfg(test)]\nmod r97_part_batch_tests;\n', 'crates/tria-wasm/src/geometry.rs': b'\n#[cfg(test)]\nmod r97_vox_import_controls;\n\n#[cfg(test)]\nmod r97_vox_import_tests;\n', 'apps/studio/src/lib.rs': b'\n#[cfg(test)]\nmod r97_history_preview_tests;\n'};need(set(n for n,s in d.items()if s=='M')==set(reg),'exact test registration paths')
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
print('R97_COMMON_OLD_ROOT_EXACT base='+base+' canonical='+canon+' fixtures=34 helpers='+str(len(manifest)))
PY
