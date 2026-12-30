"""Focused old canonical source proof, separately bound from root's full guard."""
import json,hashlib,pathlib,subprocess,os
P=pathlib.Path(__file__).resolve().parent
R=pathlib.Path.cwd()
p=P/'source-pins.json'
raw=p.read_bytes();m=json.loads(raw)
h=lambda b:hashlib.sha256(b).hexdigest()
g=lambda b:hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
env=os.environ|dict(GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0')
def git(*args): return subprocess.check_output(['git',*args],env=env)
def selector(n):
    return n in {'Cargo.toml','Cargo.lock','rust-toolchain.toml','crates/tria-math/Cargo.toml','crates/tria-geometry/Cargo.toml','crates/tria-scene/Cargo.toml'} or n.startswith(('crates/tria-physics/','crates/tria-math/src/','crates/tria-geometry/src/','crates/tria-scene/src/'))
def rows(ref,disk=False):
    out=[]
    for rec in git('ls-tree','-rz',ref).decode().strip('\0').split('\0'):
        meta,n=rec.split('\t',1);mode,kind,blob=meta.split()
        if not selector(n): continue
        assert kind=='blob'
        b=git('show',ref+':'+n)
        assert g(b)==blob
        if disk: assert (R/n).read_bytes()==b
        out.append(dict(path=n,mode=mode,blob=blob,bytes=len(b),sha256=h(b)))
    return out
assert m['status']=='BOUND' and len(m['canonical'])==len(m['canonicalTree'])==40
base=m['base'];c=m['canonical']
assert base=='461e4883af1b18bb211d16abf94818899ffabd11'
assert git('rev-parse',base+'^{tree}').decode().strip()==m['baseTree']
assert git('rev-parse',c+'^{tree}').decode().strip()==m['canonicalTree']
assert [s[7:]for s in git('cat-file','commit',c).decode().split('\n\n',1)[0].splitlines()if s.startswith('parent ')]==[base]
head=git('rev-parse','HEAD').decode().strip()
parents=[s[7:]for s in git('cat-file','commit',head).decode().split('\n\n',1)[0].splitlines()if s.startswith('parent ')]
assert parents==[c] and os.environ.get('GITHUB_SHA')==head
assert not git('status','--porcelain','--untracked-files=all'), 'exact clean helper source'
root_path=R/'scripts/r98-old-root/verify.sh'
assert h(root_path.read_bytes())==m['rootGuardSHA']
base_rows=rows(base);current=rows(c,True)
assert base_rows==m['baseRows'] and len(base_rows)==126 and current==m['currentRows']
assert rows(head,True)==current
bmap={r['path']:r for r in base_rows}; cmap={r['path']:r for r in current}
assert not set(bmap)-set(cmap)
changed=sorted(n for n,r in cmap.items()if bmap.get(n)!=r)
assert changed==m['currentFocusedDelta']
fixture=m['fixture'];assert cmap[fixture['path']]==fixture
# Any cross-lane delta is confined to the exact root-admitted frozen test
# source rows (scene registration and selected prospective tests). No other
# physics source/test can differ from accepted main.
assert [n for n in changed if n.startswith('crates/tria-physics/')]==[fixture['path']]
print(json.dumps(dict(base=base,baseTree=m['baseTree'],canonical=c,canonicalTree=m['canonicalTree'],helper=head,sourcePinSHA=h(raw),baseRows=len(base_rows),currentRows=len(current),focusedBytes=sum(x['bytes']for x in current),fixture=fixture,focusedDelta=changed),indent=2,sort_keys=True))
