#!/usr/bin/env python3
"""R89 isolated exact Rustfmt proof; source only, no product/helper promotion."""
import hashlib,json,os,pathlib,subprocess
P=pathlib.Path
PRE='6b340d4ee74f9d0097dcd62edd864ec7e601d2c7'
TREE='3300cbbf66c3a91f10fef434c15ce70a05235cc8'
BASE='6ed7ff8397fcfb49ac061867947e83d28545a8fa'
BASE_TREE='44542958b40ee8b7e568b28ce1d5b079bb2ef201'
CANON='d29ea6c8cb4e7d0fa2fc081531acb4771236a4a8'
CANON_TREE='a138bd11f7e29c1367d6334f38cf85deaedae2f7'
ALLOWED=[
    "apps/studio/src/browser.rs",
    "apps/studio/src/lib.rs",
    "apps/studio/src/r89_local_scale_tests.rs",
    "crates/tria-geometry/src/lib.rs",
    "crates/tria-geometry/src/pcd.rs",
    "crates/tria-geometry/tests/r89_pcd_export.rs",
    "crates/tria-geometry/tests/r89_pcd_export_controls.rs",
    "crates/tria-geometry/tests/r89_pcd_export_support/mod.rs",
    "crates/tria-math/src/quat.rs",
    "crates/tria-render/src/iridescence_map.rs",
    "crates/tria-render/src/lib.rs",
    "crates/tria-render/src/raster.rs",
    "crates/tria-render/tests/r89_iridescence_map_api.rs",
    "crates/tria-render/tests/r89_iridescence_map_desired.rs",
    "crates/tria-render/tests/r89_iridescence_map_legacy.rs",
    "crates/tria-render/tests/r89_iridescence_map_support/mod.rs",
    "crates/tria-wasm/src/geometry.rs",
    "crates/tria-wasm/src/geometry/r89_pcd_export_controls.rs",
    "crates/tria-wasm/src/geometry/r89_pcd_export_tests.rs",
    "crates/tria-wasm/src/graph.rs",
    "crates/tria-wasm/src/graph/r89_visibility_snapshot_controls.rs",
    "crates/tria-wasm/src/graph/r89_visibility_snapshot_tests.rs",
    "crates/tria-wgpu/src/clearcoat_factors.rs",
    "crates/tria-wgpu/src/gpu.rs",
    "crates/tria-wgpu/src/lib.rs",
    "crates/tria-wgpu/src/opacity_map.rs",
    "crates/tria-wgpu/tests/r89_gpu_clearcoat_factors_api.rs",
    "crates/tria-wgpu/tests/r89_gpu_clearcoat_factors_desired.rs",
    "crates/tria-wgpu/tests/r89_gpu_clearcoat_factors_legacy.rs",
    "crates/tria-wgpu/tests/r89_gpu_clearcoat_factors_support/mod.rs",
    "crates/tria/src/lib.rs",
    "crates/tria/tests/r89_quaternion_rotation.rs"
]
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
assert os.environ['GITHUB_SHA']==head and os.environ['GITHUB_REF']=='refs/heads/dot/r89-format-proof'
assert (BASE,BASE_TREE)==('6ed7ff8397fcfb49ac061867947e83d28545a8fa','44542958b40ee8b7e568b28ce1d5b079bb2ef201')
identity(head,head_tree,[PRE])
identity(PRE,TREE,[CANON])
identity(CANON,CANON_TREE,[BASE])
identity(BASE,BASE_TREE)
# The exact immutable test-only source is retained; only the independently
# admitted Studio verifier correction is allowed as a test-path edit preformat.
canon_paths=git('diff','--name-only',BASE,CANON).decode().splitlines()
overlay='scripts/r89-studio-local-scale/verify-scale.py'
assert len(canon_paths)==31 and overlay in canon_paths
assert sha(git('show',CANON+':'+overlay))=='9dcd4bcb0876058efdd4f47d692e47885c4107010447bb1559b081fbdb743adc'
assert sha(git('show',PRE+':'+overlay))=='c356e0dbd13aefdccf7401f9254753bfce68fc4a742cb01de934f3e07b23c28d'
# Three canonical registration files also receive actual product additions;
# their exact complete delta is independently frozen by the preformat tree.
registration={'apps/studio/src/lib.rs','crates/tria-wasm/src/geometry.rs','crates/tria-wasm/src/graph.rs'}
required_registrations={'apps/studio/src/lib.rs': '\n#[cfg(test)]\nmod r89_local_scale_tests;\n', 'crates/tria-wasm/src/geometry.rs': '\n#[cfg(test)]\nmod r89_pcd_export_controls;\n\n#[cfg(test)]\nmod r89_pcd_export_tests;\n', 'crates/tria-wasm/src/graph.rs': '\n#[cfg(test)]\nmod r89_visibility_snapshot_controls;\n#[cfg(test)]\nmod r89_visibility_snapshot_tests;\n'}
for p,suffix in required_registrations.items():
    assert git('show',CANON+':'+p).endswith(suffix.encode())
    assert git('show',PRE+':'+p).endswith(suffix.encode()),p
for p in canon_paths:
    if p not in registration|{overlay}:
        assert git('show',CANON+':'+p)==git('show',PRE+':'+p),p
helper=git('diff','--name-status','--no-renames',PRE,'HEAD').decode().splitlines()
assert helper==['M\t.github/workflows/ci.yml','A\tscripts/r89-format-proof.py'],helper
assert not git('status','--porcelain')
paths=git('diff','--name-only',BASE,PRE,'--','*.rs').decode().splitlines()
assert paths==ALLOWED and paths==sorted(set(paths)) and paths
assert all(p.endswith('.rs') and P(p).is_file() and not P(p).is_symlink() for p in paths)
out=P('r89-format-artifact'); out.mkdir()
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
