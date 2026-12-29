#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
cd "$(git rev-parse --show-toplevel)"
: "${GITHUB_SHA:?exact helper checkout required}"
: "${TRIA_R94_CORRECTED_V2_HELPER_MAP_SHA:?exact helper manifest required}"
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ && "$TRIA_R94_CORRECTED_V2_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
p=scripts/r94-corrected-v2-root
printf '%s  %s\n' "$TRIA_R94_CORRECTED_V2_HELPER_MAP_SHA" "$p/helper-pins.sha256" | sha256sum --strict -c -
sha256sum --strict -c "$p/helper-pins.sha256"
python3 -B - <<'PY'
import os,hashlib,subprocess,re
from pathlib import Path
base='3b525c95b7b272b73f0997abf4ec4d05ad6b2012';bt='cf855da086c16c0bd4e1155e61cb7d9a460918e1'
oldv1='d3a90af81661d5ac10ca9b97020cd17813b21905';oldv1t='2d1863b594547b0ccc7e087f597107ce52704a9c'
oldv2='47822bead80a53b0fcc87c689fd6da8e2aef0507';oldv2t='007f6346ba5d4c6b2ab2ddf7257ea3159bd61ff2'
pre='0552894606e4dd8cc866a47a5c5e21cd0e2738ab';pt='59cc6a500eb202373ddf4483c1d78708afc41c65'
norm='e00163c1a66841b53da345f77080dd4bcaa7f4b2';nt='11523de2f607d22a468859e495087d206b6a9c2e'
oldhelper='8df185ea4204d18843762394486e2ca5784a3dd4';oht='f24696574c1403f57ccb4617ec4c9e389a0052d2'
fixture='9fb36aa71b0a03410a38946e3b7bee393108e24b';fixturetree='dfed21349c95e31ea68528a1f3d76462adb663b0';v2='aa3764b2e4edfe97101aaeddc032ad12443b7c0e';v2t='4ededecd8fa3e056465ec9056ee8e883754f4792';head=os.environ['GITHUB_SHA']
p=Path('scripts/r94-corrected-v2-root')
def g(*a):return subprocess.check_output(['git',*a])
def h(b):return hashlib.sha256(b).hexdigest()
def gid(k,b):return hashlib.sha1(k.encode()+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()
def ident(c,t,parents):
 b=g('cat-file','commit',c);s=b.split(b'\n\n',1)[0].splitlines();assert gid('commit',b)==c and s[0]==b'tree '+t.encode();assert [x[7:].decode() for x in s if x.startswith(b'parent ')]==parents
def diff(a,b):
 d={}
 for l in g('diff','--name-status','--no-renames',a,b).decode().splitlines():
  s,n=l.split('\t');assert n not in d and s in ('A','M');d[n]=s
 return d
ident(base,bt,['5bfa7b5177bfd65b0f041a8860b88cca199b2974','aa903e4343b900a142ff1ce402ca76859b259e49'])
ident(oldv1,oldv1t,[base]);ident(oldv2,oldv2t,[oldv1]);ident(pre,pt,[oldv2]);ident(norm,nt,[pre]);ident(oldhelper,oht,[norm]);ident(fixture,fixturetree,[norm]);ident(v2,v2t,[fixture]);ident(head,g('rev-parse','HEAD^{tree}').decode().strip(),[v2])
assert not g('status','--porcelain','--untracked-files=all')
n='crates/tria-wasm/src/geometry/r94_ply_edge_export_tests.rs'
assert diff(norm,fixture)=={n:'M'}
a=g('show',norm+':'+n);b=g('show',fixture+':'+n)
assert len(a)==len(b)==4709 and h(a)=='d5a9d8d5a40d947d72af44cf970d74ab17499d0541552a1e0be570296851d059' and h(b)=='3c02231ea663f9edd0304b122bc65365fe66c8543428d9f114c3baa4490833a2'
old=b'    let before = state(&e);\n    let image = frame(&mut e);\n';new=b'    let image = frame(&mut e);\n    let before = state(&e);\n'
assert a.count(old)==1 and a.replace(old,new,1)==b and gid('blob',b)=='885acd4ebb712b0cb9cca9fbfec0f12e013da448'
assert Path(n).read_bytes()==b and g('show',v2+':'+n)==b
d='packages/tria-web/src/types.ts'
assert diff(fixture,v2)=={d:'M'} and diff(norm,v2)=={n:'M',d:'M'}
a=g('show',fixture+':'+d);b=g('show',v2+':'+d)
assert len(a)==49191 and len(b)==49306 and h(a)=='8ef5507669e88ea1cb8054d3949986fc68ca721e03508dd6c651a65c23ed00a4' and h(b)=='1620e4bdad92b8856fcf1893301ac98fb6da8e0ce1afa4c1c3421b3b9c028212'
x=b'  /** Live registered material ID. */\n';y=b'  /** Authored slots referencing this exact texture view, in fixed order. */\n'
assert b.count(x)==b.count(y)==1 and b.replace(x,b'',1).replace(y,b'',1)==a and gid('blob',b)=='e3a25d52a63a3ba0d321c6ee6ccb391d450c502f'
assert Path(d).read_bytes()==b
manifest={}
for line in (p/'helper-pins.sha256').read_text().splitlines():
 m=re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9_./-]+)',line);assert m and m[2] not in manifest and m[2].startswith('scripts/') and '..' not in Path(m[2]).parts;manifest[m[2]]=m[1]
assert list(manifest)==sorted(manifest)
for n,hash in manifest.items():
 f=Path(n);assert f.is_file() and not f.is_symlink();raw=f.read_bytes();assert h(raw)==hash and raw==g('show',head+':'+n)
expected={n:'A' for n in manifest};expected[str(p/'helper-pins.sha256')]='A';expected['.github/workflows/ci.yml']='M'
assert diff(v2,head)==expected
assert str(p/'verify.sh') in manifest
print('R94_CORRECTED_V2_ROOT_EXACT',head,v2,len(manifest),flush=True)
PY
