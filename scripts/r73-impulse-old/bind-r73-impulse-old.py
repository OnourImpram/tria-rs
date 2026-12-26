#!/usr/bin/env python3
"""Bind R73 exact accepted, combined test-only and temporary helper sources."""
import argparse,hashlib,json,pathlib,re,subprocess
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='35883656d2d52ea254f0543942811adbe2f772d0'
BASE_TREE='d7e97a46b1fe3a4027ec49dd830ad59256a9b29a'
CLOSURE=('Cargo.toml','Cargo.lock','crates/tria-physics','crates/tria-geometry','crates/tria-math','crates/tria-scene')
FIXTURES={
 'crates/tria-physics/tests/r73_impulse_support/mod.rs':'446d9378c223bfe8e287bd10144b6f4ae1bd7bd993664ba7371eac9c22992492',
 'crates/tria-physics/tests/r73_offcenter_impulse_desired.rs':'de782cbcc3c84943646bcc796a34bcc3aba77a82f1a1887e6b376a259edd4ad7',
 'crates/tria-physics/tests/r73_offcenter_impulse_legacy.rs':'3fcb8adafba97a5bae3eedfd090e0177d034e71209cf98d79dd77a79aa26396b',
}
HELPERS={'impulse-oracle.py':'15a3ef082369ff0ac6b3211d3a83267698846c1cd497963ff262e4ca4d3320ac','verify-r73-impulse.py':'98256cf5253d256d60f43ee7ca2c19b09cecc11500b7d3ca3aacb28e87c34b33','run-r73-impulse.sh':'f459cc08f7d9f4d47300fe08e9a1ecc709113364380bbc9f8bc666044d7f62ef'}
def git(repo,*args):return subprocess.check_output(['git','-C',str(repo),*args])
def source_rows(repo,ref):
 raw=git(repo,'ls-tree','-r',ref,'--',*CLOSURE);rows={}
 for r in raw.splitlines():
  spec,name=r.decode().split('\t',1);assert name not in rows;rows[name]=spec
 return raw,rows
def bind(repo,test,test_tree):
 assert re.fullmatch(r'[0-9a-f]{40}',test) and re.fullmatch(r'[0-9a-f]{40}',test_tree)
 assert git(repo,'rev-parse',BASE+'^{tree}',test+'^{tree}').decode().splitlines()==[BASE_TREE,test_tree]
 assert git(repo,'show','-s','--format=%P',test).decode().split()==[BASE]
 old,o=source_rows(repo,BASE);new,n=source_rows(repo,test)
 # Old complete dependency closure unchanged; combined test-only may add
 # unrelated exact tests inside an already verified geometry/math/scene crate.
 assert all(n.get(k)==v for k,v in o.items())
 added=set(n)-set(o)
 assert set(FIXTURES)<=added and all(re.fullmatch(r'crates/tria-(?:physics|geometry|math|scene)/tests/.+',p) for p in added)
 assert {p for p in added if p.startswith('crates/tria-physics/')}==set(FIXTURES)
 rows={}
 for p,sha in FIXTURES.items():
  raw=git(repo,'show',test+':'+p);assert H(raw)==sha
  rows[p]={'sha256':sha,'bytes':len(raw),'blob':git(repo,'rev-parse',test+':'+p).decode().strip()}
 assert git(repo,'rev-parse',test+':crates/tria-physics/src/lib.rs').decode().strip()=='dc875e89d5a491f01280796f8c19375dd137c068'
 return {'accepted':BASE,'accepted_tree':BASE_TREE,'test_only':test,'test_only_tree':test_tree,'accepted_dependency_closure_entries':len(o),'accepted_dependency_closure_sha256':H(old),'test_dependency_closure_entries':len(n),'test_dependency_closure_sha256':H(new),'added_exact_test_paths_in_closure':sorted(added),'fixtures':rows}
def verify(repo,helper,hd):
 pin=json.loads((hd/'source-pins.json').read_bytes());test=pin['test_only'];test_tree=pin['test_only_tree']
 assert bind(repo,test,test_tree)==pin
 assert git(repo,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}','HEAD~2','HEAD~2^{tree}').decode().splitlines()==[helper,test,test_tree,BASE,BASE_TREE]
 assert git(repo,'show','-s','--format=%P','HEAD').decode().split()==[test]
 assert not git(repo,'status','--porcelain','--untracked-files=no')
 assert source_rows(repo,'HEAD')==source_rows(repo,test)
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(l.split('\t'))==2 and (l.split('\t')[1]=='.github/workflows/ci.yml' or l.split('\t')[1].startswith(('.github/workflows/r73-','scripts/r73-','scripts/verify-r73-'))) for l in diff),diff
 assert all(H((hd/n).read_bytes())==sha for n,sha in HELPERS.items())
 return {**pin,'actual_helper':helper,'actual_helper_tree':git(repo,'rev-parse','HEAD^{tree}').decode().strip(),'helper_only_delta':diff}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('bind','verify'),required=True);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--test');p.add_argument('--test-tree');p.add_argument('--helper');p.add_argument('--helper-dir',type=pathlib.Path);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 if a.phase=='bind':assert a.test and a.test_tree and not a.helper and not a.helper_dir;result=bind(a.repo,a.test,a.test_tree)
 else:assert a.helper and a.helper_dir and not a.test and not a.test_tree;result=verify(a.repo,a.helper,a.helper_dir)
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
