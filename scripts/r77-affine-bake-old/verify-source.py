#!/usr/bin/env python3
"""Bind R77 old affine orientation scope to accepted main + exact combined test-only source."""
import argparse,hashlib,json,pathlib,re,subprocess
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='e49421299acf045a49c0c4cb439e5ef04e20bbf7';BASE_TREE='6c0ead82cf1b24d18a8de014d54bfc0d5c090bf6'
TEST='2e391e6c66dba52570a9d27afa7ab7ee95acef8a';TEST_TREE='b22202b6c3970cd533a9db6e6d639b03d819b934'
CLOSURE=('Cargo.toml','Cargo.lock','crates/tria-math','crates/tria-geometry')
BASE_CLOSURE='c719e503d08a0aa2d5bca9643e3f205d4e57544961abcb286f8adc3182330b9b'
TEST_CLOSURE='813e063985771c14301d404fc6aa17505ee871c8b26de100cd78d78cae489969'
FIXTURE='crates/tria-geometry/tests/r77_reflected_affine_bake.rs'
FIXTURE_SHA='a29deffb3983d2e59ecdd7ea9fc69d5fba48bf87888f5791ad8f01c47ca74729'
SOURCE_PINS={
 'crates/tria-geometry/src/tools.rs':'6f6abead9b7cfed0f14f4b46236ed03c0aa9f47ff3ff2ef2900552f2645d08b5',
 'crates/tria-math/src/mat4.rs':'e517ff52b4aa664b7c8f0e74dbd45b4b0fe5298cf7716b3edcbb2feb5a805296',
 'crates/tria-math/src/vec3.rs':'d5929c091070495c80bb399a8060d02057e47697b08b1d4dc57bf5c931842629',
 'docs/POSITION_MORPH_AFFINE_BAKE.md':'e48d3e79a82d3a71b9a7a4b7538aae0ab92732f4c5cfe73d2ac8355ed715c1a6',
}
HELPERS={
 'affine-oracle.py':'36fca93b9ad585022ca3a2d3f38c248a8b1cae4f7d7c1f1947a191a30bd14dbd',
 'analytic.json':'20155307cb1aad5afd4f9988f0106ab6f5544e16f4452e44e53f66b97516593e',
 'run-r77-affine.sh':'b53318351c392ae9682d91f0d85ededb37e0bccef916e455ae74197ae4c10cc6',
 'verify-affine.py':'babeb6cb8b06d92dbe5a18f14cb6675d5c90625ffb7a97ec86ce37622cc4e734',
 'verify-r188-affine.mjs':'1448084374b122e7271e0cf9c0eee0e8483ae082f9470c5abe698f0266fbee58',
}
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a])
def parents(r,c):return git(r,'show','-s','--format=%P',c).decode().split()
def bind(r):
 assert all(re.fullmatch('[0-9a-f]{40}',x or '') for x in (BASE,BASE_TREE,TEST,TEST_TREE)),'unbound canonical R77'
 assert git(r,'rev-parse',BASE+'^{tree}',TEST+'^{tree}').decode().splitlines()==[BASE_TREE,TEST_TREE] and parents(r,TEST)==[BASE]
 old=git(r,'ls-tree','-r',BASE,'--',*CLOSURE);new=git(r,'ls-tree','-r',TEST,'--',*CLOSURE)
 assert len(old.splitlines())==78 and H(old)==BASE_CLOSURE and len(new.splitlines())==79 and H(new)==TEST_CLOSURE
 assert set(old.splitlines())<set(new.splitlines())
 delta=git(r,'diff','--name-status',BASE,TEST,'--',*CLOSURE).decode().splitlines();assert delta==['A\t'+FIXTURE]
 pins={}
 for n,sha in SOURCE_PINS.items():
  b=git(r,'show',BASE+':'+n);assert H(b)==sha and b==git(r,'show',TEST+':'+n)
  pins[n]=dict(bytes=len(b),sha256=sha,blob=git(r,'rev-parse',BASE+':'+n).decode().strip())
 f=git(r,'show',TEST+':'+FIXTURE);assert H(f)==FIXTURE_SHA
 return dict(accepted=BASE,accepted_tree=BASE_TREE,test_only=TEST,test_only_tree=TEST_TREE,accepted_closure_entries=78,accepted_closure_sha256=BASE_CLOSURE,test_closure_entries=79,test_closure_sha256=TEST_CLOSURE,geometry_delta=delta,source_pins=pins,fixture=dict(path=FIXTURE,bytes=len(f),sha256=FIXTURE_SHA,blob=git(r,'rev-parse',TEST+':'+FIXTURE).decode().strip()))
def verify(r,helper,h):
 assert h.resolve()==(r/'scripts/r77-affine-bake-old').resolve()
 identity=bind(r);assert identity==json.loads((h/'test-only-source-pins.json').read_bytes())
 assert git(r,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}').decode().splitlines()==[helper,TEST,TEST_TREE] and parents(r,'HEAD')==[TEST]
 assert not git(r,'status','--porcelain','--untracked-files=all')
 assert git(r,'ls-tree','-r','HEAD','--',*CLOSURE)==git(r,'ls-tree','-r',TEST,'--',*CLOSURE)
 diff=git(r,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r77-','scripts/r77-','scripts/verify-r77-'))) for x in diff)
 assert all(H((h/n).read_bytes())==s for n,s in HELPERS.items())
 return dict(identity,actual_helper=helper,actual_helper_tree=git(r,'rev-parse','HEAD^{tree}').decode().strip(),helper_delta=diff)
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('bind','inputs'),required=True);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--helper');p.add_argument('--helper-dir',type=pathlib.Path);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 if a.phase=='bind':assert not a.helper and not a.helper_dir;result=bind(a.repo)
 else:assert a.helper and a.helper_dir;result=verify(a.repo,a.helper,a.helper_dir)
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
