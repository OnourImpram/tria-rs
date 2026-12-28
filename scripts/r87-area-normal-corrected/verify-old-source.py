#!/usr/bin/env python3
"""R87 native old proof source closure. Bind only after accepted main/canonical."""
import hashlib,json,os,pathlib,re,subprocess,sys
if not __debug__: raise RuntimeError('strict assertions required')
BASE='92d12cbbfe4c77533b3a1467ae7dcac908418f69'
BASE_TREE='713be7e1139f384a3cbd9c2cfbd5a901301d721b'
CANONICAL='29de6b10a490806515af308d08c1f45a199c6707'
CANONICAL_TREE='b8ec40f58e573b6f1b6355322b6727271290923e'
SOURCE_ROOTS=('Cargo.toml','Cargo.lock','crates/tria-geometry','crates/tria-math')
BASE_CLOSURE='ad8a72524f2864df741b7756c707d0fe557aad8643cc12c1124ef17e3dea5eeb'
CANONICAL_CLOSURE='e293df3e988bb76c07d0e182662db04fd2fb1de288d664390a9b7970f48ee257'
FIXTURE='crates/tria-geometry/tests/r87_area_normal_residual.rs'
FIXTURE_SHA='4f8eb4fa1da7e252c636cfb6aa011a8748cf5eb00d8c4a46c200778505f49ed1'
FIXTURE_BLOB='d2937663e9423b178facc30d7c4caae603afaf55'
PINS={
 'Cargo.toml':(409,'40d23f0908e022d88821d94be07b4c805246f71b4358eb57933e17b0f456fe98'),
 'Cargo.lock':(17103,'593944c9e1b037bc7d32510d94cb721e4a6ccd524083fb1f27b31407c152e422'),
 'crates/tria-geometry/Cargo.toml':(281,'32fee19d4108b2d25345c154d7b0533d8ad7de89f771acda94acf8a3430054bf'),
 'crates/tria-geometry/src/mesh.rs':(30113,'c438b6dbc3b22a57106aa6fcebdbf0f676bef622bd2710702f9a4f47fc67b040'),
 'crates/tria-geometry/tests/r60_base_normals.rs':(6308,'8492fbdb0d7ac0df4382a83e9ba6379f355ec56e8d15b0ed1064493378df0375'),
 'crates/tria-geometry/tests/r60_base_normals_legacy.rs':(2748,'54fa5224207818f5640802e93994c27efdd0d3ed9826a47ed51f22d8300f5d3a'),
 'crates/tria-geometry/tests/r60_normal_support/mod.rs':(6867,'1fa7868e4b15f62639b030db46d87c3fa4850f0ec311a6d4da63f6aa1076035e'),
 'docs/RECOMPUTED_SMOOTH_NORMALS.md':(3000,'60e4090a1534c47ecf10d18f0549312607441bf6d84e1340b1963dc10a3ca2b7'),
}
H=lambda b:hashlib.sha256(b).hexdigest()
R=lambda b:{'bytes':len(b),'sha256':H(b)}
def git(repo,*a):
    return subprocess.check_output(['git','-C',str(repo),*a])
def identity(repo,c):
    lines=git(repo,'show','-s','--format=%H%n%T%n%P',c).decode().splitlines()
    assert len(lines)==3
    return dict(commit=lines[0],tree=lines[1],parents=lines[2].split())
def closure(repo,c):
    return git(repo,'ls-tree','-r',c,'--',*SOURCE_ROOTS)
def predict(repo,base):
    old=closure(repo,base)
    assert len(old.splitlines())==88 and H(old)==BASE_CLOSURE
    assert not git(repo,'ls-tree',base,'--',FIXTURE)
    rows=old.splitlines(keepends=True)+[f'100644 blob {FIXTURE_BLOB}\t{FIXTURE}\n'.encode()]
    result=b''.join(sorted(rows,key=lambda s:s.split(b'\t',1)[1]))
    assert len(result.splitlines())==89 and H(result)==CANONICAL_CLOSURE
    for p,(n,h) in PINS.items():
        assert R(git(repo,'show',base+':'+p))=={'bytes':n,'sha256':h}
    return result
def bound(repo,helper):
    assert all(re.fullmatch('[a-f0-9]{40}',c) for c in (BASE,BASE_TREE,CANONICAL,CANONICAL_TREE,helper))
    b=identity(repo,BASE);c=identity(repo,CANONICAL);h=identity(repo,helper)
    assert b['commit']==BASE and b['tree']==BASE_TREE
    assert c==dict(commit=CANONICAL,tree=CANONICAL_TREE,parents=[BASE])
    assert h['commit']==helper and h['parents']==[CANONICAL]
    assert git(repo,'rev-parse','HEAD').decode().strip()==helper
    assert not git(repo,'status','--porcelain','--untracked-files=no')
    old=closure(repo,BASE);expected=predict(repo,BASE)
    assert closure(repo,CANONICAL)==closure(repo,helper)==expected
    assert git(repo,'diff','--name-status',BASE,CANONICAL,'--',*SOURCE_ROOTS)==f'A\t{FIXTURE}\n'.encode()
    assert not git(repo,'diff','--name-status',CANONICAL,helper,'--',*SOURCE_ROOTS)
    file=git(repo,'show',CANONICAL+':'+FIXTURE)
    assert R(file)=={'bytes':15059,'sha256':FIXTURE_SHA}
    assert git(repo,'rev-parse',CANONICAL+':'+FIXTURE).decode().strip()==FIXTURE_BLOB
    assert git(repo,'show',helper+':'+FIXTURE)==file
    assert (pathlib.Path(repo)/FIXTURE).read_bytes()==file
    for p,(n,digest) in PINS.items():
        rb=git(repo,'show',BASE+':'+p)
        assert R(rb)=={'bytes':n,'sha256':digest}
        assert git(repo,'show',CANONICAL+':'+p)==rb==git(repo,'show',helper+':'+p)==(pathlib.Path(repo)/p).read_bytes()
    delta=git(repo,'diff','--name-status',CANONICAL,helper).decode().splitlines()
    assert delta and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('scripts/r87-','scripts/verify-r87-','.github/workflows/r87-'))) for x in delta)
    return dict(classification='R87_exact_old_source_only',base=b,canonical=c,helper=h,
        base_projection={'entries':len(old.splitlines()),'sha256':H(old)},
        canonical_and_helper_projection={'entries':len(expected.splitlines()),'sha256':H(expected)},
        fixture=dict(path=FIXTURE,blob=FIXTURE_BLOB,**R(file)),unchanged_pins={p:{'bytes':n,'sha256':s} for p,(n,s) in sorted(PINS.items())},
        helper_only_delta=delta)
if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[1]=='--predict':
        r=predict(sys.argv[2],sys.argv[3])
        print(json.dumps(dict(classification='source_only_prospective_prediction_not_runtime',entries=len(r.splitlines()),sha256=H(r)),sort_keys=True,indent=2))
    else:
        assert len(sys.argv)==3
        print(json.dumps(bound(pathlib.Path(sys.argv[1]).resolve(),sys.argv[2]),sort_keys=True,indent=2))
