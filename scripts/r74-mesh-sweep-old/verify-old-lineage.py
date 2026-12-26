#!/usr/bin/env python3
"""Fail-closed exact old mesh-sweep helper source lineage."""
import argparse,hashlib,json,pathlib,re,subprocess
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='5e122ade9efb7abe5ef9bd2a938e724250654223';BASE_TREE='8d645586dd5270f3a0ac2424be136fc445060fb7'
CLOSURE=('Cargo.toml','Cargo.lock','crates/tria-physics','crates/tria-math','crates/tria-scene','crates/tria-geometry')
PRIOR_SHA='cc9cc10fc578fb3f335f7bd01c7279f712c1e45b2918c9f58136893fff25c6ea'
FIXTURES={
 'crates/tria-physics/tests/r74_mesh_sweep_desired.rs':('664b622efa4c9c9b0728a60489a75c7385454ac4',9424,'e629ee7368f552186cee5988668ead101da8d74176035b880bf1d25d6ca643a2'),
 'crates/tria-physics/tests/r74_mesh_sweep_legacy.rs':('bcd9e21c4038f42c3e4e8be13ddf2055dee1932f',3119,'dd24e6486d28e19a1d6127824e238040dcafb2ea842a87c157ddfc8926607c02'),
 'crates/tria-physics/tests/r74_mesh_sweep_support/mod.rs':('da4b9e7d5857301b4cdfa55cf201c5a33c4fbd9e',6226,'f4d04ddadeee1f2b8f0a054a24fe54affd88435e706eed7df62cf40aa6b74de4')
}
HELPERS={'mesh-sweep-oracle.py':'f4f7f9cc6669b088949037162680941e345d2ed0e895b635db77a5902d98f8c1','verify-r74-mesh-sweep.py':'0043fa3c60d411c03b4abcb8bfc88d71808596686e7aa6881080d94dfa4b35e4','run-r74-mesh-sweep.sh':'286f8deec8202dc192e759dd82c92a2f6814c644cf1f46b6d349090b1b11d2ce'}
def git(repo,*a):return subprocess.check_output(['git','-C',str(repo),*a])
def bind(repo,test):
 assert re.fullmatch(r'[0-9a-f]{40}',test)
 tree=git(repo,'rev-parse',test+'^{tree}').decode().strip()
 assert git(repo,'show','-s','--format=%P',test).decode().split()==[BASE]
 assert git(repo,'rev-parse',BASE+'^{tree}').decode().strip()==BASE_TREE
 prior=git(repo,'ls-tree','-r',BASE,'--',*CLOSURE);cur=git(repo,'ls-tree','-r',test,'--',*CLOSURE)
 assert len(prior.splitlines())==157 and H(prior)==PRIOR_SHA
 assert len(cur.splitlines())==160 and set(prior.splitlines())<set(cur.splitlines())
 assert set(git(repo,'diff','--name-only','--diff-filter=A',BASE,test,'--',*CLOSURE).decode().splitlines())==set(FIXTURES)
 rows={}
 for path,(blob,size,sha) in FIXTURES.items():
  b=git(repo,'show',test+':'+path)
  assert (git(repo,'rev-parse',test+':'+path).decode().strip(),len(b),H(b))==(blob,size,sha)
  rows[path]={'blob':blob,'bytes':size,'sha256':sha}
 return {'accepted':BASE,'accepted_tree':BASE_TREE,'test_only':test,'test_only_tree':tree,'prior_dependency_closure_entries':157,'prior_dependency_closure_sha256':PRIOR_SHA,'current_dependency_closure_entries':160,'current_dependency_closure_sha256':H(cur),'fixtures':rows}
def inputs(repo,helper,hd):
 pins=json.loads((hd/'current-pins.json').read_bytes())
 assert bind(repo,pins['test_only'])==pins
 assert git(repo,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}','HEAD~2','HEAD~2^{tree}').decode().splitlines()==[helper,pins['test_only'],pins['test_only_tree'],BASE,BASE_TREE]
 assert git(repo,'show','-s','--format=%P','HEAD').decode().split()==[pins['test_only']]
 assert not git(repo,'status','--porcelain','--untracked-files=no')
 assert git(repo,'ls-tree','-r','HEAD','--',*CLOSURE)==git(repo,'ls-tree','-r',pins['test_only'],'--',*CLOSURE)
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r74-','scripts/r74-','scripts/verify-r74-'))) for x in diff),diff
 assert all(H((hd/n).read_bytes())==sha for n,sha in HELPERS.items())
 return {**pins,'actual_helper':helper,'actual_helper_tree':git(repo,'rev-parse','HEAD^{tree}').decode().strip(),'helper_only_delta':diff}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('bind','inputs'),required=True);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--test');p.add_argument('--helper');p.add_argument('--helper-dir',type=pathlib.Path);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 if a.phase=='bind':assert a.test and not a.helper and not a.helper_dir;result=bind(a.repo,a.test)
 else:assert a.helper and a.helper_dir and not a.test;result=inputs(a.repo,a.helper,a.helper_dir)
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
