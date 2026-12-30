#!/usr/bin/env python3
"""R98 isolated exact Rustfmt proof; source only, no product/helper promotion."""
import hashlib,json,os,pathlib,subprocess
P=pathlib.Path
PRE='09ec79a7e7a31827deeb7fd10734a077d6dc114d'
TREE='889fb9d78fcaca9afcf0f37de17dff8bf5d75aff'
BASE='461e4883af1b18bb211d16abf94818899ffabd11'
BASE_TREE='c61b7de3ba830896114483296b9b1de8b1bd1b1b'
CANON='072a357ee3d71b2f980ef3ae8e5e347e72c7f54d'
CANON_TREE='fe6867b98237bd60ed9629ca2531130405c8c418'
ALLOWED=['apps/studio/src/browser.rs', 'apps/studio/src/lib.rs', 'apps/studio/src/r98_glb_readiness_desired_tests.rs', 'apps/studio/src/r98_glb_readiness_tests.rs', 'crates/tria-assets/src/gltf/mod.rs', 'crates/tria-assets/src/lib.rs', 'crates/tria-physics/src/mesh.rs', 'crates/tria-physics/tests/r98_collider_face_admission.rs', 'crates/tria-render/src/frustum_culling.rs', 'crates/tria-render/src/lib.rs', 'crates/tria-render/src/r98_static_frustum_tests.rs', 'crates/tria-render/src/raster.rs', 'crates/tria-render/tests/r98_static_frustum_api.rs', 'crates/tria-render/tests/r98_static_frustum_desired.rs', 'crates/tria-render/tests/r98_static_frustum_legacy.rs', 'crates/tria-render/tests/r98_static_frustum_support/dense.rs', 'crates/tria-render/tests/r98_static_frustum_support/mod.rs', 'crates/tria-scene/src/lib.rs', 'crates/tria-scene/src/scene.rs', 'crates/tria-scene/src/scene/r98_world_matrix_controls.rs', 'crates/tria-scene/src/scene/r98_world_matrix_tests.rs', 'crates/tria-wasm/src/graph.rs', 'crates/tria-wasm/src/graph/r98_world_matrix_controls.rs', 'crates/tria-wasm/src/graph/r98_world_matrix_tests.rs', 'crates/tria-wasm/src/models.rs', 'crates/tria-wasm/src/models/r98_scene_selection_controls.rs', 'crates/tria-wasm/src/models/r98_scene_selection_data.rs', 'crates/tria-wasm/src/models/r98_scene_selection_tests.rs', 'crates/tria-wgpu/src/baked_lightmap.rs', 'crates/tria-wgpu/src/gpu.rs', 'crates/tria-wgpu/src/lib.rs', 'crates/tria-wgpu/src/opacity_map.rs', 'crates/tria-wgpu/src/world_clip.rs', 'crates/tria-wgpu/tests/r98_gpu_world_clip_api.rs', 'crates/tria-wgpu/tests/r98_gpu_world_clip_desired.rs', 'crates/tria-wgpu/tests/r98_gpu_world_clip_legacy.rs', 'crates/tria-wgpu/tests/r98_gpu_world_clip_support/mod.rs', 'crates/tria/src/import.rs', 'crates/tria/tests/r98_gltf_scene_selection_controls.rs', 'crates/tria/tests/r98_gltf_scene_selection_tests.rs', 'crates/tria/tests/support/r98_scene_selection_data.rs', 'crates/tria/tests/support/r98_scene_selection_support.rs']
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
assert os.environ['GITHUB_SHA']==head and os.environ['GITHUB_REF']=='refs/heads/dot/r98-format-proof'
assert (BASE,BASE_TREE)==('461e4883af1b18bb211d16abf94818899ffabd11','c61b7de3ba830896114483296b9b1de8b1bd1b1b')
identity(head,head_tree,[PRE])
identity(PRE,TREE,[CANON])
identity(CANON,CANON_TREE,[BASE])
identity(BASE,BASE_TREE,['a6b6d623b1d6700176c7f730949b08021e738544','625189850d364b0853a671a27b2bd8ef8a6f7da4'])
# Preserve all frozen test fixtures; only their exact registration suffixes can coexist with product changes.
canon_paths=git('diff','--name-only',BASE,CANON).decode().splitlines()
assert len(canon_paths)==42
registration={'crates/tria-render/src/raster.rs','crates/tria-scene/src/scene.rs','crates/tria-wasm/src/graph.rs','crates/tria-wasm/src/models.rs','apps/studio/src/lib.rs'}
for name in registration:
    base=git('show',BASE+':'+name)
    original=git('show',CANON+':'+name)
    assert original.startswith(base)
    suffix=original[len(base):]
    pre=git('show',PRE+':'+name)
    assert suffix and suffix.startswith(b'\n#[cfg(test)]') and pre.count(suffix)==1,name
    if name=='apps/studio/src/lib.rs':
        assert pre.endswith(suffix+b'\n#[cfg(test)]\nmod r98_glb_readiness_desired_tests;\n'),name
        assert git('show',PRE+':apps/studio/src/r98_glb_readiness_desired_tests.rs')==git('show',CANON+':scripts/r98-studio-glb-readiness/desired-native.rs.txt')
    else: assert pre.endswith(suffix),name
for name in canon_paths:
    if name not in registration:
        assert git('show',CANON+':'+name)==git('show',PRE+':'+name),name
helper=git('diff','--name-status','--no-renames',PRE,'HEAD').decode().splitlines()
assert helper==['M\t.github/workflows/ci.yml','A\tscripts/r98-format-proof.py'],helper
assert not git('status','--porcelain')
paths=git('diff','--name-only',BASE,PRE,'--','*.rs').decode().splitlines()
assert paths==ALLOWED and paths==sorted(set(paths)) and paths
assert all(p.endswith('.rs') and P(p).is_file() and not P(p).is_symlink() for p in paths)
out=P('r98-format-artifact'); out.mkdir()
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
