#!/usr/bin/env python3
"""Replay sole admitted immutable old evidence; no repeat of old native run."""
import argparse,json,runpy
from pathlib import Path
P=runpy.run_path(str(Path(__file__).with_name('verify-r71-shared-views.py')));need=P['need'];sha=P['sha']
OLD_MANIFEST='ddfbd6fcfedaa4b4871985d0d64cb570e25fca33cce1687134b14b489ba02bf7'
OLD_PRIMARY='25480e5396ac7ff4645408c48d248b6677c1b20e301d0ed538cecff4c0924f29'
OLD_ZIP='8faa1626f466e3dd2406674884b41e261b17be80dbd7bc60b5bd29511834de76'
OLD_PINS='fddff778c605d6807fae78bae37f226ecd34431d0721084421efccd175caaf4b'
def dump(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
def verify(root):
    need(root.is_dir() and not root.is_symlink(),'literal immutable old directory');f=root/'scope-manifest.json';b=f.read_bytes();need(sha(b)==OLD_MANIFEST,'exact admitted old scope manifest');m=json.loads(b);need(m['verified'] is True and m['complete'] is True and len(m['files'])==88,'complete original scope')
    paths={}
    for p in root.rglob('*'):
        need(not p.is_symlink(),'old evidence no symlink')
        if p.is_dir():continue
        need(p.is_file(),'regular old evidence');n=p.relative_to(root).as_posix()
        if n=='scope-manifest.json':continue
        b=p.read_bytes();paths[n]=dict(bytes=len(b),sha256=sha(b))
    need(paths==m['files'],'every original old member exact')
    pr=m['proof'];need(pr['source']==dict(helper='94f2b7250c3c4a5999f61af07a307e7ebfb0a0a5',test='60a10f2b744f7b5b259ef07b70d119d06e500a26',testTree='1256e6c5e671ada0ef17ad48a9004042ea4668a3',base='ae342d6f644eae3ef43e2767bb369f26e3e54556',baseTree='4edae9efadc62cfbaf841abb26247d7116b969e6') and pr['helperTree']=='50d515826f6899724b3c757a60642c09ee60ff54' and pr['sourcePinsCount']==214 and pr['sourcePinsSha256']==OLD_PINS,'original immutable source identity and pins')
    need((root/'gpu.exit').read_bytes()==b'101\n' and (root/'guard.exit').read_bytes()==b'0\n','old actual terminal')
    rb=(root/'verified.json').read_bytes();need(sha(rb)==OLD_PRIMARY,'exact admitted old primary');r=P['verify']((root/'gpu.log').read_text(),101,P['read'](root/'raw'),'old');need(rb==dump(r),'literal independently replayed old raw and markers')
    return dict(verified=True,originalZipSha256=OLD_ZIP,oldManifestSha256=OLD_MANIFEST,oldPrimarySha256=OLD_PRIMARY,oldRed=9,rawCount=66,manifestMembers=88,sourcePins=214)
def main():
    p=argparse.ArgumentParser();p.add_argument('--prior',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args();need(not a.out.exists(),'fresh old replay');r=verify(a.prior);a.out.write_bytes(dump(r));print('R71_OLD_EXACT_REPLAY_PASS 9 66 88')
if __name__=='__main__':main()
