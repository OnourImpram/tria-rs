#!/usr/bin/env python3
"""Bind a root-approved actual normalized product commit; does not modify source."""
import argparse, hashlib, json, pathlib, subprocess
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='042bf7c56f2f27e3ab9621a4dc979e3dc6dccc7f'
BASE_TREE='086418123a95bc12842c2067e6c64dfe74f598d8'
TEST='83f50fac3d87320e7d33f4b38a6668b9a54afab0'
TEST_TREE='e040e9f7cfc4d60a2d04212b218f2bb2054ac347'
PATHS=('crates/tria-scene/src/query.rs','crates/tria-scene/src/scene.rs','crates/tria-scene/tests/r70_scene_authored_metadata.rs','docs/SCENE_AND_ANIMATION.md')
def git(repo,*a):
 return subprocess.check_output(['git','-C',str(repo),*a])
def inventory(repo,commit):
 return {p:{'sha256':H(git(repo,'show',commit+':'+p)),'blob':git(repo,'rev-parse',commit+':'+p).decode().strip()} for p in PATHS}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--product',required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 c=git(a.repo,'rev-parse',a.product+'^{commit}').decode().strip()
 assert git(a.repo,'rev-parse',BASE+'^{tree}',TEST+'^{tree}').decode().splitlines()==[BASE_TREE,TEST_TREE]
 for ancestor in (BASE,TEST):subprocess.run(['git','-C',str(a.repo),'merge-base','--is-ancestor',ancestor,c],check=True)
 pins=inventory(a.repo,c)
 assert pins[PATHS[0]]!=inventory(a.repo,TEST)[PATHS[0]] and pins[PATHS[1]]!=inventory(a.repo,TEST)[PATHS[1]]
 a.out.write_text(json.dumps({'accepted_main':BASE,'accepted_tree':BASE_TREE,'test_only':TEST,'test_only_tree':TEST_TREE,'product':c,'product_tree':git(a.repo,'rev-parse',c+'^{tree}').decode().strip(),'files':pins},sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
