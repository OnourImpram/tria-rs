#!/usr/bin/env python3
"""Inventory locked registry packages and collect supplied notices for the Wasm build."""
from pathlib import Path
import csv,hashlib,subprocess,sys,tomllib
from collections import defaultdict

root=Path(__file__).resolve().parents[1]
vendor=Path(sys.argv[1]) if len(sys.argv)>1 else root/'vendor'
locked={}
for f in ('Cargo.lock','crates/tria-wgpu/Cargo.lock','apps/studio/Cargo.lock'):
    for p in tomllib.loads((root/f).read_text())['package']:
        if 'source' in p:
            assert 'checksum' in p and p['source'].startswith('registry+')
            locked[p['name'],p['version']]=p['checksum']
wasm=set(subprocess.check_output(['cargo','tree','--locked','--offline','--manifest-path',
    'apps/studio/Cargo.toml','--target','wasm32-unknown-unknown','--prefix','none',
    '--edges','normal','--format','{p}'],cwd=root,text=True).replace(' (*)','').splitlines())
notices=defaultdict(list)
index=[]
with (root/'docs/DEPENDENCIES.csv').open('w',encoding='utf8',newline='') as stream:
    out=csv.writer(stream,lineterminator='\n')
    out.writerow(['crate','version','declared_license','registry_sha256','studio_wasm_normal_tree','repository'])
    for (name,ver),checksum in sorted(locked.items()):
        directory=vendor/(name+'-'+ver)
        p=tomllib.loads((directory/'Cargo.toml').read_text(encoding='utf8'))['package']
        key=name+' v'+ver
        out.writerow([name,ver,p['license'],checksum,int(key in wasm),p.get('repository','')])
        if key not in wasm:
            continue
        index.append(key+' | '+p['license']+' | '+p.get('repository',''))
        for f in sorted(directory.iterdir()):
            if f.is_file() and f.name.lower().startswith(('license','notice','copying','unlicense','copyright')):
                text=f.read_text(encoding='utf8',errors='replace').strip()
                notices[text].append(key+' / '+f.name)
data=['Tria.rs Studio · 0.3.0-alpha.1', (root/'LICENSE-MIT').read_text().strip(),
      (root/'LICENSE-APACHE').read_text().strip(),
      'NORMAL DEPENDENCY TREE FOR WASM\n'+'\n'.join(index),
      'SUPPLIED PACKAGE NOTICES\nIdentical license texts are grouped by package. Consult the source bundle for individual files and package metadata.']
for body,packages in notices.items():
    data.append('\n'.join(packages)+'\n\n'+body)
(root/'docs/STUDIO-LICENSES.txt').write_text('\n\n'.join(data)+'\n',encoding='utf8')
print(len(locked),'registry packages,',len(index),'in normal Wasm tree,',len(notices),'distinct notice texts')
