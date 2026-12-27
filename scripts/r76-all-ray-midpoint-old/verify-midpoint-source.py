#!/usr/bin/env python3
"""Bind exact accepted -> canonical -> first supplemental -> second supplemental source."""
import argparse,hashlib,json,pathlib,subprocess
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='bc8082719da9b2deb2783336d0fc2f43494197af';BASE_TREE='da3490daade4c8552a3a8308cceedd94adedd483'
CANONICAL='a5a865a1052fef64a7c505fbda098dedaf4d0653';CANONICAL_TREE='14c53ff74ad55ea33d7cc46d821b01d5c5a4634a'
FIRST='a27fc36b393c02395fa652003d565f4d43f61a22';FIRST_TREE='3abb613992eb50de430a0fd84c2bb97e220b6509'
TEST='ebee6bd35da863a3934c46448e7513d8cd860882';TEST_TREE='3a1a97f45e9cb8a38019ab1c23db727bf7a0e4e9'
CLOSURE=('Cargo.toml','Cargo.lock','crates/tria-math','crates/tria-geometry')
CLOSURES=[
 (BASE,BASE_TREE,69,'b261e12b02eb760a526f03a09851296e32695fd52fd5c9c27b778355e12eb6ed'),
 (CANONICAL,CANONICAL_TREE,72,'b444cd1104c1000baa24b8b520b2f8b2b09bc701a29e9b7de028808d131033f1'),
 (FIRST,FIRST_TREE,75,'11ff5dc414aab61e0f72f2fe098d9ab9863b3467eabf60f49896475663e93964'),
 (TEST,TEST_TREE,78,'8c9713367bc85993fa343634cda388c898b30b8ae1b2e1ffa42cae94abc03209'),
]
FIXTURES={
 'crates/tria-geometry/tests/r76_all_ray_midpoint_legacy.rs':'40db9ac837711f68247aada33283666b36d7f0f01089e2b235e6b2f06f4a525a',
 'crates/tria-geometry/tests/r76_all_ray_midpoint_desired.rs':'3f2b084df0cc1fcc0e16a5d0106c93410587ad9f633d8487d55a76fc8364e2c3',
 'crates/tria-geometry/tests/r76_all_ray_midpoint_support/mod.rs':'4b13450887ed62cec1cc42ebec8a2a143321ff3e2a3e35550c6c3e662fd4d11e',
}
HELPERS={
 'midpoint-oracle.py':'cf0b89ffea951db1a701281dc098881c9b22eb2235d28a2590d83a8fa05c5407',
 'analytic.json':'c8731ee471c26ee94b7910537380850428d02c803dd9431bb144cebeaac45fef',
 'run-midpoint.sh':'83441b94f2fc83a9a341d735f2efe61e95d3dc8ba6e0c199b212b90927db743c',
 'verify-midpoint.py':'41f74be8b67f0677e902453e6faccc04a5dbf6651bfa1bf4d859cdaede9ae3cd',
}
def git(r,*args):return subprocess.check_output(['git','-C',str(r),*args])
def parents(r,c):return git(r,'show','-s','--format=%P',c).decode().split()
def bind(r):
 prior=None;rows=[]
 for c,t,n,sha in CLOSURES:
  assert git(r,'rev-parse',c+'^{tree}').decode().strip()==t
  b=git(r,'ls-tree','-r',c,'--',*CLOSURE)
  assert len(b.splitlines())==n and H(b)==sha
  if prior is not None:
   assert parents(r,c)==[prior[0]] and set(prior[1].splitlines())<set(b.splitlines())
  rows.append(dict(commit=c,tree=t,geometry_closure_entries=n,geometry_closure_sha256=sha));prior=(c,b)
 delta=git(r,'diff','--name-status',FIRST,TEST).decode().splitlines()
 assert delta==['A\t'+n for n in sorted(FIXTURES)]
 files={}
 for n,sha in FIXTURES.items():
  b=git(r,'show',TEST+':'+n);assert H(b)==sha
  files[n]=dict(bytes=len(b),sha256=sha,blob=git(r,'rev-parse',TEST+':'+n).decode().strip())
 return dict(source_chain=rows,fixture_delta=delta,fixtures=files)
def verify(r,helper,h):
 assert h.resolve()==(r/'scripts/r76-all-ray-midpoint-old').resolve()
 pins=json.loads((h/'test-only-source-pins.json').read_bytes());assert bind(r)==pins
 assert git(r,'rev-parse','HEAD','HEAD^').decode().splitlines()==[helper,TEST]
 assert parents(r,'HEAD')==[TEST] and not git(r,'status','--porcelain','--untracked-files=all')
 assert git(r,'ls-tree','-r','HEAD','--',*CLOSURE)==git(r,'ls-tree','-r',TEST,'--',*CLOSURE)
 delta=git(r,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert delta and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r76-','scripts/r76-','scripts/verify-r76-'))) for x in delta)
 assert all(H((h/n).read_bytes())==sha for n,sha in HELPERS.items())
 return dict(pins,actual_helper=helper,actual_helper_tree=git(r,'rev-parse','HEAD^{tree}').decode().strip(),helper_delta=delta)
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('bind','inputs'),required=True);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--helper');p.add_argument('--helper-dir',type=pathlib.Path);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 if a.phase=='bind':assert not a.helper and not a.helper_dir;result=bind(a.repo)
 else:assert a.helper and a.helper_dir;result=verify(a.repo,a.helper,a.helper_dir)
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
