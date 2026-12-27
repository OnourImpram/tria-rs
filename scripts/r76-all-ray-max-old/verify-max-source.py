#!/usr/bin/env python3
"""Bind exact separate R76 supplemental test-only source; no moving refs."""
import argparse,hashlib,json,pathlib,re,subprocess
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='bc8082719da9b2deb2783336d0fc2f43494197af';BASE_TREE='da3490daade4c8552a3a8308cceedd94adedd483'
CANONICAL='a5a865a1052fef64a7c505fbda098dedaf4d0653';CANONICAL_TREE='14c53ff74ad55ea33d7cc46d821b01d5c5a4634a'
TEST='a27fc36b393c02395fa652003d565f4d43f61a22';TEST_TREE='3abb613992eb50de430a0fd84c2bb97e220b6509' # exact test commit pending root
CLOSURE=('Cargo.toml','Cargo.lock','crates/tria-math','crates/tria-geometry')
BASE_CLOSURE='b261e12b02eb760a526f03a09851296e32695fd52fd5c9c27b778355e12eb6ed'
CANONICAL_CLOSURE='b444cd1104c1000baa24b8b520b2f8b2b09bc701a29e9b7de028808d131033f1'
FIXTURES={
 'crates/tria-geometry/tests/r76_all_ray_max_support/mod.rs':'ea8728c3a03b7deeef90836fdd51a1497fd259539d05d8eded194f278c2d1333',
 'crates/tria-geometry/tests/r76_all_ray_max_distance_legacy.rs':'f6721edce3dfa1824cabcab64458550fc96057296a9a16ed714c0695f055868f',
 'crates/tria-geometry/tests/r76_all_ray_max_distance_desired.rs':'9ac64337abb6197b405b286b242c86fe911e32238c43bdb1fb83a8ddef8c801e',
}
HELPERS={
 'max-distance-oracle.py':'b6a239efd342c705b405ed68b41caa8f690c998bf8ecf35f28c1e83139a2501d',
 'analytic.json':'25225c18792acf89ee9b25c2b80e4794c0388fc47b97eed2e91586f725f7e66c',
 'run-max-distance.sh':'37276a2b76924e791ef6b247117d560fdae0f7846fa3586b4e91f49d8342711f',
 'verify-max-distance.py':'a182ac5f65c5fd92e7d12b2a372a567872abdbd0481061c9b3def0e5cdd1d4a3',
}
def git(r,*args):return subprocess.check_output(['git','-C',str(r),*args])
def parent(r,c):return git(r,'show','-s','--format=%P',c).decode().split()
def bind(r):
 assert all(re.fullmatch('[0-9a-f]{40}',x or '') for x in (BASE,BASE_TREE,CANONICAL,CANONICAL_TREE,TEST,TEST_TREE)),'unbound supplemental R76'
 assert git(r,'rev-parse',BASE+'^{tree}',CANONICAL+'^{tree}',TEST+'^{tree}').decode().splitlines()==[BASE_TREE,CANONICAL_TREE,TEST_TREE]
 assert parent(r,TEST)==[CANONICAL] and parent(r,CANONICAL)==[BASE]
 delta=git(r,'diff','--name-status',CANONICAL,TEST).decode().splitlines();assert set(delta)=={'A\t'+n for n in FIXTURES} and len(delta)==3
 old=git(r,'ls-tree','-r',BASE,'--',*CLOSURE);before=git(r,'ls-tree','-r',CANONICAL,'--',*CLOSURE);after=git(r,'ls-tree','-r',TEST,'--',*CLOSURE)
 assert len(old.splitlines())==69 and H(old)==BASE_CLOSURE
 assert len(before.splitlines())==72 and H(before)==CANONICAL_CLOSURE
 assert len(after.splitlines())==75 and set(before.splitlines())<set(after.splitlines())
 files={}
 for n,sha in FIXTURES.items():
  b=git(r,'show',TEST+':'+n);assert H(b)==sha;files[n]=dict(bytes=len(b),sha256=sha,blob=git(r,'rev-parse',TEST+':'+n).decode().strip())
 return dict(accepted=BASE,accepted_tree=BASE_TREE,canonical=CANONICAL,canonical_tree=CANONICAL_TREE,test_only=TEST,test_only_tree=TEST_TREE,accepted_geometry_closure_entries=69,accepted_geometry_closure_sha256=BASE_CLOSURE,canonical_geometry_closure_entries=72,canonical_geometry_closure_sha256=CANONICAL_CLOSURE,test_geometry_closure_entries=75,test_geometry_closure_sha256=H(after),fixture_delta=delta,fixtures=files)
def verify(r,helper,h):
 pins=json.loads((h/'test-only-source-pins.json').read_bytes());assert bind(r)==pins
 assert git(r,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}','HEAD~2','HEAD~2^{tree}','HEAD~3','HEAD~3^{tree}').decode().splitlines()==[helper,TEST,TEST_TREE,CANONICAL,CANONICAL_TREE,BASE,BASE_TREE]
 assert parent(r,'HEAD')==[TEST] and not git(r,'status','--porcelain','--untracked-files=all')
 assert git(r,'ls-tree','-r','HEAD','--',*CLOSURE)==git(r,'ls-tree','-r',TEST,'--',*CLOSURE)
 delta=git(r,'diff','--name-status','HEAD^','HEAD').decode().splitlines();assert delta and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r76-','scripts/r76-','scripts/verify-r76-'))) for x in delta)
 assert all(H((h/n).read_bytes())==sha for n,sha in HELPERS.items())
 return dict(pins,actual_helper=helper,actual_helper_tree=git(r,'rev-parse','HEAD^{tree}').decode().strip(),helper_delta=delta)
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('bind','inputs'),required=True);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--helper');p.add_argument('--helper-dir',type=pathlib.Path);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 if a.phase=='bind':assert not a.helper and not a.helper_dir;result=bind(a.repo)
 else:assert a.helper and a.helper_dir;result=verify(a.repo,a.helper,a.helper_dir)
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
