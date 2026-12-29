#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
cd "$(git rev-parse --show-toplevel)"
: "${GITHUB_SHA:?missing exact helper commit}"
: "${TRIA_R92_OLD_HELPER_MAP_SHA:?missing helper manifest pin}"
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ && "$TRIA_R92_OLD_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
p=scripts/r92-old-root
printf '%s  %s\n' "$TRIA_R92_OLD_HELPER_MAP_SHA" "$p/helper-pins.sha256" | sha256sum --strict -c -
sha256sum --strict -c "$p/helper-pins.sha256"
python3 -B - <<'PY'
from pathlib import Path
import hashlib,json,os,re,subprocess
root=Path.cwd(); base='c7e8fea3f25f7da723e5d6bace0705e51477e938'; bt='c183a6b1cc7fc305577f00715cd0dd7b9eea922c'; canon='d6c2759fecc70320cc7bdc379a10a1a08e05f797'; ct='0b739c16001e50cd5afcc187ed6bfce886ecacb8'; v1='6fa18a528349902be0112bae40bcda8cfa517d0a'; vt='5efb9162115d33554ab0dbb077ab8cc842a6c008'; p=Path('scripts/r92-old-root'); head=os.environ['GITHUB_SHA']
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
ident(base,bt,['eee52470ff5aa435c6b93271e918ae0a86987125','7dfe9a0bd74b144a79edbb3879b4bf93457d2342']);ident(v1,vt,[base]);ident(canon,ct,[base]);ident(head,g('rev-parse','HEAD^{tree}').decode().strip(),[canon]);need(not g('status','--porcelain','--untracked-files=all'),'exact clean helper checkout')
raw=read(str(p/'canonical-path-map.json'));need(sha(raw)=='2183214f3a1f8b9fc7ab4b84cf167f06032a381f99faa67c426805ab51a6304b','exact 33 immutable canonical map')
rows=json.loads(raw);d=diff(base,canon);need(d=={n:x['status']for n,x in rows.items()} and len(rows)==33 and list(d.values()).count('A')==30,'only 30 new test files and 3 reg suffixes')
vraw=read(str(p/'canonical-v1-map.json'));need(sha(vraw)=='c26f64c43011e9ebb1f7b550dcfce30545bf2f7efd501700e974a92dba39b714','original V1 exact map');vrows=json.loads(vraw)
changes={'crates/tria-geometry/tests/r92_stl_magics_export_controls.rs','crates/tria-wgpu/tests/r92_gpu_diffuse_roughness_support/mod.rs','packages/tria-web/test/r92-stl-magics-export.test.mjs','scripts/verify-r92-stl-magics-export.py','scripts/r92-studio-hierarchy-disclosure/browser.cjs','scripts/r92-studio-hierarchy-disclosure/verify.py'}
need(diff(v1,canon)=={n:'M'for n in changes},'exact six fixture-only sibling changes')
need(set(rows)==set(vrows) and {n for n in rows if rows[n]!=vrows[n]}==changes and all(rows[n]['status']==vrows[n]['status']=='A' for n in changes),'exact peer-approved V2 map and 27 unchanged fixture bytes')
for n,pin in vrows.items():
 b=g('show',v1+':'+n);need(len(b)==pin['bytes'] and sha(b)==pin['sha256'] and rawhash('blob',b)==pin['blob'],'literal original V1 '+n)

reg={'apps/studio/src/lib.rs': b'\n#[cfg(test)]\nmod r92_hierarchy_disclosure_tests;\n', 'crates/tria-wasm/src/geometry.rs': b'\n#[cfg(test)]\nmod r92_stl_magics_export_controls;\n\n#[cfg(test)]\nmod r92_stl_magics_export_tests;\n', 'crates/tria-wasm/src/graph.rs': b'\n#[cfg(test)]\nmod r92_part_replacement_controls;\n\n#[cfg(test)]\nmod r92_part_replacement_tests;\n'};need(set(n for n,s in d.items()if s=='M')==set(reg),'exact test registration paths')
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
need(str(p/'verify.sh')in manifest and str(p/'canonical-path-map.json')in manifest and str(p/'canonical-v1-map.json')in manifest,'root guard/fixture map included')
print('R92_COMMON_OLD_ROOT_EXACT_V2 base='+base+' canonical='+canon+' fixtures=33 helpers='+str(len(manifest)))
PY
