#!/usr/bin/env python3
"""Exact separate source worktree identities and direct fixture/lock bytes."""
import argparse,hashlib,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--old',type=Path,required=True);p.add_argument('--new',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();D=Path(__file__).resolve().parent;pin=json.loads((D/'paired-source-pins.json').read_bytes());sha=lambda b:hashlib.sha256(b).hexdigest();row=lambda b:{'bytes':len(b),'sha256':sha(b)};got={}
for label,path in [('old',a.old),('new',a.new)]:
    g=lambda *args:subprocess.check_output(['git','-C',str(path),*args]);oid=pin[label];tree=pin[label+'Tree'];assert g('rev-parse','HEAD').decode().strip()==oid and g('rev-parse','HEAD^{tree}').decode().strip()==tree and not g('status','--porcelain')
    parents='5e122ade9efb7abe5ef9bd2a938e724250654223' if label=='old' else '6f15e4dea7ad8d608b6935cd8d6244b173b7b95a';assert g('cat-file','-p',oid).splitlines()[:2]==[f'tree {tree}'.encode(),f'parent {parents}'.encode()]
    q={}
    for n,v in pin['fixturesAndLocks'].items():
        b=g('show',oid+':'+n);assert row(b)==v[label] and (path/n).read_bytes()==b;q[n]=row(b)
    got[label]={'head':oid,'tree':tree,'parent':parents,'fixturesAndLocks':q}
assert not a.out.exists();a.out.write_text(json.dumps({'verified':True,'source':got,'formatterRowsSHA256':pin['formatterRowsSHA256'],'qualification':'old literal canonical and new literal normalized with actual formatting proof; no source overlays, separate worktrees'},sort_keys=True,indent=2)+'\n');print('R74_PAIR_SOURCE_PASS old and new exact trees and 7 fixture/lock paths each')
