#!/usr/bin/env bash
set -euo pipefail
export GIT_NO_LAZY_FETCH=1
ROOT=$(git rev-parse --show-toplevel)
cd "$ROOT"
: "${TRIA_R89_OLD_HELPER_MAP_SHA:?Missing immutable helper-map SHA}"
: "${GITHUB_SHA:?Missing exact helper commit}"
[[ "$TRIA_R89_OLD_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
printf '%s  %s\n' "$TRIA_R89_OLD_HELPER_MAP_SHA" scripts/r89-old-root/helper-map.json | sha256sum -c -
python3 -B - <<'PY'
import os,json,hashlib,pathlib,subprocess
M='6ed7ff8397fcfb49ac061867947e83d28545a8fa'; MT='44542958b40ee8b7e568b28ce1d5b079bb2ef201'; C='d29ea6c8cb4e7d0fa2fc081531acb4771236a4a8'; CT='a138bd11f7e29c1367d6334f38cf85deaedae2f7'; R='scripts/r89-old-root/'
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
canon=j['canonicalPaths'];helpers=j['helperPaths'];need(len(canon)==31 and not set(canon)&set(helpers),'31 immutable canonical test-only paths')
statuses=unique([(p,s) for s,p in [line.split('\t') for line in text('diff-tree','--no-commit-id','--name-status','-r',M,C).splitlines()]])
need(set(statuses)==set(canon) and list(statuses.values()).count('A')==28 and list(statuses.values()).count('M')==3,'canonical 28 additions and 3 test registrations exact')
for p,s in statuses.items():
 need(canon[p]['status']==s,'canonical path status '+p)
 if s=='M':
  old=git('show',M+':'+p); new=git('show',C+':'+p); suffix=canon[p]['suffix'].encode()
  need(digest(old)==canon[p]['beforeSha256'] and new==old+suffix,'literal cfg(test) append '+p)
actual=set(text('diff-tree','--no-commit-id','--name-only','-r',C,h).splitlines());need(actual==set(helpers)|{R+'helper-map.json',R+'verify.sh','.github/workflows/ci.yml'},'helper-only changes exact')
for path,pin in canon.items():
 b=git('show',C+':'+path);have=pathlib.Path(path).read_bytes();need(have==b and len(b)==pin['bytes'] and digest(b)==pin['sha256'] and text('rev-parse',C+':'+path)==pin['blob'] and text('rev-parse',h+':'+path)==pin['blob'],'immutable canonical file '+path)
for path,pin in helpers.items():
 p=pathlib.Path(path);b=p.read_bytes();need(not p.is_symlink() and len(b)==pin['bytes'] and digest(b)==pin['sha256'] and b==git('show',h+':'+path) and text('rev-parse',h+':'+path)==pin['blob'],'immutable helper file '+path)
# Every other byte is inherited from the exact canonical tree by the closed path delta.
print('R89 root immutable guard PASS canonical=',C,'helper=',h,'canonical_paths=',len(canon),'helper_paths=',len(helpers),sep='')
PY
