#!/usr/bin/env python3
import argparse,json,runpy
from pathlib import Path
V=runpy.run_path(str(Path(__file__).resolve().with_name('verify-paired.py')));P=V['P'];need=V['need'];dump=V['dump'];row=V['byte_row']
def verify(root,source,files):
    v=V['verify'](root,source);need((root/'paired-verified.json').read_bytes()==dump(v),'literal actual independent pair replay');need((root/'guard.exit').read_bytes()==b'0\n' and (root/'guard.log').read_text()=='R70_R69_PAIRED_PASS 273 273 historical='+v['historical']['historicalAnchor']+'\n' and (root/'terminal.txt').read_text()=='R70_R69_PAIRED old=0 current=0 guard=0\n','literal actual paired terminal')
    _,gp=P['path_inventory']();raw={f'{arm}-raw/{n}' for arm in ('old','current') for n in gp};meta={'expected-source.txt','source-identity.txt','source-pins.json','anchor-map.sha256','icd-path.txt','icd.sha256','icd.json','rustc.txt','cargo.txt','mesa.txt','cpu.txt','paired-verified.json','terminal.txt'}|{f'{arm}-{n}.txt' for arm in ('old','current') for n in ('source','inventory','status','status-after')}|{f'{n}.{e}' for n in ('old','current','guard') for e in ('log','exit')};need(len(raw)==546 and len(meta)==27 and set(files)==raw|meta,'complete exact paired evidence inventory');return dict(verified=True,withinPairExact=True,rawEach=273,totalRaw=546,historical=v['historical'],source=v['source'],helper=v['helper'])
def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();need(a.root.is_dir() and not a.root.is_symlink() and a.out==a.root/'scope-manifest.json' and not a.out.exists(),'fresh complete paired manifest');files={}
    try:
        for n in a.root.rglob('*'):
            need(not n.is_symlink(),'no evidence symlinks')
            if n.is_dir():continue
            need(n.is_file(),'regular evidence');files[n.relative_to(a.root).as_posix()]=row(n.read_bytes())
        files=dict(sorted(files.items()));r=dict(verified=True,complete=True,proof=verify(a.root,a.source,files),files=files)
    except Exception as e:r=dict(verified=False,complete=False,error=str(e),files=files)
    a.out.write_bytes(dump(r));print('R70_R69_PAIRED_MANIFEST',r['verified'],len(files));return 0 if r['verified'] else 1
if __name__=='__main__':raise SystemExit(main())
