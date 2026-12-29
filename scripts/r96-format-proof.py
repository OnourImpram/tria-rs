#!/usr/bin/env python3
"""R96 isolated exact Rustfmt proof; source only, no product/helper promotion."""
import hashlib,json,os,pathlib,subprocess
P=pathlib.Path
PRE='9b67b4566b882fa39c8d4ab965faa7c73aa503d6'
TREE='a9957fe75eb76121aa26b753383ede95e4caadfa'
BASE='d7da43f150bd43a88bb3b0325ce34152840814c6'
BASE_TREE='db55b58e6f302ae1adfcb36ed650deeb72778d31'
CANON='bba91041f6e66e7aeda3653d8ce0d0a5c39e5c79'
CANON_TREE='a2e96d9635c45e06477097aca02c879badaf15ec'
ALLOWED=['crates/tria-geometry/src/lib.rs', 'crates/tria-geometry/src/vtk.rs', 'crates/tria-geometry/tests/r96_vtk_import.rs', 'crates/tria-geometry/tests/r96_vtk_import_controls.rs', 'crates/tria-geometry/tests/r96_vtk_import_support/mod.rs', 'crates/tria-physics/src/lib.rs', 'crates/tria-physics/tests/r96_external_force_accumulation.rs', 'crates/tria-render/src/flat_shading.rs', 'crates/tria-render/src/lib.rs', 'crates/tria-render/src/raster.rs', 'crates/tria-render/tests/r96_flat_shading_api.rs', 'crates/tria-render/tests/r96_flat_shading_desired.rs', 'crates/tria-render/tests/r96_flat_shading_legacy.rs', 'crates/tria-render/tests/r96_flat_shading_support/mod.rs', 'crates/tria-wasm/src/geometry.rs', 'crates/tria-wasm/src/geometry/r96_vtk_import_controls.rs', 'crates/tria-wasm/src/geometry/r96_vtk_import_tests.rs', 'crates/tria-wasm/src/graph.rs', 'crates/tria-wasm/src/graph/r96_resource_uses_controls.rs', 'crates/tria-wasm/src/graph/r96_resource_uses_tests.rs', 'crates/tria-wgpu/src/baked_lightmap.rs', 'crates/tria-wgpu/src/gpu.rs', 'crates/tria-wgpu/src/lib.rs', 'crates/tria-wgpu/src/opacity_map.rs', 'crates/tria-wgpu/src/view_depth_fog.rs', 'crates/tria-wgpu/tests/r96_gpu_view_depth_fog_api.rs', 'crates/tria-wgpu/tests/r96_gpu_view_depth_fog_desired.rs', 'crates/tria-wgpu/tests/r96_gpu_view_depth_fog_legacy.rs', 'crates/tria-wgpu/tests/r96_gpu_view_depth_fog_support/mod.rs', 'crates/tria/src/lib.rs']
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
assert os.environ['GITHUB_SHA']==head and os.environ['GITHUB_REF']=='refs/heads/dot/r96-format-proof'
assert (BASE,BASE_TREE)==('d7da43f150bd43a88bb3b0325ce34152840814c6','db55b58e6f302ae1adfcb36ed650deeb72778d31')
identity(head,head_tree,[PRE])
identity(PRE,TREE,[CANON])
identity(CANON,CANON_TREE,[BASE])
identity(BASE,BASE_TREE)
# Preserve all frozen canonical paths except product-bearing registration modules;
# those retain their exact literal cfg(test) suffix from the accepted main.
canon_paths=git('diff','--name-only',BASE,CANON).decode().splitlines()
assert len(canon_paths)==32
registration={'crates/tria-wasm/src/geometry.rs','crates/tria-wasm/src/graph.rs'}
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
assert helper==['M\t.github/workflows/ci.yml','A\tscripts/r96-format-proof.py'],helper
assert not git('status','--porcelain')
paths=git('diff','--name-only',BASE,PRE,'--','*.rs').decode().splitlines()
assert paths==ALLOWED and paths==sorted(set(paths)) and paths
assert all(p.endswith('.rs') and P(p).is_file() and not P(p).is_symlink() for p in paths)
out=P('r96-format-artifact'); out.mkdir()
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
