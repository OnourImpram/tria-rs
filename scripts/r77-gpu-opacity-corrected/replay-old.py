#!/usr/bin/env python3
"""Exact already admitted R77 artifact members, immutable old guard replay."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
P=argparse.ArgumentParser()
P.add_argument('--root',type=Path,required=True)
P.add_argument('--out',type=Path,required=True)
a=P.parse_args()
D=Path(__file__).resolve().parent
def need(x,s):
    if not x: raise AssertionError(s)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(n):
    p=a.root/n
    need(p.is_file() and not p.is_symlink(),'regular old '+n)
    return p.read_bytes()
need(a.root.is_dir() and not a.root.is_symlink(),'old artifact dir')
members={p.relative_to(a.root).as_posix() for p in a.root.rglob('*') if not p.is_dir()}
need(len(members)==247,'exact old members')
need(not any(p.is_symlink() for p in a.root.rglob('*')),'no symlink')
manifest=read('SHA256SUMS')
need(sha(manifest)=='923bb5f0d26fb023238b34581ba2db76aae7b722ca0ed9343435216469587ae1','exact accepted manifest')
seen=set()
for l in manifest.decode().splitlines():
    h,n=l.split('  ',1)
    need(n.startswith('./') and n[2:] not in seen and n[2:] in members and sha(read(n[2:]))==h,'old literal manifest '+n)
    seen.add(n[2:])
need(len(seen)==246 and seen==members-{'SHA256SUMS'},'complete old manifest')
need(sha(read('receipt.json'))=='6c6bac8fe3356b3d74eda2dd7f4d03f8189e57e884adc63fd2fbc671620b4bfd','exact admitted old receipt')
need(sha(read('source-and-helper.sha256'))=='08f55bbf5aa6c551ab8a18385d9183cf69423f0b00a440440dd11ccbfc95c076','exact old source/helper pins')
need(read('terminal.txt')==b'pure=0\nactual=101\ncompile=101\nguard=0\n','old actual terminal')
for k,v in [('pure',0),('actual',101),('compile',101),('guard',0)]:need(read(k+'.exit')==f'{v}\n'.encode(),'old exit '+k)
need(not a.out.exists(),'fresh replay')
subprocess.run([sys.executable,'-B',str(D/'verify.py'),'--phase','legacy','--log',str(a.root/'actual.log'),'--raw',str(a.root/'raw'),'--exit','101','--compile-log',str(a.root/'compile.log'),'--compile-exit','101','--out',str(a.out)],check=True)
need(a.out.read_bytes()==read('receipt.json'),'exact old guard replay')
print('R77 accepted actual old 247 members,246 manifest,234 complete raw, exact replay')
