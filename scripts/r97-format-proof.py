#!/usr/bin/env python3
"""R97 isolated exact Rustfmt proof; source only, no product/helper promotion."""
import hashlib,json,os,pathlib,subprocess
P=pathlib.Path
PRE='82e4c3c9fbce80db66112ffd624cdabd6d0e5c8a'
TREE='0b2003d2af47ccfda1d714dbef289820063f4e00'
BASE='a6b6d623b1d6700176c7f730949b08021e738544'
BASE_TREE='914acafaaec49b6c2f5b623f2e097f2ee1517e95'
CANON='88ace41b801359808e66e1edaa4e25cb85cf5848'
CANON_TREE='8f6e742a0816cb60a2cbcce993dddfeabd2cd237'
ALLOWED=['apps/studio/src/browser.rs', 'apps/studio/src/lib.rs', 'apps/studio/src/r97_history_preview_tests.rs', 'crates/tria-extras/src/history.rs', 'crates/tria-extras/src/lib.rs', 'crates/tria-geometry/src/lib.rs', 'crates/tria-geometry/src/vox.rs', 'crates/tria-geometry/tests/r97_vox_import.rs', 'crates/tria-geometry/tests/r97_vox_import_controls.rs', 'crates/tria-geometry/tests/r97_vox_import_support/mod.rs', 'crates/tria-physics/src/lib.rs', 'crates/tria-physics/tests/r97_center_impulse.rs', 'crates/tria-render/src/lib.rs', 'crates/tria-render/src/punctual_lighting.rs', 'crates/tria-render/src/raster.rs', 'crates/tria-render/tests/r97_punctual_lighting_api.rs', 'crates/tria-render/tests/r97_punctual_lighting_desired.rs', 'crates/tria-render/tests/r97_punctual_lighting_legacy.rs', 'crates/tria-render/tests/r97_punctual_lighting_support/mod.rs', 'crates/tria-wasm/src/geometry.rs', 'crates/tria-wasm/src/geometry/r97_vox_import_controls.rs', 'crates/tria-wasm/src/geometry/r97_vox_import_tests.rs', 'crates/tria-wasm/src/graph.rs', 'crates/tria-wasm/src/graph/r97_part_batch_controls.rs', 'crates/tria-wasm/src/graph/r97_part_batch_tests.rs', 'crates/tria-wgpu/src/flat_shading.rs', 'crates/tria-wgpu/src/gpu.rs', 'crates/tria-wgpu/src/lib.rs', 'crates/tria-wgpu/src/opacity_map.rs', 'crates/tria-wgpu/tests/r97_gpu_flat_shading_api.rs', 'crates/tria-wgpu/tests/r97_gpu_flat_shading_desired.rs', 'crates/tria-wgpu/tests/r97_gpu_flat_shading_legacy.rs', 'crates/tria-wgpu/tests/r97_gpu_flat_shading_support/mod.rs']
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
assert os.environ['GITHUB_SHA']==head and os.environ['GITHUB_REF']=='refs/heads/dot/r97-format-proof'
assert (BASE,BASE_TREE)==('a6b6d623b1d6700176c7f730949b08021e738544','914acafaaec49b6c2f5b623f2e097f2ee1517e95')
identity(head,head_tree,[PRE])
identity(PRE,TREE,[CANON])
identity(CANON,CANON_TREE,[BASE])
identity(BASE,BASE_TREE)
# Preserve all frozen canonical paths except product-bearing registration modules;
# those retain their exact literal cfg(test) suffix from the accepted main.
canon_paths=git('diff','--name-only',BASE,CANON).decode().splitlines()
assert len(canon_paths)==34
registration={'crates/tria-wasm/src/geometry.rs','crates/tria-wasm/src/graph.rs','apps/studio/src/lib.rs'}
fixture='scripts/r97-studio-history-preview/browser.cjs'
assert len(git('show',PRE+':'+fixture))==40060 and sha(git('show',PRE+':'+fixture))=='833b1e9cd6e8fbbc174bb5d4ce47608b6361be08044bc61c14cd0334dd3c9398'
for name in registration:
    base=git('show',BASE+':'+name)
    original=git('show',CANON+':'+name)
    assert original.startswith(base)
    suffix=original[len(base):]
    assert suffix and suffix.startswith(b'\n#[cfg(test)]') and git('show',PRE+':'+name).endswith(suffix),name
for name in canon_paths:
    if name not in registration and name!=fixture:
        assert git('show',CANON+':'+name)==git('show',PRE+':'+name),name
helper=git('diff','--name-status','--no-renames',PRE,'HEAD').decode().splitlines()
assert helper==['M\t.github/workflows/ci.yml','A\tscripts/r97-format-proof.py'],helper
assert not git('status','--porcelain')
paths=git('diff','--name-only',BASE,PRE,'--','*.rs').decode().splitlines()
assert paths==ALLOWED and paths==sorted(set(paths)) and paths
assert all(p.endswith('.rs') and P(p).is_file() and not P(p).is_symlink() for p in paths)
out=P('r97-format-artifact'); out.mkdir()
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
