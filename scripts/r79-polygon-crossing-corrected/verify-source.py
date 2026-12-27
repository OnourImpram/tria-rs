#!/usr/bin/env python3
"""Exact corrected native provenance; bind placeholders only after actual rustfmt."""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path
BASE='8fd6b8092151333c07eede2b0e9185e54edaaa2d';BASE_TREE='af237bc0b3216c99d833d899db7d77f8b7fc6920'
TEST='6bbf90e7daf049aaf6722d65b7e3dce1604c5016';TEST_TREE='358bb8515c16cc569a09e4571076655c2748f73f'
PRE='102e15210068cc8468b59b5096d09abaf9b0182a';PRE_TREE='a8e43bb449c16488832d52426b75e0ca730edab4';PRODUCT='16eb9441e4401d88591f4a0a0eb8a0070370450f';PRODUCT_TREE='9efa6ba34b86a4c842bd637de804ff666c209a94';NATIVE_COUNT='593';NATIVE_SHA='f7966046f0a92c1aab052f498134c6cb583f9650c00cf7f5221f6571be2d3414'
P='crates/tria-geometry/src/polygon.rs';F='crates/tria-geometry/tests/r79_polygon_crossings.rs';D='docs/POLYGON_BOUNDARY_VALIDATION.md';PIN_PRE='8a5590ea3b018214e225c4b902899e4a7d5015fc1c984ad182e449ba1582328f';PIN_OLD='927d917066e2def424b4a97725c46a66c01068a59f95425e721d56f101e40284';PIN_FIX='92a075f6cea873ec4101177a6ae6cddffb3838b108372a17c70e5e557fcc13a5';PIN_DOC='5b8d7607a254a9c591a28bb1467fdf9760190b663d23867cb3d6db6fbcbfa045';PIN_PRODUCT='c9eb9187ecef80ecafb25b74c9988618f1728f80c9e9f00fdf9667fa4ca0b9a5';PIN_FIX_PRODUCT='e6937d2e06e24fe7a5dcc28ef07e7fb11beb6ccf52087c47dbdbb1ce1c65f729'
ROOTS=['Cargo.toml','Cargo.lock']+['crates/'+x for x in ('tria','tria-animation','tria-assets','tria-audio','tria-camera','tria-extras','tria-geometry','tria-lod','tria-math','tria-particles','tria-physics','tria-render','tria-scene','tria-shader','tria-shadows','tria-splats','tria-text')]
H=lambda b:hashlib.sha256(b).hexdigest();row=lambda b:dict(bytes=len(b),sha256=H(b))
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();root=a.root.resolve()
 assert all(re.fullmatch('[0-9a-f]{40}',v) for v in (BASE,BASE_TREE,TEST,TEST_TREE,PRE,PRE_TREE,PRODUCT,PRODUCT_TREE)) and NATIVE_COUNT.isdecimal() and all(re.fullmatch('[0-9a-f]{64}',v) for v in (NATIVE_SHA,PIN_PRODUCT,PIN_FIX_PRODUCT))
 def git(*s):return subprocess.check_output(['git','-C',str(root),*s])
 def lineage(v):return git('show','-s','--format=%H %T %P',v).decode().split()
 def inv(v):return git('ls-tree','-r',v,'--',*ROOTS)
 def blob(v,n):return git('show',v+':'+n)
 head=lineage('HEAD');assert head[0]==os.environ.get('GITHUB_SHA',head[0]) and head[2:]==[PRODUCT] and lineage(PRODUCT)==[PRODUCT,PRODUCT_TREE,PRE] and lineage(PRE)==[PRE,PRE_TREE,TEST] and lineage(TEST)==[TEST,TEST_TREE,BASE] and lineage(BASE)[:2]==[BASE,BASE_TREE] and not git('status','--porcelain','--untracked-files=no')
 assert len(inv(BASE).splitlines())==576 and H(inv(BASE))=='bf39bf389d896e0b15ee2edfce88de090df2be52ac4c7a17a1b50ea847904e8d';assert len(inv(TEST).splitlines())==592 and H(inv(TEST))=='6a73fcd2dcf699813af1d9442aa29f60613b95fe59f615941a55602fc43ba038';assert len(inv(PRODUCT).splitlines())==int(NATIVE_COUNT) and H(inv(PRODUCT))==NATIVE_SHA and inv(PRODUCT)==inv('HEAD')
 assert H(blob(BASE,P))==H(blob(TEST,P))==PIN_OLD and H(blob(PRE,P))==PIN_PRE and H(blob(TEST,F))==H(blob(PRE,F))==PIN_FIX and H(blob(PRE,D))==H(blob(PRODUCT,D))==PIN_DOC
 # Exact untouched private cut and subsequent source on the preformat product.
 cut=b'pub(crate) fn triangulate_within(';assert blob(TEST,P).split(cut,1)[1]==blob(PRE,P).split(cut,1)[1]
 direct={}
 for n,sha in [(P,PIN_PRODUCT),(F,PIN_FIX_PRODUCT),(D,PIN_DOC)]:
  raw=(root/n).read_bytes();assert H(raw)==sha and raw==blob(PRODUCT,n)==blob('HEAD',n);direct[n]=row(raw)
 for n in ('crates/tria-geometry/src/extrude.rs','crates/tria-geometry/src/bvh.rs','crates/tria-geometry/src/formats.rs'):
  raw=(root/n).read_bytes();assert raw==blob(BASE,n)==blob(TEST,n)==blob(PRE,n)==blob(PRODUCT,n)==blob('HEAD',n);direct[n]=row(raw)
 diff=git('diff','--name-status',PRODUCT,'HEAD').decode().splitlines();assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('scripts/r79-','scripts/verify-r79-','.github/workflows/r79-'))) for x in diff)
 a.out.write_text(json.dumps(dict(head=head,product=lineage(PRODUCT),preformat=lineage(PRE),test=lineage(TEST),base=lineage(BASE),nativeCount=int(NATIVE_COUNT),nativeSHA256=NATIVE_SHA,helperOnlyDelta=diff,direct=direct),sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
