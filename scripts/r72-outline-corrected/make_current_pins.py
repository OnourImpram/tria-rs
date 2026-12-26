#!/usr/bin/env python3
"""Future root-normalized source binder for the R72 corrected native outline owner proof."""
import argparse,hashlib,json,pathlib,re,subprocess
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='041c4a354b95fb56969fc8fb5ebc4992c8689754';BASE_TREE='29e5caf04d22921650b47f0b8840fa7924159c11'
TEST='0a507219d79b7b5b16eea2b588d21fd1165615c2';TEST_TREE='c75ba58e6e47a09d49b376b093afcbae6341f95e'
CLOSURE=('Cargo.toml','Cargo.lock','crates/tria-geometry','crates/tria-math')
PRIOR_CLOSURE='b7c37f6074592168cdb0f2d7e62ce8441d5e9af5a6bfcd8d9d887ee08b12baad'
TEST_CLOSURE='333b80da1ec998e9df0778959e23563f995436daac4dfb4bd7743d1c6dde3eb2'
FIXTURES={
 'crates/tria-geometry/tests/r72_outline_legacy.rs':'97f85ca4fd248c381aae103b76025685cd82fd063057d063b3fb9f5a7aff0f67',
 'crates/tria-geometry/tests/r72_outline_desired.rs':'02b6013c960ea7091de6ced3947d8600e0249a86e1f76f75cd9ab208ab133fd4',
 'crates/tria-geometry/tests/r72_outline_support/mod.rs':'0695c3d12fb8d3220653e5807fc63d2728c8570794bb433b706139b828f9ae5d'}
SOURCE='crates/tria-geometry/src/tools.rs';DOC='docs/ROBUST_MESH_OUTLINE.md'
PATHS=(SOURCE,DOC,*FIXTURES)
# Exact actual ten successful fmt/check exit original, root formatter
# four geometry file rows independently reviewed (layout/trailing comma).
NORMALIZED={
 SOURCE:'6f6abead9b7cfed0f14f4b46236ed03c0aa9f47ff3ff2ef2900552f2645d08b5',
 DOC:'e5b20d90c5933585c11bdbedf86ac1d2ae12b0e923f89b8aa3ceab7db2e6bebd',
 'crates/tria-geometry/tests/r72_outline_legacy.rs':'76de19218eb3d382dda246ff07146854d74dd8a1707121f1a7651325aa195127',
 'crates/tria-geometry/tests/r72_outline_desired.rs':'7962897d54f76828b95cce397e5e659d4a7643e23b888dc9228e7a7dd1d46a62',
 'crates/tria-geometry/tests/r72_outline_support/mod.rs':'3532db24de3f09b898fd1c1ef8ecfa99e7fbb174266962a22018f32a475ae9b7'}
def git(repo,*a):return subprocess.check_output(['git','-C',str(repo),*a])
def inventory(repo,commit):
 return {p:{'blob':git(repo,'rev-parse',commit+':'+p).decode().strip(),'sha256':H(git(repo,'show',commit+':'+p))} for p in PATHS}
def bind(repo,product):
 assert re.fullmatch(r'[a-f0-9]{40}',product)
 assert git(repo,'rev-parse',product+'^{commit}',BASE+'^{tree}',TEST+'^{tree}').decode().splitlines()==[product,BASE_TREE,TEST_TREE]
 assert git(repo,'show','-s','--format=%P',product).decode().split()==[TEST] and git(repo,'show','-s','--format=%P',TEST).decode().split()==[BASE]
 old=git(repo,'ls-tree','-r',BASE,'--',*CLOSURE);test=git(repo,'ls-tree','-r',TEST,'--',*CLOSURE);current=git(repo,'ls-tree','-r',product,'--',*CLOSURE)
 assert len(old.splitlines())==63 and H(old)==PRIOR_CLOSURE
 assert len(test.splitlines())==len(current.splitlines())==66 and H(test)==TEST_CLOSURE
 assert all(H(git(repo,'show',TEST+':'+p))==h for p,h in FIXTURES.items())
 assert set(git(repo,'diff','--name-only',TEST,product,'--',*CLOSURE).decode().splitlines())<=set((SOURCE,*FIXTURES))
 assert git(repo,'show',product+':'+SOURCE)!=git(repo,'show',TEST+':'+SOURCE)
 assert all(H(git(repo,'show',product+':'+p))==h for p,h in NORMALIZED.items())
 # Root compares the actual formatter-only changes before binding the
 # normalized commit. These exact current fixture bytes are then sealed.
 return {'accepted':BASE,'accepted_tree':BASE_TREE,'test_only':TEST,'test_only_tree':TEST_TREE,'product':product,'product_tree':git(repo,'rev-parse',product+'^{tree}').decode().strip(),'prior_geometry_entries':63,'prior_geometry_sha256':PRIOR_CLOSURE,'test_geometry_entries':66,'test_geometry_sha256':TEST_CLOSURE,'closure_entries':66,'closure_sha256':H(current),'files':inventory(repo,product)}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--product',required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 a.out.write_text(json.dumps(bind(a.repo,a.product),sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
