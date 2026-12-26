#!/usr/bin/env python3
"""Replay the accepted immutable old original members; no old rendering."""
import argparse,hashlib,json,runpy
from pathlib import Path
p=argparse.ArgumentParser()
for n in ('root','source','out'):p.add_argument('--'+n,type=Path,required=True)
a=p.parse_args();need=lambda ok,msg:None if ok else (_ for _ in ()).throw(AssertionError(msg))
sha=lambda b:hashlib.sha256(b).hexdigest();row=lambda b:{'bytes':len(b),'sha256':sha(b)}
h=a.source/'scripts/r73-gpu-authored-tangent-backface-old'
m=(a.root/'scope-manifest.json').read_bytes();need(sha(m)=='88de9e63e31e5dd3f77f672a2f246f2a693d4ca0e7ff905519eec5a4f9555049','exact accepted old producer manifest')
v=json.loads(m);need(v['verified'] and v['complete'] and len(v['files'])==322,'old exact producer status')
files={}
for x in a.root.rglob('*'):
    need(not x.is_symlink(),'no symlink')
    if x.is_dir():continue
    need(x.is_file(),'regular file')
    n=x.relative_to(a.root).as_posix()
    if n!='scope-manifest.json':files[n]=row(x.read_bytes())
need(files==v['files'],'every accepted old actual member exact')
need(sha((a.root/'gpu-verified.json').read_bytes())=='f4eeee1b124cf3648b80c38933d1eb0d0950fb7e16d421ecd232bfc731a9b6cf','exact old primary')
g=runpy.run_path(str(h/'verify-old-manifest.py'));proof=g['verify'](a.root,a.source,h/'source-and-helper.sha256',files);need(proof==v['proof'] and proof['source']['helper']=='11ffb3cf010526aed8d8756fc5d8e0be417267c8','literal accepted old source and proof replay')
r={'verified':True,'provider':{'run':51997683344,'artifact':17931497571,'bytes':100461,'sha256':'e69d0bbffccef002da93525aa646c5b0f3f8e6f3566143c6ef163c3b8189b9ac','qualification':'Original independent archive pin, this helper verifies every extracted member (not a reconstructed ZIP).'},'producerManifest':row(m),'proof':proof,'members':323}
need(not a.out.exists(),'fresh proof');a.out.write_bytes(g['dump'](r));print('R73_OLD_REPLAY_PASS',323,300)
