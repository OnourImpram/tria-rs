"""Exact owning old canonical source closure, separately bound from root guard."""
import os, pathlib, subprocess, hashlib, json
P=pathlib.Path(__file__).resolve().parent
R=pathlib.Path.cwd()
h=lambda b:hashlib.sha256(b).hexdigest()
blob=lambda b:hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
env=os.environ|dict(GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0')
def git(*args):return subprocess.check_output(['git',*args],env=env)
def selected(n):
    return n in ('Cargo.toml','Cargo.lock','rust-toolchain.toml')or n.startswith(('crates/tria-geometry/','crates/tria-math/','scripts/r99-closest-surface-pruning/'))
def rows(ref,disk=False):
    result=[]
    for record in git('ls-tree','-rz',ref).decode().strip('\0').split('\0'):
        meta,n=record.split('\t',1);mode,kind,bid=meta.split()
        if not selected(n):continue
        assert kind=='blob' and mode in ('100644','100755')
        b=git('show',ref+':'+n);assert blob(b)==bid
        if disk:assert (R/n).read_bytes()==b
        result.append(dict(path=n,mode=mode,blob=bid,bytes=len(b),sha256=h(b)))
    return sorted(result,key=lambda x:x['path'])
def parents(ref):
    raw=git('cat-file','commit',ref)
    assert hashlib.sha1(b'commit '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==ref
    return [x[7:].decode()for x in raw.split(b'\n\n',1)[0].splitlines()if x.startswith(b'parent ')]
def verify():
    path=P/'source-pins.json';raw=path.read_bytes();m=json.loads(raw)
    assert m['status']=='BOUND' and m['base']=='e8d8e5d8414bf35f493b0afe686c2fd4e94a31a6'and m['baseTree']=='acf18318eb029c753c62fce635bb7348dee7d4f6'
    c=m['canonical'];head=git('rev-parse','HEAD').decode().strip()
    assert len(c)==len(m['canonicalTree'])==40 and len(m['rootGuardSHA'])==64
    assert git('rev-parse',m['base']+'^{tree}').decode().strip()==m['baseTree']
    assert git('rev-parse',c+'^{tree}').decode().strip()==m['canonicalTree']and parents(c)==[m['base']]
    assert parents(head)==[c] and os.environ.get('GITHUB_SHA')==head
    assert not git('status','--porcelain','--untracked-files=all')
    assert h((R/'scripts/r99-old-root/verify.sh').read_bytes())==m['rootGuardSHA']
    old=rows(m['base']);now=rows(c,True)
    assert old==m['baseRows'] and len(old)==114 and now==m['currentRows'] and len(now)==117
    assert rows(head,True)==now
    om={r['path']:r for r in old};nm={r['path']:r for r in now}
    delta=sorted(n for n in nm if om.get(n)!=nm[n])
    assert not set(om)-set(nm) and delta==m['currentFocusedDelta']==sorted(r['path']for r in m['exactFrozenRows'])
    for f in m['exactFrozenRows']:
        n=f['path'];assert f['mode']==nm[n]['mode']
        assert all(nm[n][k]==v for k,v in f['after'].items())
        if f['status']=='M':assert all(om[n][k]==v for k,v in f['before'].items())
        else:assert f['status']=='A'and n not in om
    p='crates/tria-geometry/src/bvh/closest_surface.rs'
    oldb=git('show',m['base']+':'+p);newb=(R/p).read_bytes()
    declare=b"#[cfg(test)]\nstd::thread_local! {\n    static R99_PROJECTION_COUNT: core::cell::Cell<usize> = const { core::cell::Cell::new(0) };\n}\n\n"
    signature=b"fn closest_on_triangle(vertices: [Wide; 3], query: Wide) -> Option<Candidate> {\n"
    hook=b"    #[cfg(test)]\n    R99_PROJECTION_COUNT.with(|count| count.set(count.get() + 1));\n"
    suffix=b'\n#[cfg(test)]\n#[path = "r99_closest_surface_pruning_tests.rs"]\nmod r99_closest_surface_pruning_tests;\n'
    assert oldb.count(signature)==1 and newb==oldb.replace(signature,declare+signature+hook)+suffix
    assert newb.replace(declare,b'',1).replace(hook,b'',1)[:-len(suffix)]==oldb
    return dict(base=m['base'],baseTree=m['baseTree'],canonical=c,canonicalTree=m['canonicalTree'],helper=head,
        sourcePinSHA=h(raw),baseRows=len(old),currentRows=len(now),focusedBytes=sum(x['bytes']for x in now),
        exactFocusedDelta=delta,exactFrozenRows=m['exactFrozenRows'],testOnlyCounterBeforeOriginalCalleeBody=True)
if __name__=='__main__':print(json.dumps(verify(),indent=2,sort_keys=True))
