#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
cd "$(git rev-parse --show-toplevel)"
: "${GITHUB_SHA:?missing exact targeted helper commit}"
: "${TRIA_R97_TARGETED_HELPER_MAP_SHA:?missing exact targeted helper manifest}"
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ && "$TRIA_R97_TARGETED_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
p=scripts/r97-old-targeted-root
printf '%s  %s\n' "$TRIA_R97_TARGETED_HELPER_MAP_SHA" "$p/helper-pins.sha256" | sha256sum --strict -c -
sha256sum --strict -c "$p/helper-pins.sha256"
python3 -B - <<'PY'
from pathlib import Path
import hashlib,json,os,re,subprocess
base='a6b6d623b1d6700176c7f730949b08021e738544';bt='914acafaaec49b6c2f5b623f2e097f2ee1517e95'
canon='88ace41b801359808e66e1edaa4e25cb85cf5848';ct='8f6e742a0816cb60a2cbcce993dddfeabd2cd237'
old='fdb2253c1f7cd261e865985c56a2cdf737f4a3bc';ot='f833a50fee93eec2bcf4474f76c8895723b43ff9'
head=os.environ['GITHUB_SHA'];root=Path.cwd();p='scripts/r97-old-targeted-root';op='scripts/r97-old-root'
def need(x,m):
 if not x:raise AssertionError(m)
def g(*a):return subprocess.check_output(['git',*a])
def h(b):return hashlib.sha256(b).hexdigest()
def obj(t,b):return hashlib.sha1(t.encode()+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()
def ident(c,t,parents):
 b=g('cat-file','commit',c);v=b.split(b'\n\n',1)[0].splitlines();need(obj('commit',b)==c and v[0]==b'tree '+t.encode(),'exact commit/tree '+c);need([x[7:].decode()for x in v if x.startswith(b'parent ')]==parents,'exact ordered parent '+c)
def read(n):
 f=root/n;need(f.is_file()and not f.is_symlink()and f.resolve()==f,'regular direct file '+n);return f.read_bytes()
def diff(a,b):
 d={}
 for l in g('diff','--name-status','--no-renames',a,b).decode().splitlines():
  s,n=l.split('\t');need(n not in d and s in ('A','M'),'safe delta '+l);d[n]=s
 return d
def manifest(raw,prefixes):
 d={}
 for l in raw.decode().splitlines():
  v,n=l.split('  ',1);need(re.fullmatch('[0-9a-f]{64}',v)and n.startswith(prefixes)and not n.startswith('/')and '..' not in Path(n).parts and n not in d,'safe unique manifest '+n);d[n]=v
 return d
def check_all(raw,commit,prefixes):
 m=manifest(raw,prefixes)
 for n,v in m.items():
  b=read(n);need(h(b)==v and b==g('show',commit+':'+n),'exact source '+n)
 return m
ident(base,bt,['d7da43f150bd43a88bb3b0325ce34152840814c6','54fcfb432cab0b993f15107ece9d703027d2e2b2'])
ident(canon,ct,[base]);ident(old,ot,[canon]);ident(head,g('rev-parse','HEAD^{tree}').decode().strip(),[old])
need(not g('status','--porcelain','--untracked-files=all'),'clean exact targeted checkout')
om=read(op+'/helper-pins.sha256');need(h(om)=='054c71816b844d4a354e56b4bcc94680866555cab66ab37d91220cf1dfdd916a' and om==g('show',old+':'+op+'/helper-pins.sha256'),'original V1 helper manifest')
oldfiles=check_all(om,old,('scripts/',));need(len(oldfiles)==61,'exact original helper inventory')
need(diff(canon,old)=={**{n:'A'for n in oldfiles},op+'/helper-pins.sha256':'A','.github/workflows/ci.yml':'M'},'original exact helper-only delta')
cm=read(op+'/canonical-path-map.json');need(h(cm)=='f4ec9e6a1c0d1a7c7df96ea28ae0fc1cc2ef09f4222cdbd0f73d6caa5e68c1bc','original canonical map')
rows=json.loads(cm);need(len(rows)==34 and diff(base,canon)=={n:v['status']for n,v in rows.items()},'frozen fixture map')
for n,v in rows.items():
 b=read(n);need(b==g('show',canon+':'+n) and h(b)==v['sha256'] and len(b)==v['bytes'] and obj('blob',b)==v['blob'],'original fixture literal '+n)
a=read(op+'/main-admission.json');l=read(op+'/main-independent-ledger.json')
need(h(a)=='293ca4f6c3056f90e37c167ea5c1044b7339d776b59fa2930a14a05481725408'and h(l)=='fa25b3a64d0408ef2ffe43f89cd52107c31e03e9b95addd45a368289a6453af4'and json.loads(a)['accepted']is True and json.loads(l)['allCurrentIndependentGatesPassed']is True,'prior accepted actual main')
failure=read(p+'/original-failure-ledger.json');need(h(failure)=='23c828bcc48ffab97ffff9cbafc9a928f98ccc379a54dbd80bc6d08cd91f2e44','exact original failed observation ledger')
f=json.loads(failure);need(f['originalHelper']==old and f['canonical']==canon and f['wholeOriginalFailureRetained']is True and f['successfulJobs']==6 and f['failedJobs']==2 and f['studio']['nativeActualTestsPassed']==2 and f['studio']['wholeBrowserOldNotAdmitted']is True and f['vox']['installedAndTypeScriptNotExecuted']is True,'original scope exact, no unobserved admission')
m=check_all(read(p+'/helper-pins.sha256'),head,('scripts/r97-old-targeted-root/','scripts/r97-vox-old-node-supplement/','scripts/r97-studio-history-preview-old-v2/'))
need({p+'/verify.sh',p+'/original-failure-ledger.json'}<=set(m),'targeted root evidence included')
need(diff(old,head)=={**{n:'A'for n in m},p+'/helper-pins.sha256':'A','.github/workflows/ci.yml':'M'},'only new targeted helper additions and workflow')
print('R97_TARGETED_OLD_ROOT_EXACT original='+old+' canonical='+canon+' frozen=34 old_helpers=61 targeted_helpers='+str(len(m)))
PY
