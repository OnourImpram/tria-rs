#!/usr/bin/env python3
"""Replay the sole independently admitted old actual. No old GPU rerun."""
import argparse,json,runpy
from pathlib import Path
H=Path(__file__).resolve().parent;V=runpy.run_path(str(H/'verify-r72-mask-alpha-order.py'));need=V['need'];sha=V['sha']
OLD_ZIP='972bdf55d927dda9cfe47b6a11fc77db43b025640621c5c1e041f8621208f88c'
OLD_MANIFEST='8affa211e6bf3eb8a16380e44fa4cc5ee20044d5c9606cefe95d333912638efc'
OLD_PINS='e7691e40ee90b0ca8a3dd803fc8dd6d46f7521bac915115be1c54b0da1ac7592'
OLD_PRIMARY={'cpu':'05d1a22803b561c3c781de59aa92211c43c5577527e2ba1c92c7228d53a9f4e7','gpu':'4c28f38f565a2644d7d07ca45c1607fa2be83fb8a7365f48260dcdec7fccbf5c'}
SOURCE=dict(helper='61c411572022db0506334e2f864f85563cc3e240',test='0a507219d79b7b5b16eea2b588d21fd1165615c2',testTree='c75ba58e6e47a09d49b376b093afcbae6341f95e',base='041c4a354b95fb56969fc8fb5ebc4992c8689754',baseTree='29e5caf04d22921650b47f0b8840fa7924159c11')
def dump(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
def row(b):return dict(bytes=len(b),sha256=sha(b))
def verify(root):
    need(root.is_dir() and not root.is_symlink(),'literal old directory')
    b=(root/'scope-manifest.json').read_bytes();need(sha(b)==OLD_MANIFEST,'exact old manifest SHA')
    m=json.loads(b);need(m['verified'] is True and m['complete'] is True and len(m['files'])==151,'actual complete old scope')
    files={}
    for p in root.rglob('*'):
        need(not p.is_symlink(),'no old symlink')
        if p.is_dir():continue
        need(p.is_file(),'old regular member');n=p.relative_to(root).as_posix()
        if n!='scope-manifest.json':files[n]=row(p.read_bytes())
    need(files==m['files'],'all immutable old members exact');pr=m['proof']
    need(pr['source']==SOURCE and pr['helperTree']=='786dbc9ce5063201dc66e2044ae0798e3e602f36' and pr['sourcePinsCount']==215 and pr['nativeProductPaths']==209 and pr['sourcePinsSha256']==OLD_PINS,'exact admitted old source/pins')
    need((root/'terminal.txt').read_bytes()==b'R72_MASK_ORDER_OLD cpu=0 cpuguard=0 gpu=101 gpuguard=0\n','actual old exits')
    for scope,rc,red,count in (('cpu',0,0,31),('gpu',101,6,93)):
        raw=V['read'](root/f'{scope}-raw',scope);r=V['verify']((root/f'{scope}.log').read_text(),rc,raw,scope,'old')
        rb=(root/f'{scope}-verified.json').read_bytes();need(sha(rb)==OLD_PRIMARY[scope] and rb==dump(r),'literal independent old selected receipt '+scope)
        need(r['oldRed']==red and r['rawCount']==count,'complete exact old selected raw')
    return dict(verified=True,oldRun=51986908931,oldJob=160735964496,oldArtifact=17927327350,originalZipSha256=OLD_ZIP,oldManifestSha256=OLD_MANIFEST,oldPrimarySha256=OLD_PRIMARY,oldCpuRed=0,oldGpuRed=6,rawCount=124,manifestMembers=151,source=SOURCE,sourcePins=215)
def main():
    p=argparse.ArgumentParser();p.add_argument('--prior',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();need(not a.out.exists(),'fresh replay')
    r=verify(a.prior);a.out.write_bytes(dump(r));print('R72_MASK_OLD_EXACT_REPLAY_PASS 6 124 151')
if __name__=='__main__':main()
