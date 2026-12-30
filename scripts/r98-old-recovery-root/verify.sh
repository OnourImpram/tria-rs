#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
cd "$(git rev-parse --show-toplevel)"
: "${GITHUB_SHA:?missing exact recovery commit}"
: "${TRIA_R98_RECOVERY_HELPER_MAP_SHA:?missing recovery manifest pin}"
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ && "$TRIA_R98_RECOVERY_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
p=scripts/r98-old-recovery-root
printf '%s  %s\n' "$TRIA_R98_RECOVERY_HELPER_MAP_SHA" "$p/helper-pins.sha256" | sha256sum --strict -c -
sha256sum --strict -c "$p/helper-pins.sha256"
python3 -B - <<'PY'
import hashlib,json,os,re,subprocess
from pathlib import Path
root=Path.cwd(); p=Path('scripts/r98-old-recovery-root'); head=os.environ['GITHUB_SHA']
base='461e4883af1b18bb211d16abf94818899ffabd11'; bt='c61b7de3ba830896114483296b9b1de8b1bd1b1b'
canon='072a357ee3d71b2f980ef3ae8e5e347e72c7f54d'; ct='fe6867b98237bd60ed9629ca2531130405c8c418'
prior='b1ad7322931e9406515616c0775e513cdc41e2f2'; pt='0baeed6780c149bbf3c62c69b78fe0dbd4545259'
def need(x,msg):
 if not x: raise AssertionError(msg)
def g(*a):return subprocess.check_output(['git',*a])
def sha(b):return hashlib.sha256(b).hexdigest()
def rawhash(typ,b):return hashlib.sha1(typ.encode()+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()
def ident(c,t,parents):
 b=g('cat-file','commit',c); hs=b.split(b'\n\n',1)[0].splitlines()
 need(rawhash('commit',b)==c and hs[0]==b'tree '+t.encode(),'commit tree '+c)
 need([x[7:].decode() for x in hs if x.startswith(b'parent ')]==parents,'sole/ordered parents '+c)
def diff(a,b):
 m={}
 for l in g('diff','--name-status','--no-renames',a,b).decode().splitlines():
  s,n=l.split('\t');need(n not in m and s in ('A','M'),'safe delta '+l);m[n]=s
 return m
def read(n):
 f=root/n;need(f.is_file() and not f.is_symlink() and f.resolve()==f,'safe file '+n);return f.read_bytes()
def parse_manifest(b):
 m={}
 for l in b.decode().splitlines():
  h,n=l.split('  ',1);need(re.fullmatch('[0-9a-f]{64}',h) and n.startswith('scripts/') and n not in m and '..' not in Path(n).parts,'safe unique manifest');m[n]=h
 return m
ident(base,bt,['a6b6d623b1d6700176c7f730949b08021e738544','625189850d364b0853a671a27b2bd8ef8a6f7da4'])
ident(canon,ct,[base]);ident(prior,pt,[canon]);ident(head,g('rev-parse','HEAD^{tree}').decode().strip(),[prior])
need(not g('status','--porcelain','--untracked-files=all'),'exact clean recovery checkout')
old=Path('scripts/r98-old-root')
frozen=read(str(old/'canonical-path-map.json'))
need(sha(frozen)=='ccb36eb26a50743406bb7717bc83aa3bc33300279728b666037c4742d1f4fd0d','exact canonical map')
rows=json.loads(frozen);d=diff(base,canon)
need(d=={n:x['status'] for n,x in rows.items()} and len(rows)==42 and list(d.values()).count('A')==37,'exact 42 frozen canonical fixtures')
for n,pin in rows.items():
 b=read(n);need(b==g('show',canon+':'+n) and len(b)==pin['bytes'] and sha(b)==pin['sha256'] and rawhash('blob',b)==pin['blob'],'immutable fixture '+n)
 need(g('ls-tree',canon,'--',n).decode().split()[0]==pin['mode'],'fixture file mode '+n)
 if n in d and d[n]=='M':need(b==g('show',base+':'+n)+pin['suffix'].encode(),'literal cfg suffix '+n)
 else:need('suffix' not in pin,'new fixture no suffix '+n)
orig=read(str(old/'helper-pins.sha256'))
need(sha(orig)=='5098118e6555eb466659f6916e736f661c0bb71dd9863f4320dd0c9c4665429b','exact V3 helper manifest')
om=parse_manifest(orig);need(len(om)==52,'all original helper pins')
for n,h in om.items():
 b=read(n);need(sha(b)==h and b==g('show',prior+':'+n),'immutable original helper '+n)
need(diff(canon,prior)=={**{n:'A' for n in om},str(old/'helper-pins.sha256'):'A','.github/workflows/ci.yml':'M'},'original V3 helper delta')
pc=g('show',prior+':.github/workflows/ci.yml')
need(len(pc)==31167 and sha(pc)=='5562e4ac96018387e300ab281801c84fe017d199754fa33a2079fbd0f6f5ab0a','exact original V3 workflow')
nm=parse_manifest(read(str(p/'helper-pins.sha256')))
need(str(p/'verify.sh') in nm and all(n.startswith(('scripts/r98-old-recovery-root/','scripts/r98-scene-selection-recovery/')) for n in nm),'recovery only scope')
for n,h in nm.items():
 b=read(n);need(sha(b)==h and b==g('show',head+':'+n),'exact recovery helper '+n)
need(diff(prior,head)=={**{n:'A' for n in nm},str(p/'helper-pins.sha256'):'A','.github/workflows/ci.yml':'M'},'only new recovery helpers and CI')
print('R98_ASSET_RECOVERY_ROOT_EXACT original='+prior+' canonical='+canon+' old_fixtures=42 old_helpers=52 recovery_helpers='+str(len(nm)))
PY
