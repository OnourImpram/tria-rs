#!/usr/bin/env bash
set -euo pipefail
export GIT_NO_LAZY_FETCH=1
ROOT=$(git rev-parse --show-toplevel)
cd "$ROOT"
: "${TRIA_R88_OLD_HELPER_MAP_SHA:?Missing immutable helper-map SHA}"
: "${GITHUB_SHA:?Missing exact helper commit}"
[[ "$TRIA_R88_OLD_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
printf '%s  %s\n' "$TRIA_R88_OLD_HELPER_MAP_SHA" scripts/r88-old-root/helper-map.json | sha256sum -c -
python3 -B - <<'PY'
import os,json,hashlib,pathlib,subprocess
M='e5ab42d05b891e39f356ba754d6b190f7b034cad'; MT='692c4c20b5714f2a889e74ec76c55338cfce6603'; C='aa6745582393a57601a5a215efc0b27f58df373a'; CT='81a3644cbd13ceb0e0b00961fcdef7059f8646f3'; R='scripts/r88-old-root/'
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
h=text('rev-parse','HEAD');need(h==os.environ['GITHUB_SHA'],'exact helper head');need(text('rev-parse',M+'^{tree}')==MT and text('rev-parse',C+'^{tree}')==CT,'exact main and canonical source trees')
for sha,parents in [(C,[M]),(h,[C])]:
 hdr=git('cat-file','-p',sha).split(b'\n\n',1)[0].splitlines();need([x.decode().split(' ',1)[1] for x in hdr if x.startswith(b'parent ')]==parents,'exact ordered parent '+sha)
need(not git('status','--porcelain','--untracked-files=all'),'helper checkout clean before execution')
raw=pathlib.Path(R+'helper-map.json').read_bytes(); j=json.loads(raw,object_pairs_hook=unique)
need(j['main']==M and j['mainTree']==MT and j['canonical']==C and j['canonicalTree']==CT,'map identity')
canon=j['canonicalPaths'];helpers=j['helperPaths'];need(len(canon)==25 and not set(canon)&set(helpers),'25 immutable canonical test-only paths')
actual=set(text('diff-tree','--no-commit-id','--name-only','-r',M,C).splitlines());need(actual==set(canon),'canonical paths exact')
actual=set(text('diff-tree','--no-commit-id','--name-only','-r',C,h).splitlines());need(actual==set(helpers)|{R+'helper-map.json',R+'verify.sh','.github/workflows/ci.yml'},'helper-only changes exact')
for path,pin in canon.items():
 b=git('show',C+':'+path);have=pathlib.Path(path).read_bytes();need(have==b and len(b)==pin['bytes'] and digest(b)==pin['sha256'] and text('rev-parse',C+':'+path)==pin['blob'] and text('rev-parse',h+':'+path)==pin['blob'],'immutable canonical file '+path)
for path,pin in helpers.items():
 p=pathlib.Path(path);b=p.read_bytes();need(not p.is_symlink() and len(b)==pin['bytes'] and digest(b)==pin['sha256'] and b==git('show',h+':'+path) and text('rev-parse',h+':'+path)==pin['blob'],'immutable helper file '+path)
# Every other byte is inherited from the exact canonical tree by the closed path delta.
print('R88 root immutable guard PASS canonical=',C,'helper=',h,'canonical_paths=',len(canon),'helper_paths=',len(helpers),sep='')
PY
