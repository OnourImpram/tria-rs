#!/usr/bin/env bash
set -euo pipefail
export GIT_NO_LAZY_FETCH=1
cd "$(git rev-parse --show-toplevel)"
: "${TRIA_R88_GPU_OLD_V2_MAP_SHA:?Missing immutable V2 helper-map SHA}"
: "${GITHUB_SHA:?Missing exact V2 helper commit}"
[[ "$TRIA_R88_GPU_OLD_V2_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
printf '%s  %s\n' "$TRIA_R88_GPU_OLD_V2_MAP_SHA" scripts/r88-gpu-old-v2-root/helper-map.json | sha256sum -c -
python3 -B - <<'PY'
import os,json,hashlib,pathlib,subprocess
M='e5ab42d05b891e39f356ba754d6b190f7b034cad'; MT='692c4c20b5714f2a889e74ec76c55338cfce6603'
C='aa6745582393a57601a5a215efc0b27f58df373a'; CT='81a3644cbd13ceb0e0b00961fcdef7059f8646f3'
V='8973931060e66f2ab0b95d0a00552d02863a542f'; VT='8dc3055c1b3f0f7d8c9f4d961db5d4ddbedff396'; R='scripts/r88-gpu-old-v2-root/'
def need(ok,msg):
 if not ok: raise AssertionError(msg)
def git(*a): return subprocess.check_output(['git',*a])
def text(*a):return git(*a).decode().strip()
def digest(b):return hashlib.sha256(b).hexdigest()
def unique(items):
 d={}
 for k,v in items:
  need(k not in d,'duplicate key '+k);d[k]=v
 return d
h=text('rev-parse','HEAD');need(h==os.environ['GITHUB_SHA'],'exact helper head')
for sha,t in [(M,MT),(C,CT),(V,VT)]:
 need(text('rev-parse',sha+'^{tree}')==t,'exact tree '+sha)
for sha,parents in [(C,[M]),(V,[C]),(h,[V])]:
 hdr=git('cat-file','-p',sha).split(b'\n\n',1)[0].splitlines();need([x.decode().split(' ',1)[1] for x in hdr if x.startswith(b'parent ')]==parents,'exact ordered parent '+sha)
need(not git('status','--porcelain','--untracked-files=all'),'helper checkout clean before execution')
j=json.loads(pathlib.Path(R+'helper-map.json').read_bytes(),object_pairs_hook=unique)
need((j['main'],j['mainTree'],j['canonicalV1'],j['canonicalV1Tree'],j['canonicalV2'],j['canonicalV2Tree'])==(M,MT,C,CT,V,VT),'map identity')
canon=j['canonicalPaths'];v2=j['v2Paths'];helpers=j['helperPaths']
need(len(canon)==25 and len(v2)==2 and set(v2)<=set(canon) and not (set(canon)&set(helpers)),'canonical V1 and V2 scope')
for a,b,paths in [(M,C,set(canon)),(C,V,set(v2)),(V,h,set(helpers)|{R+'helper-map.json',R+'verify.sh','.github/workflows/ci.yml'})]:
 need(set(text('diff-tree','--no-commit-id','--name-only','-r',a,b).splitlines())==paths,'exact closed path delta '+b)
def check(commit,path,pin):
 b=git('show',commit+':'+path);need(len(b)==pin['bytes'] and digest(b)==pin['sha256'] and text('rev-parse',commit+':'+path)==pin['blob'],'exact pin '+path);return b
for path,pin in canon.items():
 check(C,path,pin)
 b=check(V,path,v2.get(path,pin));need(pathlib.Path(path).read_bytes()==b==git('show',h+':'+path),'canonical current bytes '+path)
for path,pin in helpers.items():
 p=pathlib.Path(path);b=p.read_bytes();need(not p.is_symlink() and b==check(h,path,pin),'exact new helper '+path)
print('R88 GPU old V2 root immutable guard PASS canonical=',V,' helper=',h,' canonicalV1_paths=25 calibration_only_paths=2',sep='')
PY
