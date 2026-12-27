#!/usr/bin/env python3
"""Exact R79 old native source, canonical test only and helper-only provenance."""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path
BASE='8fd6b8092151333c07eede2b0e9185e54edaaa2d';BASE_TREE='af237bc0b3216c99d833d899db7d77f8b7fc6920'
TEST='bad67c049cb410f9e84fe28713bdc5720d327a2b';TEST_TREE='95a4e49365125a8198078a88fdc2fed7487d740e'
CANDIDATE='ca01ede01161b7949b21c2042e667687a916ae67'
CURRENT_NATIVE_COUNT='592';CURRENT_NATIVE_SHA='6a73fcd2dcf699813af1d9442aa29f60613b95fe59f615941a55602fc43ba038'
BASE_NATIVE_SHA='bf39bf389d896e0b15ee2edfce88de090df2be52ac4c7a17a1b50ea847904e8d'
FIXTURE='crates/tria-geometry/tests/r79_polygon_crossings.rs'
FIXTURE_SHA='92a075f6cea873ec4101177a6ae6cddffb3838b108372a17c70e5e557fcc13a5'
OLD_PATHS={
 'crates/tria-geometry/src/polygon.rs':'927d917066e2def424b4a97725c46a66c01068a59f95425e721d56f101e40284',
 'crates/tria-geometry/src/extrude.rs':'d2d5552312412811cb4b683ef6881a36dabd29bafe183177edc251686aa1bdf2',
 'crates/tria-geometry/src/bvh.rs':'4d0be907e7e3c0bc1cd914bf0164b9fef7e1656d7c7d8cc1eabbeaac123fc4f9',
 'crates/tria-geometry/src/formats.rs':'383a5e7039ca6039736c76710191faeada33f517934ece1e21f0c336034178d1',
}
NATIVE_ROOTS=['Cargo.toml','Cargo.lock']+['crates/'+x for x in ('tria','tria-animation','tria-assets','tria-audio','tria-camera','tria-extras','tria-geometry','tria-lod','tria-math','tria-particles','tria-physics','tria-render','tria-scene','tria-shader','tria-shadows','tria-splats','tria-text')]
def sha(b):return hashlib.sha256(b).hexdigest()
def row(b):return dict(bytes=len(b),sha256=sha(b))
def pin(root,out):
    assert all(re.fullmatch('[0-9a-f]{40}',v) for v in (BASE,BASE_TREE,TEST,TEST_TREE)) and re.fullmatch('[0-9a-f]{64}',CURRENT_NATIVE_SHA) and CURRENT_NATIVE_COUNT.isdecimal()
    def git(*args):return subprocess.check_output(['git','-C',str(root),*args])
    def lineage(v):return git('show','-s','--format=%H %T %P',v).decode().split()
    def inventory(v):return git('ls-tree','-r',v,'--',*NATIVE_ROOTS)
    head=lineage('HEAD')
    assert head[0]==os.environ.get('GITHUB_SHA',head[0]) and head[2:]==[TEST] and lineage(TEST)==[TEST,TEST_TREE,BASE] and lineage(BASE)[:2]==[BASE,BASE_TREE]
    assert not git('status','--porcelain','--untracked-files=no')
    b=inventory(BASE);t=inventory(TEST);h=inventory('HEAD')
    assert len(b.splitlines())==576 and sha(b)==BASE_NATIVE_SHA
    assert len(t.splitlines())==int(CURRENT_NATIVE_COUNT) and sha(t)==CURRENT_NATIVE_SHA and t==h
    if subprocess.run(['git','-C',str(root),'cat-file','-e',CANDIDATE+'^{commit}'],capture_output=True).returncode==0:assert inventory(CANDIDATE)==b
    dif=git('diff','--name-status',TEST,'HEAD').decode().splitlines()
    assert dif and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('scripts/r79-','scripts/verify-r79-','.github/workflows/r79-'))) for x in dif)
    assert git('diff','--name-status',BASE,TEST,'--',FIXTURE).decode().splitlines()==['A\t'+FIXTURE]
    want={**OLD_PATHS,FIXTURE:FIXTURE_SHA};direct={}
    for path,s in want.items():
        raw=(root/path).read_bytes();assert sha(raw)==s and raw==git('show',TEST+':'+path)==git('show','HEAD:'+path)
        if path in OLD_PATHS:assert raw==git('show',BASE+':'+path)
        direct[path]=row(raw)
    out.write_text(json.dumps(dict(head=head,test=lineage(TEST),base=lineage(BASE),baseNativeCount=576,baseNativeSHA256=BASE_NATIVE_SHA,nativeCount=int(CURRENT_NATIVE_COUNT),nativeSHA256=CURRENT_NATIVE_SHA,helperOnlyDelta=dif,direct=direct),sort_keys=True,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();pin(a.root.resolve(),a.out.resolve())
