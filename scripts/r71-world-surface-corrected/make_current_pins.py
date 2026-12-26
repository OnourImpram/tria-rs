#!/usr/bin/env python3
"""Bind exact root normalized product to the corrected owner proof."""
import argparse,hashlib,json,pathlib,subprocess
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='ae342d6f644eae3ef43e2767bb369f26e3e54556';BASE_TREE='4edae9efadc62cfbaf841abb26247d7116b969e6'
TEST='5e06d1cb5979f8d8a77f642a133db3b4bd663ca4';TEST_TREE='cb95479883a3ec3360e9d04d59d655f642b135e6'
# The separately admitted historical old original remains on V1; only Studio
# changed in test-source V3 and these original world fixture bytes are pinned.
OLD_FIXTURE={
 'crates/tria-geometry/tests/r71_world_surface_desired.rs':'b2db48c3f8c7c7edc01589fac03df4b5b44db40ab05326c295cf3d7cbc72e557',
 'crates/tria-geometry/tests/r71_world_surface_legacy.rs':'a649aa8e2328f473312a6ebe620d15fe7385195e15bef436c0341f07780b95b4',
 'crates/tria-geometry/tests/r71_world_surface_support/mod.rs':'90f80661b462b5820749276de0b86f2efc44c3042405daddf38e586e1adeb5de'}
# Actual root formatter observed only these two fixture layout changes; the
# world implementation and support remained byte exact.
NORMALIZED_FIXTURE={**OLD_FIXTURE,
 'crates/tria-geometry/tests/r71_world_surface_desired.rs':'3f891dd28b19c759f3b3cb04d64d8b940c3c79ba27b1c5c8fa5fb33afadce4c4',
 'crates/tria-geometry/tests/r71_world_surface_legacy.rs':'4a3f42f3112b545d7cced027cb3fab5ba4bcca3ed7b60e7266040bd11b3074ad'}
PATHS=('crates/tria-geometry/src/bvh/closest_surface.rs','crates/tria-geometry/src/bvh.rs','crates/tria-geometry/src/lib.rs','docs/LOCAL_CLOSEST_SURFACE_POINT.md','crates/tria-geometry/tests/r71_world_surface_desired.rs','crates/tria-geometry/tests/r71_world_surface_legacy.rs','crates/tria-geometry/tests/r71_world_surface_support/mod.rs')
CLOSURE=('Cargo.toml','Cargo.lock','crates/tria-geometry','crates/tria-math')
def git(repo,*a):return subprocess.check_output(['git','-C',str(repo),*a])
def inventory(repo,c):return {p:{'blob':git(repo,'rev-parse',c+':'+p).decode().strip(),'sha256':H(git(repo,'show',c+':'+p))} for p in PATHS}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--product',required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 c=git(a.repo,'rev-parse',a.product+'^{commit}').decode().strip()
 assert git(a.repo,'rev-parse',BASE+'^{tree}',TEST+'^{tree}').decode().splitlines()==[BASE_TREE,TEST_TREE]
 assert git(a.repo,'show','-s','--format=%P',c).decode().strip()==TEST
 assert git(a.repo,'show','-s','--format=%P',TEST).decode().strip()==BASE
 assert all(H(git(a.repo,'show',TEST+':'+p))==sha for p,sha in OLD_FIXTURE.items())
 assert all(H(git(a.repo,'show',c+':'+p))==sha for p,sha in NORMALIZED_FIXTURE.items())
 assert 'closest_surface_point_world' in git(a.repo,'show',c+':'+PATHS[0]).decode()
 inv=inventory(a.repo,c);closure=git(a.repo,'ls-tree','-r',c,'--',*CLOSURE)
 a.out.write_text(json.dumps({'accepted':BASE,'accepted_tree':BASE_TREE,'test_only':TEST,'test_only_tree':TEST_TREE,'product':c,'product_tree':git(a.repo,'rev-parse',c+'^{tree}').decode().strip(),'files':inv,'closure_entries':len(closure.splitlines()),'closure_sha256':H(closure)},sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
