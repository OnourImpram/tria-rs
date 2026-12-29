#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
cd "$(git rev-parse --show-toplevel)"
: "${GITHUB_SHA:?missing exact helper commit}"
: "${TRIA_R90_OLD_HELPER_MAP_SHA:?missing helper manifest pin}"
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ && "$TRIA_R90_OLD_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
p=scripts/r90-old-root
printf '%s  %s\n' "$TRIA_R90_OLD_HELPER_MAP_SHA" "$p/helper-pins.sha256" | sha256sum --strict -c -
sha256sum --strict -c "$p/helper-pins.sha256"
python3 -B - <<'PY'
from pathlib import Path
import hashlib,json,os,re,subprocess
root=Path.cwd(); base='3701e887bccf1c54a2c3b54ec864ef1f61241652'; bt='9ee55b6c62f4e7297ba75f91ece551bf264d0e8d'; canon='5337bb2ba821b8ea66cd0ee1fd8272f80459ac28'; ct='73d5fac380054c2809fd7327fca0712e61f3ec82'; p=Path('scripts/r90-old-root'); head=os.environ['GITHUB_SHA']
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
ident(base,bt,['6ed7ff8397fcfb49ac061867947e83d28545a8fa','6ee091d47db9a0136b691b50550fc5efdb4ec5ef']);ident(canon,ct,[base]);ident(head,g('rev-parse','HEAD^{tree}').decode().strip(),[canon]);need(not g('status','--porcelain','--untracked-files=all'),'exact clean helper checkout')
raw=read(str(p/'canonical-path-map.json'));need(sha(raw)=='90c00c437ef6eb7c2e7a82ba76f09156440cdde4b36e0574e7a42a177578c4a9','exact 24 immutable canonical map')
rows=json.loads(raw);d=diff(base,canon);need(d=={n:x['status']for n,x in rows.items()} and len(rows)==24 and list(d.values()).count('A')==22,'only 22 new test files and 2 reg suffixes')
reg={'apps/studio/src/lib.rs':b'\n#[cfg(test)]\nmod r90_local_rotation_tests;\n','crates/tria-wasm/src/textures.rs':b'\n#[cfg(test)]\nmod r90_texture_metadata_controls;\n#[cfg(test)]\nmod r90_texture_metadata_tests;\n'};need(set(n for n,s in d.items()if s=='M')==set(reg),'exact test registration paths')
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
print('R90_COMMON_OLD_ROOT_EXACT base='+base+' canonical='+canon+' fixtures=24 helpers='+str(len(manifest)))
PY
