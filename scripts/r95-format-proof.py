#!/usr/bin/env python3
"""R95 isolated exact Rustfmt proof; source only, no product/helper promotion."""
import hashlib,json,os,pathlib,subprocess
P=pathlib.Path
PRE='ec0b4e36683425f7389351e8a9380bb0fb081468'
TREE='3c5d10305b62da9ebfcb57a9b0a1df0ef2df635b'
BASE='0731e1a952ef822f22d5fb06f9b22034133d00d1'
BASE_TREE='fba0c244d55cec7f75e333a726ad1a1f27dfd27b'
CANON='d1d0e15deef285e73ecb1634e075e166db0b77f2'
CANON_TREE='b51b12e7bb92079ed8352d8c01a7ec896a3c7f57'
ALLOWED=['apps/studio/src/browser.rs', 'apps/studio/src/lib.rs', 'apps/studio/src/r95_restore_imported_transform_tests.rs', 'crates/tria-geometry/src/lib.rs', 'crates/tria-geometry/src/xyz.rs', 'crates/tria-geometry/tests/r95_xyz_import.rs', 'crates/tria-geometry/tests/r95_xyz_import_controls.rs', 'crates/tria-geometry/tests/r95_xyz_import_support/mod.rs', 'crates/tria-math/src/curve.rs', 'crates/tria-render/src/lib.rs', 'crates/tria-render/src/raster.rs', 'crates/tria-render/src/view_depth_fog.rs', 'crates/tria-render/tests/r95_view_depth_fog_api.rs', 'crates/tria-render/tests/r95_view_depth_fog_desired.rs', 'crates/tria-render/tests/r95_view_depth_fog_legacy.rs', 'crates/tria-render/tests/r95_view_depth_fog_support/mod.rs', 'crates/tria-wasm/src/geometry.rs', 'crates/tria-wasm/src/geometry/r95_vertex_attribute_range_controls.rs', 'crates/tria-wasm/src/geometry/r95_vertex_attribute_range_tests.rs', 'crates/tria-wasm/src/geometry/r95_xyz_import_controls.rs', 'crates/tria-wasm/src/geometry/r95_xyz_import_tests.rs', 'crates/tria-wgpu/src/anisotropy_maps.rs', 'crates/tria-wgpu/src/gpu.rs', 'crates/tria-wgpu/src/lib.rs', 'crates/tria-wgpu/src/opacity_map.rs', 'crates/tria-wgpu/tests/r95_gpu_anisotropy_maps_api.rs', 'crates/tria-wgpu/tests/r95_gpu_anisotropy_maps_desired.rs', 'crates/tria-wgpu/tests/r95_gpu_anisotropy_maps_legacy.rs', 'crates/tria-wgpu/tests/r95_gpu_anisotropy_maps_support/mod.rs', 'crates/tria/src/lib.rs', 'crates/tria/tests/r95_uniform_catmull_rom.rs']
def git(*args):
    return subprocess.check_output(['git',*args],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
def sha(b): return hashlib.sha256(b).hexdigest()
def identity(commit,tree,parents=None):
    raw=git('cat-file','commit',commit)
    lines=raw.split(b'\n\n',1)[0].splitlines()
    assert lines[0]==b'tree '+tree.encode()
    assert hashlib.sha1(b'commit '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==commit
    if parents is not None:
        assert [line.decode()[7:] for line in lines if line.startswith(b'parent ')]==parents
head,head_tree=git('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert os.environ['GITHUB_SHA']==head and os.environ['GITHUB_REF']=='refs/heads/dot/r95-format-proof'
assert (BASE,BASE_TREE)==('0731e1a952ef822f22d5fb06f9b22034133d00d1','fba0c244d55cec7f75e333a726ad1a1f27dfd27b')
identity(head,head_tree,[PRE])
identity(PRE,TREE,[CANON])
identity(CANON,CANON_TREE,["7d15aded588f780d98c9562ab13826fd7a444203"])
identity("7d15aded588f780d98c9562ab13826fd7a444203","c26c92f4cf0bc4837676e65caf8d18ca364766fb",["e0ac98b310f71cc1a9965a564c9c57d208a52043"])
identity("e0ac98b310f71cc1a9965a564c9c57d208a52043","fbc1d1b15370dd1ee43030f994654a14009f5b40",[BASE])
identity(BASE,BASE_TREE)
# Preserve all frozen canonical paths except product-bearing registration modules;
# those retain their exact literal cfg(test) suffix from the accepted main.
canon_paths=git('diff','--name-only',BASE,CANON).decode().splitlines()
assert len(canon_paths)==32
registration={'apps/studio/src/lib.rs','crates/tria-wasm/src/geometry.rs'}
for name in registration:
    base=git('show',BASE+':'+name)
    original=git('show',CANON+':'+name)
    assert original.startswith(base)
    suffix=original[len(base):]
    assert suffix and suffix.startswith(b'\n#[cfg(test)]') and git('show',PRE+':'+name).endswith(suffix),name
for name in canon_paths:
    if name not in registration:
        assert git('show',CANON+':'+name)==git('show',PRE+':'+name),name
helper=git('diff','--name-status','--no-renames',PRE,'HEAD').decode().splitlines()
assert helper==['M\t.github/workflows/ci.yml','A\tscripts/r95-format-proof.py'],helper
assert not git('status','--porcelain')
paths=git('diff','--name-only',BASE,PRE,'--','*.rs').decode().splitlines()
assert paths==ALLOWED and paths==sorted(set(paths)) and paths
assert all(p.endswith('.rs') and P(p).is_file() and not P(p).is_symlink() for p in paths)
out=P('r95-format-artifact'); out.mkdir()
def write(path,data):
    p=out/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
before={p:P(p).read_bytes() for p in paths}
for p,data in before.items():
    assert data==git('show',PRE+':'+p)
    write('before/'+p,data)
toolchain=subprocess.check_output(['rustc','-Vv'])+subprocess.check_output(['rustfmt','-V'])+subprocess.check_output(['cargo','-V'])
write('toolchain.txt',toolchain)
assert toolchain==b"rustc 1.101.0 (4fe83d837 2026-12-22)\nbinary: rustc\ncommit-hash: 4fe83d837d4fb63f0c49e9bf5c74ea07cb8ced25\ncommit-date: 2026-12-22\nhost: x86_64-unknown-linux-gnu\nrelease: 1.101.0\nLLVM version: 23.1.8\nrustfmt 1.12.0-stable (4fe83d837d 2026-12-22)\ncargo 1.101.0 (6b5fa4792 2026-12-16)\n"
manifests=['Cargo.toml','crates/tria-wgpu/Cargo.toml','crates/tria-wasm/Cargo.toml','apps/studio/Cargo.toml','apps/showcase-game/Cargo.toml']
commands=[]
for phase in ['format','format-again','check']:
    for m in manifests:
        c=['cargo','fmt','--manifest-path',m,'--all']+(['--','--check'] if phase=='check' else [])
        r=subprocess.run(c,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        i=len(commands);write(f'logs/{i:02}.txt',r.stdout)
        commands.append({'phase':phase,'command':c,'status':r.returncode})
        print(phase,m,r.returncode,flush=True)
        assert not r.returncode and not r.stdout
    if phase=='format': first={p:P(p).read_bytes() for p in paths}
    elif phase=='format-again': assert first=={p:P(p).read_bytes() for p in paths}
changes=git('diff','--name-only','HEAD').decode().splitlines()
assert all(n.startswith(out.as_posix()+'/') for n in git('ls-files','--others','--exclude-standard').decode().splitlines())
assert set(changes)<=set(paths),(changes,paths)
rows=[]
for p in paths:
    b=before[p];a=P(p).read_bytes()
    write('after/'+p,a);rows.append({'path':p,'before':sha(b),'after':sha(a),'before_bytes':len(b),'after_bytes':len(a),'changed':a!=b})
assert sorted(changes)==sorted(r['path'] for r in rows if r['changed'])
write('formatter.patch',git('diff','--binary','HEAD','--','*.rs'))
write('receipt.json',(json.dumps({'preformat':PRE,'tree':TREE,'base':BASE,'helper':git('rev-parse','HEAD').decode().strip(),'commands':commands,'rows':rows,'changed':len(changes)},indent=2)+'\n').encode())
files=sorted(p for p in out.rglob('*') if p.is_file())
assert len(files)==2*len(paths)+18
write('SHA256SUMS',''.join(f'{sha(p.read_bytes())}  {p.relative_to(out).as_posix()}\n' for p in files).encode())
print('FORMAT_PROOF_PASS',len(rows),len(changes),len(commands),flush=True)
