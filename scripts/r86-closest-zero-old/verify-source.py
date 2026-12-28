#!/usr/bin/env python3
"""R86 exact scoped source guard; bind only after canonical test-only commit."""
import hashlib,json,os,pathlib,re,subprocess
if not __debug__:raise RuntimeError("strict assertions mandatory")
ROOT=pathlib.Path.cwd().resolve();HERE=pathlib.Path(__file__).resolve().parent
BASE='3f928c115d7b200ce60cceada805025ab216a18b';BASE_TREE='e3b972e1166dc280f12ffde8afb1cb370a3fd9de'
BASE_PARENTS=['457442ffcc8a72b912d4af3f8e7e06dae65bce15','c2d42d4e6e871c82bc74562dc7c72578aa0501f8']
CANON='fcd97a0697c7ab134dd668456ab0715a26687915';CANON_TREE='32c810e002afdd05c056697ace9c76b45eb68275'
FIXTURE='crates/tria-geometry/tests/r86_closest_surface_exact_zero.rs'
ROOTS=['Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml','crates/tria-geometry','crates/tria-math']
H=lambda b:hashlib.sha256(b).hexdigest()
def git(*args):return subprocess.check_output(['git','-C',str(ROOT),*args],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
def parents(ref):
 return [x[7:] for x in git('cat-file','-p',ref).decode().split('\n\n',1)[0].splitlines() if x.startswith('parent ')]
assert all(re.fullmatch('[0-9a-f]{40}',x) for x in (CANON,CANON_TREE))
helper=os.environ['GITHUB_SHA'];assert re.fullmatch('[0-9a-f]{40}',helper)
assert git('rev-parse','HEAD','HEAD^','HEAD~1^{tree}','HEAD~2','HEAD~2^{tree}').decode().splitlines()==[helper,CANON,CANON_TREE,BASE,BASE_TREE]
assert parents('HEAD')==[CANON] and parents(CANON)==[BASE] and parents(BASE)==BASE_PARENTS
assert not git('status','--porcelain','--untracked-files=no')
assert not git('diff','--name-only',BASE_PARENTS[1],BASE)
prior=git('ls-tree','-r',BASE,'--',*ROOTS)
assert len(prior.splitlines())==89 and H(prior)=='543db42882564e7bf7e9d7053b55673fa2b791830e8f74b815248b8f91dc6756'
now=git('ls-tree','-r',CANON,'--',*ROOTS)
assert len(now.splitlines())==90 and now==git('ls-tree','-r','HEAD','--',*ROOTS)
assert git('diff','--name-status',BASE,CANON,'--',*ROOTS).decode().splitlines()==['A\t'+FIXTURE]
delta=git('diff','--name-status',CANON,'HEAD').decode().splitlines()
assert delta and all(len(l.split('\t'))==2 and (l.split('\t')[1]=='.github/workflows/ci.yml' or l.split('\t')[1].startswith(('.github/workflows/r86-','scripts/r86-','scripts/verify-r86-'))) for l in delta)
pins=(HERE/'source-pins.sha256').read_bytes()
wanted={}
for l in pins.decode().splitlines():
 m=re.fullmatch(r'([0-9a-f]{64})  (.+)',l);assert m and m[2] not in wanted
 wanted[m[2]]=m[1]
assert len(wanted)==90 and set(wanted)=={x.split('\t')[1] for x in now.decode().splitlines()}
for p,digest in wanted.items():
 f=ROOT/p;assert f.is_file() and not f.is_symlink() and f.resolve()==f
 data=f.read_bytes();assert H(data)==digest and data==git('show',CANON+':'+p)
 assert p==FIXTURE or data==git('show',BASE+':'+p)
assert wanted[FIXTURE]=='ba21537634bba12c320730bfd250ed60351f394e9add6d7d91322356388ea5e4'
assert wanted['crates/tria-geometry/src/bvh/closest_surface.rs']=='4622316feff8750179aa1a162a2a13f0f302ddb16935e0032046392c20e151c5'
o=(HERE/'expected.json').read_bytes();assert len(o)==99926 and H(o)=='8dee8f431862886de5912c1fac6585082fc385338ea36e4e6a89c61c6f2824fe'
print(json.dumps({'base':BASE,'base_tree':BASE_TREE,'canonical':CANON,'canonical_tree':CANON_TREE,'actual_helper':helper,'actual_helper_tree':git('rev-parse','HEAD^{tree}').decode().strip(),'native_prior_entries':89,'native_prior_sha256':H(prior),'native_current_entries':90,'native_current_sha256':H(now),'source_pin_manifest':H(pins),'fixture_sha256':wanted[FIXTURE],'oracle_sha256':H(o),'source_all_paths_exact':True,'helper_only_delta':delta},sort_keys=True))
