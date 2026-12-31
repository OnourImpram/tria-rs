#!/usr/bin/env bash
# Canonical OLD source-only proof; the source checkout is the exact accepted
# B, separate from this control host. Never edit product, build, or run browser.
set -euo pipefail
[[ $# = 2 ]] || { echo "usage: $0 BASE_SOURCE EVIDENCE" >&2; exit 2; }
R="$(realpath "$1")"; E="$(realpath -m "$2")"
S="$(cd "$(dirname "$0")" && pwd -P)"
python3 -B - "$R" "$S" "$E" <<'PYCODE'
import hashlib,json,os,subprocess,sys
from pathlib import Path
r,s,e=map(Path,sys.argv[1:])
H=lambda b:hashlib.sha256(b).hexdigest()
G=lambda b:hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def read(p):
 assert p.is_file() and not p.is_symlink() and p.resolve()==p,p
 return p.read_bytes()
raw=read(s/'base.json')
assert H(raw)=='6707d1f3a71679e4d0f602d4e9cd436d8790cdd97b1d033b7fee92f56420b23e'
p=json.loads(raw);q=p['source']
def git(*xs):return subprocess.check_output(['git','-C',str(r),*xs],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
assert not e.exists() and not e.is_relative_to(r)
assert git('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[q['commit'],q['tree']]
assert git('rev-list','--parents','-n','1','HEAD').decode().split()==[q['commit'],*q['parents']]
assert not git('status','--porcelain','--untracked-files=no')
b=read(r/q['path']);assert b==git('show','HEAD:'+q['path'])
assert (len(b),H(b),G(b))==(q['bytes'],q['sha256'],q['gitBlob'])
start=b'function resetGpuCanvas() {';end=b'let lastTelemetry = null;'
assert b.count(start)==b.count(end)==1
a,z=b.index(start),b.index(end)
assert (a,z,H(b[a:z]))==(q['blockStart'],q['blockEnd'],q['blockSha256'])
for n,row in p['support'].items():
 b=read(s/n);assert (len(b),H(b),G(b))==(row['bytes'],row['sha256'],row['gitBlob'])
print('R104_STUDIO_CONTEXT_OLD_SOURCE_BOUND commit='+q['commit']+' tree='+q['tree']+' source='+q['sha256']+' block='+q['blockSha256']+' support='+str(len(p['support'])))
PYCODE
bash "$S/run-pure.sh" old "$R" af32491d0322505f51a4ea17528c97a077cb59b8 c2e4fdb7c212944e47befcc3dabb931e480b8f4a "$E"
