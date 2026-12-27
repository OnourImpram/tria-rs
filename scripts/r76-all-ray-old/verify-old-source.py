#!/usr/bin/env python3
"""Bind R76 test-only source after exact accepted R75 main; no floating refs."""
import argparse,hashlib,json,pathlib,re,subprocess
H=lambda b:hashlib.sha256(b).hexdigest()
BASE_CLOSURE='b261e12b02eb760a526f03a09851296e32695fd52fd5c9c27b778355e12eb6ed'
CLOSURE=('Cargo.toml','Cargo.lock','crates/tria-math','crates/tria-geometry')
FIXTURES={
 'crates/tria-geometry/tests/r76_all_ray_support/mod.rs':'8415dc062bdc515458090e22982081d46b0512baa48de847c2cca34e46c14c72',
 'crates/tria-geometry/tests/r76_all_triangle_ray_legacy.rs':'ec141e9aea7e1f6abe57e67d443b6c9d8eb02e75d8d4197436b63b2c7452f0f7',
 'crates/tria-geometry/tests/r76_all_triangle_ray_desired.rs':'eca47e2aaad78dd4f0658189de31e24dbbb137ea31e2af2c3bd2c3bf3314840c',
}
HELPER_FILES={
 'all-ray-oracle.py':'7c9bba7f83e44aa08d37f266dc3cc4a15d28bce85cdf0fa6d3748ceccd91af26',
 'analytic.json':'b0ddf8216e0e0dbd1ae3b59fbcc3dbbf79305ccb3669ff3bf52b297882fe2a0b',
 'run-r76-all-ray.sh':'a7e3b84b75065e440616b56dc7ad7a28aaf6c06f6e45196c04b4196173bff7bb',
 'verify-all-ray.py':'3f0b0bbd3147a2a9bc668fcd98caac7f2fd71c5dbdcb0d1474397c9275ba3c5e',
 'verify-r188-all-ray.mjs':'aff08dc3a3ee99a897405d8782800c4baed8b54fe7b7eb75bd259ffc5d3e50f0',
}
BASE='bc8082719da9b2deb2783336d0fc2f43494197af';BASE_TREE='da3490daade4c8552a3a8308cceedd94adedd483';TEST='a5a865a1052fef64a7c505fbda098dedaf4d0653';TEST_TREE='14c53ff74ad55ea33d7cc46d821b01d5c5a4634a' # exact root binds after acceptance
def git(r,*args):return subprocess.check_output(['git','-C',str(r),*args])
def parent(repo,source):return git(repo,'show','-s','--format=%P',source).decode().split()
def bind(repo):
 assert all(re.fullmatch('[0-9a-f]{40}',x or '') for x in (BASE,BASE_TREE,TEST,TEST_TREE)), 'unbound R76 helper'
 assert git(repo,'rev-parse',BASE+'^{commit}',BASE+'^{tree}',TEST+'^{commit}',TEST+'^{tree}').decode().splitlines()==[BASE,BASE_TREE,TEST,TEST_TREE] and parent(repo,TEST)==[BASE]
 old=git(repo,'ls-tree','-r',BASE,'--',*CLOSURE);new=git(repo,'ls-tree','-r',TEST,'--',*CLOSURE)
 assert len(old.splitlines())==69 and H(old)==BASE_CLOSURE
 # Other root test-only fixtures may also be added. Existing geometry and
 # math source is byte-identical; no production changes before this proof.
 assert set(old.splitlines())<=set(new.splitlines())
 delta=git(repo,'diff','--name-status',BASE,TEST,'--',*CLOSURE).decode().splitlines()
 assert all(x.startswith('A\tcrates/tria-geometry/tests/') or x.startswith('A\tcrates/tria-math/tests/') for x in delta)
 assert {'A\t'+n for n in FIXTURES}<=set(delta)
 files={}
 for n,wanted in FIXTURES.items():
  b=git(repo,'show',TEST+':'+n);assert H(b)==wanted
  files[n]={'bytes':len(b),'sha256':H(b),'blob':git(repo,'rev-parse',TEST+':'+n).decode().strip()}
 return dict(accepted=BASE,accepted_tree=BASE_TREE,test_only=TEST,test_only_tree=TEST_TREE,accepted_dependency_closure_entries=69,accepted_dependency_closure_sha256=BASE_CLOSURE,test_dependency_closure_entries=len(new.splitlines()),test_dependency_closure_sha256=H(new),closure_delta=delta,fixtures=files)
def verify(repo,helper,hd):
 pins=json.loads((hd/'test-only-source-pins.json').read_bytes());assert pins==bind(repo)
 assert git(repo,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}','HEAD~2','HEAD~2^{tree}').decode().splitlines()==[helper,TEST,TEST_TREE,BASE,BASE_TREE] and parent(repo,'HEAD')==[TEST]
 assert not git(repo,'status','--porcelain','--untracked-files=all')
 assert git(repo,'ls-tree','-r','HEAD','--',*CLOSURE)==git(repo,'ls-tree','-r',TEST,'--',*CLOSURE)
 d=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines();assert d and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r76-','scripts/r76-','scripts/verify-r76-'))) for x in d)
 assert all(H((hd/n).read_bytes())==h for n,h in HELPER_FILES.items())
 return dict(pins,actual_helper=helper,actual_helper_tree=git(repo,'rev-parse','HEAD^{tree}').decode().strip(),helper_only_delta=d)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('bind','inputs'),required=True);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--helper');p.add_argument('--helper-dir',type=pathlib.Path);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 if a.phase=='bind':assert not a.helper and not a.helper_dir;result=bind(a.repo)
 else:assert a.helper and a.helper_dir;result=verify(a.repo,a.helper,a.helper_dir)
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
