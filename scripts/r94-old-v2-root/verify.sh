#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
cd "$(git rev-parse --show-toplevel)"
: "${GITHUB_SHA:?missing exact helper commit}"
: "${TRIA_R94_OLD_V2_HELPER_MAP_SHA:?missing helper manifest pin}"
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ && "$TRIA_R94_OLD_V2_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
p=scripts/r94-old-v2-root
printf '%s  %s\n' "$TRIA_R94_OLD_V2_HELPER_MAP_SHA" "$p/helper-pins.sha256" | sha256sum --strict -c -
sha256sum --strict -c "$p/helper-pins.sha256"
python3 -B - <<'PY'
from pathlib import Path
import hashlib,json,os,re,subprocess
root=Path.cwd(); base='3b525c95b7b272b73f0997abf4ec4d05ad6b2012'; bt='cf855da086c16c0bd4e1155e61cb7d9a460918e1'; v1='d3a90af81661d5ac10ca9b97020cd17813b21905'; v1t='2d1863b594547b0ccc7e087f597107ce52704a9c'; canon='47822bead80a53b0fcc87c689fd6da8e2aef0507'; ct='007f6346ba5d4c6b2ab2ddf7257ea3159bd61ff2'; p=Path('scripts/r94-old-v2-root'); head=os.environ['GITHUB_SHA']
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
ident(base,bt,['5bfa7b5177bfd65b0f041a8860b88cca199b2974','aa903e4343b900a142ff1ce402ca76859b259e49']);ident(v1,v1t,[base]);ident(canon,ct,[v1]);ident(head,g('rev-parse','HEAD^{tree}').decode().strip(),[canon]);need(not g('status','--porcelain','--untracked-files=all'),'exact clean helper checkout')
sdk='crates/tria-wasm/src/textures/r94_texture_material_uses_tests.rs'; studio='scripts/r94-studio-selected-branch-glb/verify-selected-branch.py'
need(diff(v1,canon)=={sdk:'M',studio:'M'},'only two approved V2 fixture/verifier paths')
a=g('show',v1+':'+sdk); b=g('show',canon+':'+sdk); aa=a.splitlines(keepends=True); bb=b.splitlines(keepends=True)
need(len(a)==7081 and sha(a)=='12c9a7dda9dfb27eea920b23d746c0ad08db76647d54cac9b970b9bdd6cdcf0b' and len(b)==7210 and sha(b)=='68c1b6c7fd3eecd71e5397cbbf64c0708f0d40198b23ab4ed5ff70f63e71e510','exact SDK fixture before/after')
need(len(aa)==len(bb) and [i+1 for i,(x,y) in enumerate(zip(aa,bb)) if x!=y]==[20,42,64] and all(bb[i].replace(b'super::r94_texture_material_uses_controls::image',b'image')==aa[i] for i in (19,41,63)),'SDK three qualifier-only exact inverse')
a=g('show',v1+':'+studio);b=g('show',canon+':'+studio)
need(len(a)==29217 and sha(a)=='32fe6985f53d42e5914f132aaed7137bfa5e4debc47aabf99d089f38d5a7720b' and len(b)==29215 and sha(b)=='cf6d2333cbc29f6b3ddaa3d50e6f5d159e74207b23df9b8b624365bdb1d6ae7c','exact Studio verifier before/after')
aa=a.splitlines(keepends=True);bb=b.splitlines(keepends=True)
need(len(aa)==len(bb) and [i+1 for i,(x,y) in enumerate(zip(aa,bb)) if x!=y]==[41] and aa[40].replace(bytes((92,41,92,41)),bytes((92,41)),1)==bb[40],'Studio one literal escaped-close inverse')
raw=read(str(p/'canonical-path-map.json'));need(sha(raw)=='42686e2b2a855437352dcbf85fcc3a29af11568c2b3dbb15a608db230d7e6848','exact 33 immutable canonical map')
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
print('R94_V2_COMMON_OLD_ROOT_EXACT base='+base+' canonical='+canon+' fixtures=33 helpers='+str(len(manifest)))
PY
