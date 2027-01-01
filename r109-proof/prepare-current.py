#!/usr/bin/env python3
"""Bind one fresh isolated Studio Pages output; retain exact admitted native control bytes."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

BASE = 'd2ce05970fe1e72fd85031e0190c756adf1bfb98'
TREE = 'c902d89b79dcb89312d080b8c1b05552f0f05afe'
INPUT = '8a7d48d71e745b5ad9189d05f4fb3d208adcebbf9417368cccd7e736b12d1e60'
OLD_MANIFEST = 'd2b0927a292031030cd8f9aa17900c34ea2b5bb0d1a5d4499479e30826b4caaf'
NATIVE_MANIFEST = '6ce8e2ae508d181835a1b8130fc9f6c0d68b4f3f3f1eebf0f2fb8705cf8afe3b'
PINS = {
    'apps/studio/index.html':'0b6d4ef0f198bd19020f24a1b14bb3ae39a603426f609e9040066defd1167f40',
    'apps/studio/src/lib.rs':'4042853a8f1179b24797bcaed356ef2d4e4756a7891728391b74d05333d8c140',
    'apps/studio/src/browser.rs':'d25ee6fe8789399636029456d7b88aa392c5fba8dae988886149e756afae83a3',
    'apps/studio/src/r109_authored_metallic_tests.rs':'3fa39c5ad91850c0cbeb3686ca95b92984158dff5da19c16cdeabeb273e86574',
    'scripts/r109-studio-authored-metallic/browser.cjs':'da598f59e1a722963b185dafc72291d4cd30dc934b4aed802e728410ed77e84e',
    'scripts/r109-studio-authored-metallic/verify.py':'b4b984e910114ade8097bc2dd2cc52f086a5b6ff64084a66b1b713d50be4761d',
    'scripts/r109-studio-authored-metallic/fixture.py':'8fd1c715a97b59a2035c7a13c839503f5d25282fce5cfb12f1b148811b53c3b2',
    'scripts/r109-studio-authored-metallic/static.glb':'a7c1eb9f7b8c057a547c16237f1096f7252a42b7f63844d56e186a0920d53fda',
    'scripts/r109-studio-authored-metallic/animated.glb':'be31e56f3c604f24e6a22ca73be61b5393c1cb8676c4b7aaf2b9f56560c559d6',
}
def sha(b):
    return hashlib.sha256(b).hexdigest()
def filemap(root):
    assert root.is_dir() and not root.is_symlink()
    result={}
    for p in root.rglob('*'):
        assert not p.is_symlink()
        if p.is_file():
            result[p.relative_to(root).as_posix()]=sha(p.read_bytes())
    return result
def manifest(root, expected, count):
    b=(root/'SHA256SUMS').read_bytes()
    assert sha(b)==expected
    lines=b.decode().splitlines()
    m={s.split('  ',1)[1].removeprefix('./'):s.split('  ',1)[0] for s in lines}
    assert len(lines)==len(m)==count
    assert filemap(root)=={**m,'SHA256SUMS':expected}
    return m
def main():
    root,pages,binding,old,out=map(lambda s:Path(s).resolve(),sys.argv[1:])
    assert out.is_dir() and not any(out.iterdir())
    git=lambda *a:subprocess.check_output(['git','-C',str(root),*a])
    commit,tree,parent=git('rev-parse','HEAD','HEAD^{tree}','HEAD^').decode().splitlines()
    assert tree==TREE and parent==BASE and not git('status','--porcelain','--untracked-files=no')
    for n,h in PINS.items():
        assert sha((root/n).read_bytes())==sha(git('show','HEAD:'+n))==h
    sys.path.insert(0,str(root/'scripts'))
    from artifact_inputs import verify_binding
    from package import project,validate_studio,STUDIO
    html=pages/'studio/index.html'; raw=binding.read_bytes(); record=json.loads(raw)
    verify_binding(root,{n for n,_ in project(root)},'studio',record,{STUDIO:html})
    embedded=validate_studio(html)
    assert record['mode']=='fresh_build' and record['embedded_wasm_sha256']==embedded
    assert len(record['inputs']['files'])==357 and record['inputs']['sha256']==INPUT
    for n,h in record['inputs']['files'].items():
        assert sha(git('show','HEAD:'+n))==h
    new=filemap(pages); assert len(new)==37
    manifest(old,OLD_MANIFEST,48)
    native=old/'historical-native-v1'
    manifest(native,NATIVE_MANIFEST,22)
    assert (native/'native.exit').read_bytes()==b'0\n'
    assert b'R109_NATIVE_METALLIC_REFERENCE_PASS' in (native/'native.stdout').read_bytes()
    comparison={s.split('  ',1)[1].removeprefix('./'):s.split('  ',1)[0] for s in (old/'deploy-sha256.txt').read_text().splitlines()}
    assert len(comparison)==37 and set(comparison)==set(new)
    assert new['studio/index.html']!=comparison['studio/index.html']
    assert all(new[n]==h for n,h in comparison.items() if n!='studio/index.html')
    for name in ['static.glb','animated.glb']:
        assert (root/'scripts/r109-studio-authored-metallic'/name).read_bytes()==(native/'fixture'/name).read_bytes()
    # No new compiler or native direct-control rerun here. Native reference
    # remains exact historical actual bytes; fresh Studio is the current wasm product.
    shutil.copytree(native,out/'historical-native-v1')
    shutil.copytree(pages,out/'pages')
    (out/'studio-pages.build.json').write_bytes(raw)
    origin={'schema':'tria-r109-studio-metallic-new-source-v1','source':{'commit':commit,'tree':tree,'parent':parent},
            'host':{'commit':os.environ['GITHUB_SHA'],'run':int(os.environ['GITHUB_RUN_ID']),'attempt':int(os.environ['GITHUB_RUN_ATTEMPT']),'job':os.environ['GITHUB_JOB']},
            'inputCount':357,'inputSHA256':INPUT,'bindingSHA256':sha(raw),'embeddedWasmSHA256':embedded,
            'pagesFiles':new,'oldStatic36Exact':True,'historicalNativeManifestSHA256':NATIVE_MANIFEST,
            'oldV3ManifestSHA256':OLD_MANIFEST,'pins':PINS}
    assert origin['host']['run']>0 and origin['host']['attempt']>0
    (out/'origin.json').write_text(json.dumps(origin,sort_keys=True,indent=2)+'\n')
    print(new['studio/index.html'])
if __name__=='__main__':
    main()
