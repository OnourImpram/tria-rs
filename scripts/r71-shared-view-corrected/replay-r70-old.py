#!/usr/bin/env python3
"""Replay sole admitted immutable old evidence; no repeat of old native run."""
import argparse,json,runpy
from pathlib import Path
P=runpy.run_path(str(Path(__file__).with_name('verify-r70-baked-residency.py')));need=P['need'];sha=P['sha']
OLD_MANIFEST='9e3e4e5dcd74aa31f8b3a47de7fceae6e4212bfd7e83943c46c119fceff36624'
OLD_PRIMARY='061fc3f18ab927a493b147dc2296e597450ecad660ae3135304faa8c7b7ff52a'
OLD_ZIP='27f7eae1d6549e09b26963b7879d5c90d8a8a7d0507a594172b67fe956f8e860'
OLD_PINS='17595c28addd461bcf74f8ec1a731a1f95d05e8a19bd565ac1738749d1f4224a'
def dump(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
def verify(root):
    need(root.is_dir() and not root.is_symlink(),'literal immutable old directory');f=root/'scope-manifest.json';b=f.read_bytes();need(sha(b)==OLD_MANIFEST,'exact admitted old scope manifest');m=json.loads(b);need(m['verified'] is True and m['complete'] is True and len(m['files'])==202,'complete original scope')
    paths={}
    for p in root.rglob('*'):
        need(not p.is_symlink(),'old evidence no symlink')
        if p.is_dir():continue
        need(p.is_file(),'regular old evidence');n=p.relative_to(root).as_posix()
        if n=='scope-manifest.json':continue
        b=p.read_bytes();paths[n]=dict(bytes=len(b),sha256=sha(b))
    need(paths==m['files'],'every original old member exact')
    pr=m['proof'];need(pr['source']==dict(helper='c81b6ab1f3ddd899fb7a256b6fbe08c8edfd1ab0',test='83f50fac3d87320e7d33f4b38a6668b9a54afab0',testTree='e040e9f7cfc4d60a2d04212b218f2bb2054ac347',base='042bf7c56f2f27e3ab9621a4dc979e3dc6dccc7f',baseTree='086418123a95bc12842c2067e6c64dfe74f598d8') and pr['helperTree']=='c538507db43603d78bc86d2a46cc69471787c7c1' and pr['sourcePinsCount']==213 and pr['sourcePinsSha256']==OLD_PINS,'original immutable source identity and pins')
    need((root/'gpu.exit').read_bytes()==b'101\n' and (root/'guard.exit').read_bytes()==b'0\n','old actual terminal')
    rb=(root/'verified.json').read_bytes();need(sha(rb)==OLD_PRIMARY,'exact admitted old primary');r=P['verify']((root/'gpu.log').read_text(),101,P['read'](root/'raw'),'old');need(rb==dump(r),'literal independently replayed old raw and markers')
    return dict(verified=True,originalZipSha256=OLD_ZIP,oldManifestSha256=OLD_MANIFEST,oldPrimarySha256=OLD_PRIMARY,oldRed=8,rawCount=180,manifestMembers=202,sourcePins=213)
def main():
    p=argparse.ArgumentParser();p.add_argument('--prior',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args();need(not a.out.exists(),'fresh old replay');r=verify(a.prior);a.out.write_bytes(dump(r));print('R70_OLD_EXACT_REPLAY_PASS 8 180 202')
if __name__=='__main__':main()
