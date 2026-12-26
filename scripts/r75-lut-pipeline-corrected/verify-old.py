#!/usr/bin/env python3
"""Bind exact immutable actual old extracted member set and receipt before reuse."""
import argparse,hashlib,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();E=a.root
h=lambda b:hashlib.sha256(b).hexdigest();row=lambda b:{'bytes':len(b),'sha256':h(b)}
assert E.is_dir() and not E.is_symlink() and not a.out.exists()
paths=list(E.rglob('*'));assert all(not x.is_symlink() and (x.is_file() or x.is_dir())for x in paths)
files={x.relative_to(E).as_posix():x.read_bytes()for x in paths if x.is_file()}
assert len(files)==109 and h(files['SHA256SUMS'])=='646b55b8edffd844eaa23f9ab7ece4bc1e8f03453a6730f5aa356c3a0164db43'
manifest={}
for l in files['SHA256SUMS'].decode().splitlines():
 d,n=l.split('  ',1);assert n.startswith('./')and n[2:]not in manifest;manifest[n[2:]]=d
assert len(manifest)==108 and manifest=={n:h(v)for n,v in files.items()if n!='SHA256SUMS'}
assert h(files['source-and-helper.sha256'])=='168f53a142896996a6520392645495e8e96b15299356db34f0d638886bc0afb9'
assert h(files['source-and-tools.log'])=='0ce3085900ebcb4bd020b1850553631a6c23ae9f79ea3984ba29cbd071d72e7b'
assert h(files['actual.log'])=='308383397b8e7ce592e8dbdd95623c59ed9559e366b8334081513c96c0ab3bc6'
assert h(files['receipt.json'])=='a5d678faf31ecd1363de97ef5409b6213bfaaf915edd7f8fb89a437f471b7be4'
assert files['actual.exit']==b'101\n' and files['guard.exit']==b'0\n' and files['terminal.txt']==b'actual=101\nguard=0\n'
q=json.loads(files['receipt.json']);raw={n.removeprefix('raw/'):row(b)for n,b in files.items()if n.startswith('raw/')}
assert q['verified']and q['phase']=='old'and q['actualCreations']==9 and q['unresolved']==6 and q['healthyCreationRows']==13 and q['raw']==raw and len(raw)==99
result={'verified':True,'originalArtifact':{'run':52025120558,'job':160858254100,'artifact':17942630051,'bytes':59790,'sha256':'8569e2482a85d4f1b3994ac80b4cafc1fdb21884ce3c1e759d75624c5a6dfedd'},'oldHelper':'6ff978a81385a4e1d5adfa65f900946e9cbe7d38','oldCanonical':'828ec12e9111a02294f862fdd2b588690f340864','memberCount':109,'manifest':row(files['SHA256SUMS']),'receipt':row(files['receipt.json']),'actualLog':row(files['actual.log']),'oldNativeExit':101,'oldGuardExit':0,'allRaw':raw,'qualification':'Exact extracted old member bytes bound to previously independently verified provider original; this hosted input is extraction, not a re-download of original ZIP byte container or new old runtime.'}
a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print('PASS exact immutable old 109 members, raw99, old actual101/guard0')
