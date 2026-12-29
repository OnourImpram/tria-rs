#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
cd "$(git rev-parse --show-toplevel)"
: "${GITHUB_SHA:?missing exact helper commit}"
: "${TRIA_R94_OLD_HELPER_MAP_SHA:?missing helper manifest pin}"
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ && "$TRIA_R94_OLD_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
p=scripts/r94-old-root
printf '%s  %s\n' "$TRIA_R94_OLD_HELPER_MAP_SHA" "$p/helper-pins.sha256" | sha256sum --strict -c -
sha256sum --strict -c "$p/helper-pins.sha256"
python3 -B - <<'PY'
from pathlib import Path
import hashlib,json,os,re,subprocess
root=Path.cwd(); base='3b525c95b7b272b73f0997abf4ec4d05ad6b2012'; bt='cf855da086c16c0bd4e1155e61cb7d9a460918e1'; canon='d3a90af81661d5ac10ca9b97020cd17813b21905'; ct='2d1863b594547b0ccc7e087f597107ce52704a9c'; p=Path('scripts/r94-old-root'); head=os.environ['GITHUB_SHA']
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
ident(base,bt,['5bfa7b5177bfd65b0f041a8860b88cca199b2974','aa903e4343b900a142ff1ce402ca76859b259e49']);ident(canon,ct,[base]);ident(head,g('rev-parse','HEAD^{tree}').decode().strip(),[canon]);need(not g('status','--porcelain','--untracked-files=all'),'exact clean helper checkout')
raw=read(str(p/'canonical-path-map.json'));need(sha(raw)=='daf50aa74bba2220440aa7dd9af5e733efa02ff582e9d53adee93485536637b3','exact 33 immutable canonical map')
rows=json.loads(raw);d=diff(base,canon);need(d=={n:x['status']for n,x in rows.items()} and len(rows)==33 and list(d.values()).count('A')==30,'only 30 new test files and 3 reg suffixes')
reg={'apps/studio/src/lib.rs': b'\n#[cfg(test)]\nmod r94_selected_branch_glb_tests;\n', 'crates/tria-wasm/src/geometry.rs': b'\n#[cfg(test)]\nmod r94_ply_edge_export_controls;\n\n#[cfg(test)]\nmod r94_ply_edge_export_tests;\n', 'crates/tria-wasm/src/textures.rs': b'\n#[cfg(test)]\nmod r94_texture_material_uses_controls;\n\n#[cfg(test)]\nmod r94_texture_material_uses_tests;\n'};need(set(n for n,s in d.items()if s=='M')==set(reg),'exact test registration paths')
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
need(str(p/'verify.sh')in manifest and str(p/'canonical-path-map.json')in manifest,'root guard/fixture map included')
print('R94_COMMON_OLD_ROOT_EXACT base='+base+' canonical='+canon+' fixtures=33 helpers='+str(len(manifest)))
PY
