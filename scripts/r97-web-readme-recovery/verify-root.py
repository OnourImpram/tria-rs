"""R97 README-only targeted recovery lineage, source and helper proof."""
import hashlib, os, re, subprocess
from pathlib import Path
P=Path('scripts/r97-web-readme-recovery')
BASE='a6b6d623b1d6700176c7f730949b08021e738544'
NORMALIZED='f447f072e4205781967159376e2f8c1a2da1924d'
NT='1a5bed471fcd28d43770f49044103bb993b0f2b7'
ORIGINAL='e572a186d3a8c88f6d804f8b448c4b9e2800e6d5'
OT='35eb85b094e30f932aa916135ee92622cb93c264'
EFFECTIVE='e4760976fdd1ffe126d759d6f55fd2e0c08f6777'
ET='a818436f37d4db42755967e772f1793c11203c9d'
README='packages/tria-web/README.md'
CI='.github/workflows/ci.yml'
OLD_MANIFEST='scripts/r97-corrected-root/helper-pins.sha256'
NEW_MANIFEST=str(P/'helper-pins.sha256')
def g(*a):return subprocess.check_output(['git',*a])
def sha(b):return hashlib.sha256(b).hexdigest()
def git_id(t,b):return hashlib.sha1(t.encode()+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()
def identity(c,t,parents):
    b=g('cat-file','commit',c);lines=b.split(b'\n\n',1)[0].splitlines()
    assert git_id('commit',b)==c and lines[0]==b'tree '+t.encode()
    assert [x.decode()[7:] for x in lines if x.startswith(b'parent ')]==parents
def status(a,b):
    d={}
    for line in g('diff','--name-status','--no-renames',a,b).decode().splitlines():
        k,p=line.split('\t');assert p not in d and k in ('M','A'),line;d[p]=k
    return d
def show(ref,p):return g('show',ref+':'+p)
def read(name):p=Path(name);assert p.is_file() and not p.is_symlink() and p.resolve()==Path.cwd()/p;return p.read_bytes()
def manifest(raw):
    d={}
    for line in raw.decode().splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9_./-]+)',line);assert m and m[2] not in d
        d[m[2]]=m[1]
    assert list(d)==sorted(d)
    assert raw==''.join(f'{d[p]}  {p}\n' for p in d).encode()
    return d
head,ht=g('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
identity(NORMALIZED,NT,['82e4c3c9fbce80db66112ffd624cdabd6d0e5c8a'])
identity(ORIGINAL,OT,[NORMALIZED]);identity(EFFECTIVE,ET,[NORMALIZED])
identity(head,ht,[ORIGINAL,EFFECTIVE])
assert head==os.environ['GITHUB_SHA'] and not g('status','--porcelain','--untracked-files=all')
assert status(NORMALIZED,EFFECTIVE)=={README:'M'}
old,new=show(NORMALIZED,README),show(EFFECTIVE,README)
assert len(old)==123643 and sha(old)=='3f2726b34700cd8124d3718384e5b7f505acb23f5ecb39bf2fbe91056d8e28c5'
assert len(new)==123915 and sha(new)=='eea82a68bee9cea754e0ac8cb1218660118c1c29e7a4d5f1d3738ed0f6cb7f03'
assert git_id('blob',new)=='1af7e4900914a85106c9e3aff9849621318c9cf5' and new==read(README)==show(head,README)
old_delta=status(NORMALIZED,ORIGINAL)
assert len(old_delta)==93 and old_delta[CI]=='M' and old_delta[OLD_MANIFEST]=='A'
raw=show(ORIGINAL,OLD_MANIFEST);assert len(raw)==11198 and sha(raw)=='976c3a5a4f49863183edfabb55d6cf02b313d1805226b7f3e6184c561c535da1'
old_pins=manifest(raw)
assert len(old_pins)==91 and set(old_pins)==set(old_delta)-{CI,OLD_MANIFEST}
assert read(OLD_MANIFEST)==raw
for p,h in old_pins.items():
    assert sha(read(p))==h and read(p)==show(ORIGINAL,p)==show(head,p),p
delta=status(ORIGINAL,head)
assert delta.pop(README)=='M' and delta.pop(CI)=='M' and delta.pop(NEW_MANIFEST)=='A'
assert all(k=='A' and (p.startswith('scripts/r97-web-readme-recovery/') or p.startswith('scripts/r97-vox-web-readme-recovery/')) for p,k in delta.items())
new_pins=manifest(read(NEW_MANIFEST))
assert set(new_pins)==set(delta)
for p,h in new_pins.items():
    b=read(p);assert sha(b)==h and b==show(head,p),p
# Verify all original effective product paths are literal; only README changed.
current=status(BASE,EFFECTIVE)
assert len(current)==52
for p in current:
    assert read(p)==show(EFFECTIVE,p)==show(head,p),p
assert status(EFFECTIVE,head)=={**old_delta,**delta,NEW_MANIFEST:'A'}
print('R97_WEB_README_RECOVERY_ROOT_EXACT',head,EFFECTIVE,len(old_pins),len(new_pins),len(current),flush=True)
