#!/usr/bin/env python3
"""Retained exact R69 software native scopes: current same-run controls and complete prior hashes."""
import argparse,json,runpy
from pathlib import Path
H=Path(__file__).resolve().parent;P=runpy.run_path(str(H/'verify-r69-gpu-baked-lightmap.py'));S=runpy.run_path(str(H/'verify-r69-baked-supplement.py'));need=P['need'];sha=P['sha']
def dump(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
def verify(root):
    old=json.loads((H/'r69-accepted-raw-hashes.json').read_bytes());need(old['originalSha256']=='d4435c864fab8c4fb54d32ea160c6f6317302e4b8e626f39393ddaca09a6d38a' and old['primaryReceiptSha256']=='a2b11d3483999e32fd720624bc3bb5f5a7b245f85319f18a8daadbf7c63bb66f' and old['supplementReceiptSha256']=='29389f3e8c131f67655f75ec88a87e24ca9c6655a3afb78de0a33ed1ffae2b82','exact accepted prior proof pins')
    def log(n):return (root/(n+'.log')).read_text()
    def rc(n):return int((root/(n+'.exit')).read_text())
    cpu_paths,gpu_paths=P['path_inventory']();cpu=P['read_raw'](root/'r69-cpu-raw',cpu_paths);gpu=P['read_raw'](root/'r69-gpu-raw',gpu_paths)
    c=P['cpu_verify'](log('r69cpu'),rc('r69cpu'),cpu);g=P['gpu_verify'](log('r69gpu'),rc('r69gpu'),gpu,'corrected');s=S['verify'](log('r69supplement'),rc('r69supplement'),root/'r69-supplement-raw');need(g['oldRed']==0 and s['rawCount']==36,'retained scoped native controls');r=dict(cpu={n:P['byte_row'](b) for n,b in sorted(cpu.items())},gpu={n:P['byte_row'](b) for n,b in sorted(gpu.items())},supplement=s['raw']);need(r==old['raws'],'all429 accepted R69 prior/current whole bytes exact')
    need(rc('r69pure')==0 and rc('r69legacy')==0,'retained real pure and legacy exits');P['selected'](log('r69legacy'),rc('r69legacy'),0);need('2 passed; 0 failed; 0 ignored; 0 measured;' in log('r69pure'),'exact retained two pure tests')
    return dict(verified=True,priorWholeExact=True,rawCount=429,cpu=c,gpu=g,supplement=s,raw=r)
def main():
    p=argparse.ArgumentParser();p.add_argument('--root',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args();need(not a.out.exists(),'fresh retained receipt');r=verify(a.root);a.out.write_bytes(dump(r));print('R70_RETAINED_R69_PASS 429')
if __name__=='__main__':main()
