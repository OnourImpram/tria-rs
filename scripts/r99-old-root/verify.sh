#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
cd "$(git rev-parse --show-toplevel)"
: "${GITHUB_SHA:?missing exact helper commit}"
: "${TRIA_R99_OLD_HELPER_MAP_SHA:?missing helper manifest pin}"
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ && "$TRIA_R99_OLD_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
p=scripts/r99-old-root
printf '%s  %s\n' "$TRIA_R99_OLD_HELPER_MAP_SHA" "$p/helper-pins.sha256" | sha256sum --strict -c -
sha256sum --strict -c "$p/helper-pins.sha256"
python3 -B - <<'PY'
from pathlib import Path
import hashlib,json,os,re,subprocess
root=Path.cwd();base='e8d8e5d8414bf35f493b0afe686c2fd4e94a31a6';bt='acf18318eb029c753c62fce635bb7348dee7d4f6';canon='5134efd9b883f93dea8a60bb6629c37dfccf39ee';ct='3c7f7c348218fc70bccb0d522f438f1f5fbedce0';p=Path('scripts/r99-old-root');head=os.environ['GITHUB_SHA']
def need(x,msg):
 if not x:raise AssertionError(msg)
def g(*a):return subprocess.check_output(['git',*a])
def sha(b):return hashlib.sha256(b).hexdigest()
def rawhash(typ,b):return hashlib.sha1(typ.encode()+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()
def ident(c,t,parents):
 b=g('cat-file','commit',c);hs=b.split(b'\n\n',1)[0].splitlines();need(rawhash('commit',b)==c and hs[0]==b'tree '+t.encode(),'commit tree '+c);need([x[7:].decode()for x in hs if x.startswith(b'parent ')]==parents,'sole/ordered parents '+c)
def diff(a,b):
 m={}
 for l in g('diff','--name-status','--no-renames',a,b).decode().splitlines():
  s,n=l.split('\t');need(n not in m and s in ('A','M'),'safe delta '+l);m[n]=s
 return m
def read(n):
 f=root/n;need(f.is_file() and not f.is_symlink() and f.resolve()==f,'safe file '+n);return f.read_bytes()
def no_locators(x):
 if isinstance(x,dict):return 'path' not in x and all(no_locators(v)for v in x.values())
 if isinstance(x,list):return all(no_locators(v)for v in x)
 return not isinstance(x,str) or not x.startswith('/')
ident(base,bt,['461e4883af1b18bb211d16abf94818899ffabd11','098b16a45be88902898a82ba35cb9a5962af7d13']);ident(canon,ct,[base]);ident(head,g('rev-parse','HEAD^{tree}').decode().strip(),[canon]);need(not g('status','--porcelain','--untracked-files=all'),'exact clean helper checkout')
a=read(str(p/'main-admission.json'));l=read(str(p/'main-independent-ledger.json'));need(sha(a)=='c99de46357beada648516a59516827860d13ae381616a59b832fae61e0282a54' and sha(l)=='38c8fb1690e7764dcb3787a87765270715295eb8866284085e74cbcf908acd8f','exact R98 accepted admission and independent ledger')
aj=json.loads(a);lj=json.loads(l);need(aj['accepted'] is True and aj['commit']==base and aj['tree']==bt and aj['evidence']['independentLedger']=={'bytes':len(l),'sha256':sha(l)} and lj['source']['commit']==base and lj['source']['tree']==bt and lj['allCurrentIndependentGatesPassed'] is True and lj['pendingIndependentScopes']==[],'accepted R98 evidence scope and identity');need(no_locators(lj),'public ledger without locator fields');need(lj['main']['originalFailureRetained']['conclusion']=='failure' and lj['main']['unchangedTargetedRetry']['conclusion']=='success','original failure and unchanged retry remain distinct')
raw=read(str(p/'canonical-path-map.json'));need(sha(raw)=='fe3aa845afc89ae72a6da95021af0071286685d33a2596ca14d077af49b86456','exact 41 immutable canonical map');cm=json.loads(raw);rows=cm['rows'];need(cm['base']==base and cm['baseTree']==bt and cm['providerCommit']==canon and cm['tree']==ct,'map source identity')
d=diff(base,canon);need(d=={x['path']:x['status']for x in rows} and len(rows)==41 and list(d.values()).count('A')==35,'only 35 new test files and six test-only registrations/hooks')
mods={'apps/studio/src/lib.rs':1,'crates/tria-geometry/src/bvh/closest_surface.rs':3,'crates/tria-render/src/raster.rs':4,'crates/tria-scene/src/scene.rs':1,'crates/tria-wasm/src/graph.rs':1,'crates/tria-wasm/src/lib.rs':1};need(set(n for n,s in d.items()if s=='M')==set(mods),'exact modified test-only paths')
for pin in rows:
 n=pin['path'];b=read(n);c=g('show',canon+':'+n);need(b==c and len(b)==pin['bytes'] and sha(b)==pin['sha256'] and rawhash('blob',b)==pin['blob'],'frozen fixture '+n);need(g('ls-tree',canon,'--',n).decode().split()[0]==pin['mode'],'file mode '+n)
 if n in mods:
  old=g('show',base+':'+n);op=pin['old'];need(len(old)==op['bytes'] and sha(old)==op['sha256'] and rawhash('blob',old)==op['blob'],'old exact '+n);ins=pin['insertions'];need(len(ins)==mods[n],'exact insertion count '+n);offsets=[x['offset']for x in ins];need(offsets==sorted(set(offsets)) and all(0<=i<=len(old)for i in offsets),'unique insertion offsets '+n)
  rebuilt=old
  for x in reversed(ins):
   z=x['text'].encode();pos=x['offset'];need(b'#[cfg(test)]'in z,'test-only insertion '+n);rebuilt=rebuilt[:pos]+z+rebuilt[pos:]
  need(rebuilt==c,'literal forward test-only '+n)
  back=c;extra=0
  for x in ins:
   z=x['text'].encode();pos=x['offset'];need(back[pos:pos+len(z)]==z,'literal reverse test-only '+n);back=back[:pos]+back[pos+len(z):]
  need(back==old,'full inverse '+n)
 else:need(pin['old'] is None and 'insertions' not in pin,'new fixture only '+n)
manifest={}
for l in read(str(p/'helper-pins.sha256')).decode().splitlines():
 h,n=l.split('  ',1);need(re.fullmatch('[0-9a-f]{64}',h) and n.startswith('scripts/') and n not in manifest and '..'not in Path(n).parts,'safe unique helper manifest');manifest[n]=h
for n,h in manifest.items():
 b=read(n);need(sha(b)==h and b==g('show',head+':'+n),'exact helper '+n)
helper=diff(canon,head);expected={n:'A'for n in manifest};expected[str(p/'helper-pins.sha256')]='A';expected['.github/workflows/ci.yml']='M';need(helper==expected,'exact helper-only additions and workflow')
need(all(str(p/n)in manifest for n in ('verify.sh','canonical-path-map.json','main-admission.json','main-independent-ledger.json')),'root guard fixture map and accepted evidence')
print('R99_COMMON_OLD_ROOT_EXACT base='+base+' canonical='+canon+' fixtures=41 helpers='+str(len(manifest)))
PY
