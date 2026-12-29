#!/usr/bin/env python3
"""R92 isolated exact Rustfmt proof; source only, no product/helper promotion."""
import hashlib,json,os,pathlib,subprocess
P=pathlib.Path
PRE='036feecfc4a1b3cf7fd43d2291bbb44d9c8d7389'
TREE='b0391d3e93968875385edafc25b37316f1fcfc0b'
BASE='c7e8fea3f25f7da723e5d6bace0705e51477e938'
BASE_TREE='c183a6b1cc7fc305577f00715cd0dd7b9eea922c'
CANON='d6c2759fecc70320cc7bdc379a10a1a08e05f797'
CANON_TREE='0b739c16001e50cd5afcc187ed6bfce886ecacb8'
ALLOWED=['apps/studio/src/browser.rs', 'apps/studio/src/lib.rs', 'apps/studio/src/r92_hierarchy_disclosure_tests.rs', 'crates/tria-geometry/src/formats.rs', 'crates/tria-geometry/src/lib.rs', 'crates/tria-geometry/tests/r92_stl_magics_export.rs', 'crates/tria-geometry/tests/r92_stl_magics_export_controls.rs', 'crates/tria-geometry/tests/r92_stl_magics_export_support/mod.rs', 'crates/tria-math/src/mat3.rs', 'crates/tria-render/src/ibl.rs', 'crates/tria-render/src/ibl_occlusion.rs', 'crates/tria-render/src/lib.rs', 'crates/tria-render/src/raster.rs', 'crates/tria-render/tests/r92_ibl_occlusion_api.rs', 'crates/tria-render/tests/r92_ibl_occlusion_desired.rs', 'crates/tria-render/tests/r92_ibl_occlusion_legacy.rs', 'crates/tria-render/tests/r92_ibl_occlusion_support/mod.rs', 'crates/tria-wasm/src/geometry.rs', 'crates/tria-wasm/src/geometry/r92_stl_magics_export_controls.rs', 'crates/tria-wasm/src/geometry/r92_stl_magics_export_tests.rs', 'crates/tria-wasm/src/graph.rs', 'crates/tria-wasm/src/graph/r92_part_replacement_controls.rs', 'crates/tria-wasm/src/graph/r92_part_replacement_tests.rs', 'crates/tria-wgpu/src/baked_lightmap.rs', 'crates/tria-wgpu/src/diffuse_roughness.rs', 'crates/tria-wgpu/src/gpu.rs', 'crates/tria-wgpu/src/lib.rs', 'crates/tria-wgpu/src/opacity_map.rs', 'crates/tria-wgpu/tests/r92_gpu_diffuse_roughness_api.rs', 'crates/tria-wgpu/tests/r92_gpu_diffuse_roughness_desired.rs', 'crates/tria-wgpu/tests/r92_gpu_diffuse_roughness_legacy.rs', 'crates/tria-wgpu/tests/r92_gpu_diffuse_roughness_support/mod.rs', 'crates/tria/src/lib.rs', 'crates/tria/tests/r92_mat3_inverse.rs']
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
assert os.environ['GITHUB_SHA']==head and os.environ['GITHUB_REF']=='refs/heads/dot/r92-format-proof'
assert (BASE,BASE_TREE)==('c7e8fea3f25f7da723e5d6bace0705e51477e938','c183a6b1cc7fc305577f00715cd0dd7b9eea922c')
identity(head,head_tree,[PRE])
identity(PRE,TREE,[CANON])
identity(CANON,CANON_TREE,[BASE])
identity(BASE,BASE_TREE)
# Preserve all frozen canonical paths except product-bearing registration modules;
# those retain their exact literal cfg(test) suffix from the accepted main.
canon_paths=git('diff','--name-only',BASE,CANON).decode().splitlines()
assert len(canon_paths)==33
registration={'apps/studio/src/lib.rs','crates/tria-wasm/src/graph.rs','crates/tria-wasm/src/geometry.rs'}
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
assert helper==['M\t.github/workflows/ci.yml','A\tscripts/r92-format-proof.py'],helper
assert not git('status','--porcelain')
paths=git('diff','--name-only',BASE,PRE,'--','*.rs').decode().splitlines()
assert paths==ALLOWED and paths==sorted(set(paths)) and paths
assert all(p.endswith('.rs') and P(p).is_file() and not P(p).is_symlink() for p in paths)
out=P('r92-format-artifact'); out.mkdir()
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
