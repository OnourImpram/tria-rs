#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
cd "$(git rev-parse --show-toplevel)"
: "${GITHUB_SHA:?missing exact helper commit}"
: "${TRIA_R99_CORRECTED_HELPER_MAP_SHA:?missing helper manifest pin}"
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ && "$TRIA_R99_CORRECTED_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
p=scripts/r99-corrected-root
printf '%s  %s\n' "$TRIA_R99_CORRECTED_HELPER_MAP_SHA" "$p/helper-pins.sha256" | sha256sum --strict -c -
sha256sum --strict -c "$p/helper-pins.sha256"
python3 -B - <<'PY'
from pathlib import Path
import hashlib,json,os,re,subprocess
root=Path.cwd();p=Path('scripts/r99-corrected-root')
B='e8d8e5d8414bf35f493b0afe686c2fd4e94a31a6';BT='acf18318eb029c753c62fce635bb7348dee7d4f6'
C='5134efd9b883f93dea8a60bb6629c37dfccf39ee';CT='3c7f7c348218fc70bccb0d522f438f1f5fbedce0'
O='a232e404c98605c06f14fa53a438f551a423cea3';OT='d4c227a924414aba084e4178be423a6706bee7ad'
P='5d7bdfbb168c8b0b55fd1bcde1d4882b918f6f8a';PT='34fb58c68ab913917b7b955696ef1093b0f9e289'
F='c0a67d1e9ca175e37d3dffb07e3d1ec1226bff18';FT='49efd8d9d2c060e8ced6e88397eb4c9d39cb5d1f'
N='916587ac3300eec4c49d3545fce81a18abf43c7e';NT='60ae356d5767b4daca8448a2b410e373cda1d6ad'
head=os.environ['GITHUB_SHA']
def need(x,msg):
 if not x:raise AssertionError(msg)
def g(*a):return subprocess.check_output(['git',*a])
def sha(b):return hashlib.sha256(b).hexdigest()
def obj(t,b):return hashlib.sha1(t.encode()+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()
def read(n):
 f=root/n;need(f.is_file() and not f.is_symlink() and f.resolve()==f,'safe file '+str(n));return f.read_bytes()
def gitread(c,n):return g('show',c+':'+n)
def ident(c,t,parents):
 b=g('cat-file','commit',c);h=b.split(b'\n\n',1)[0].splitlines();need(obj('commit',b)==c and h[0]==b'tree '+t.encode(),'commit/tree '+c);need([x[7:].decode()for x in h if x.startswith(b'parent ')]==parents,'ordered parents '+c)
def diff(a,b):
 m={}
 for l in g('diff','--name-status','--no-renames',a,b).decode().splitlines():
  s,n=l.split('\t');need(n not in m and s in ('A','M'),'safe source delta '+l);m[n]=s
 return m
def pin(b,r):
 return len(b)==r['bytes'] and sha(b)==r['sha256'] and obj('blob',b)==r['blob']
def mode(c,n):return g('ls-tree',c,'--',n).decode().split()[0]
ident(B,BT,['461e4883af1b18bb211d16abf94818899ffabd11','098b16a45be88902898a82ba35cb9a5962af7d13']);ident(C,CT,[B]);ident(O,OT,[C]);ident(P,PT,[C]);ident(F,FT,[P]);ident(N,NT,[P]);ident(head,g('rev-parse','HEAD^{tree}').decode().strip(),[N]);need(not g('status','--porcelain','--untracked-files=all'),'exact clean helper checkout')
expected={'old-independent-ledger.json':'9d5400b3150f58bdee75b6943714030838641aa1c0d1b8d09bbe3a386f46d43d','formatter-receipt.json':'0045a3deef8c94908bc4145fa42c116b3bcf09d7deca317aa76006f3d3e2f832','formatter-rows.json':'3cedd42577a92c229646778cd735843fefcf388ac6c92d383ffeb43311625585','formatter-origin.json':'2cd22d48f13fd560653c46a7be9cfce83d92b5389de639001624706c618d9533','product-preformat-map.json':'636bfde0f6fd4db72bb78691b3232f678d1c4f263401748c681e060bd46903a1'}
raw={n:read(str(p/n))for n in expected}
need(all(sha(b)==expected[n] for n,b in raw.items()),'exact accepted public ledger, product and actual formatter proof')
v={n:json.loads(b)for n,b in raw.items()}
old=v['old-independent-ledger.json'];need(old['accepted'] is old['allJobsSuccess'] is True and old['run']==52723094718 and old['oldHelper']=={'commit':O,'tree':OT} and len(old['scopes'])==6 and all(s['accepted'] is True for s in old['scopes'].values()),'all six original actual scopes admitted')
m=v['product-preformat-map.json'];need(m['canonical']==C and m['canonicalTree']==CT and m['tree']==PT and len(m['rows'])==27,'exact preformat map')
need(diff(C,P)=={r['path']:r['status']for r in m['rows']},'exact owner product/source scope')
for r in m['rows']:
 n=r['path'];b=gitread(P,n);need(pin(b,r) and mode(P,n)==r['mode'],'exact preformat source '+n)
 if r['status']=='M':need(pin(gitread(C,n),r['old']),'exact preformat old '+n)
 else:need('old'not in r,'genuine product addition '+n)
cmraw=gitread(O,'scripts/r99-old-root/canonical-path-map.json')
need(sha(cmraw)=='fe3aa845afc89ae72a6da95021af0071286685d33a2596ca14d077af49b86456','exact old canonical fixture map')
cm=json.loads(cmraw);need(cm['providerCommit']==C and cm['base']==B and cm['tree']==CT and len(cm['rows'])==41 and diff(B,C)=={r['path']:r['status']for r in cm['rows']},'exact 41 frozen fixture sources')
for r in cm['rows']:
 n=r['path'];b=gitread(C,n);q=gitread(P,n);need(pin(b,r),'exact original frozen '+n)
 if r['status']=='A':need(q==b,'literal frozen fixture preformat '+n)
 else:
  oldb=gitread(B,n);need(pin(oldb,r['old']),'exact base source '+n)
  rebuilt=oldb
  for ins in reversed(r['insertions']):
   off=ins['offset'];z=ins['text'].encode();need(b'#[cfg(test)]'in z and q.count(z)==1,'literal frozen registration or hook '+n)
   rebuilt=rebuilt[:off]+z+rebuilt[off:]
  need(rebuilt==b,'literal original frozen inverse '+n)
need(gitread(P,'apps/studio/src/r99_textured_gltf_trio_desired_tests.rs')==gitread(C,'scripts/r99-studio-textured-gltf-trio/desired-native.rs.txt'),'exact preformat desired fixture activation')
need(diff(P,F)=={'.github/workflows/ci.yml':'M','scripts/r99-format-proof.py':'A'},'isolated actual formatter helper')
fo=v['formatter-origin.json'];receipt=v['formatter-receipt.json'];rr=v['formatter-rows.json']
need(fo['accepted']is True and fo['run']==52728183298 and fo['job']==163190695352 and fo['artifact']==18230598551 and fo['normalized']=={'commit':N,'tree':NT} and fo['formatterHelper']=={'commit':F,'tree':FT} and fo['preformat']=={'commit':P,'tree':PT} and fo['commands']==15 and fo['totalRows']==39 and fo['changed']==32,'actual formatter identity')
need(receipt['preformat']==P and receipt['tree']==PT and receipt['helper']==F and receipt['base']==B and receipt['changed']==32 and len(receipt['rows'])==len(rr)==39 and len(receipt['commands'])==15,'literal actual formatter receipt')
need(all(c['status']==0 for c in receipt['commands']),'all actual formatter commands succeeded')
paths=g('diff','--name-only',B,P,'--','*.rs').decode().splitlines();need(paths==[x['path']for x in rr] and len(set(paths))==39,'exact complete Rust formatter inventory')
for r,x in zip(rr,receipt['rows']):
 n=r['path'];need({k:v for k,v in r.items()if k not in ('before_blob','after_blob')}==x,'literal actual row '+n)
 b=gitread(P,n);a=gitread(N,n);need(len(b)==r['before_bytes'] and sha(b)==r['before'] and obj('blob',b)==r['before_blob'] and len(a)==r['after_bytes'] and sha(a)==r['after'] and obj('blob',a)==r['after_blob'] and r['changed']==(b!=a) and read(n)==a,'direct exact normalized row '+n)
need(diff(P,N)=={r['path']:'M'for r in rr if r['changed']} and sum(r['changed']for r in rr)==32,'only actual 32 Rust normalization changes')
for r in m['rows']:
 n=r['path'];need(read(n)==gitread(N,n),'actual normalized product disk '+n)
manifest={}
for l in read(str(p/'helper-pins.sha256')).decode().splitlines():
 h,n=l.split('  ',1);need(re.fullmatch('[0-9a-f]{64}',h)and n.startswith('scripts/')and n not in manifest and '..'not in Path(n).parts,'safe unique helper manifest');manifest[n]=h
for n,h in manifest.items():
 b=read(n);need(sha(b)==h and b==gitread(head,n),'exact helper '+n)
helper=diff(N,head);want={n:'A'for n in manifest};want[str(p/'helper-pins.sha256')]='A';want['.github/workflows/ci.yml']='M';need(helper==want,'exact corrected helper-only changes')
need(set(str(p/n)for n in expected)|{str(p/'verify.sh')}<=set(manifest),'all root evidence pinned')
print('R99_COMMON_CORRECTED_ROOT_EXACT normalized='+N+' preformat='+P+' product=27 frozen=41 formatter=39 changed=32 helpers='+str(len(manifest)))
PY
