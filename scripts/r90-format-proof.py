#!/usr/bin/env python3
"""R90 isolated exact Rustfmt proof; source only, no product/helper promotion."""
import hashlib,json,os,pathlib,subprocess
P=pathlib.Path
PRE='3771b95bcc51efad4c6a88eab2d06ba42fd2c7b2'
TREE='a7d761950d21e3b604ad7e98f4910a6a811cb217'
BASE='3701e887bccf1c54a2c3b54ec864ef1f61241652'
BASE_TREE='9ee55b6c62f4e7297ba75f91ece551bf264d0e8d'
CANON='5337bb2ba821b8ea66cd0ee1fd8272f80459ac28'
CANON_TREE='73d5fac380054c2809fd7327fca0712e61f3ec82'
ALLOWED=['apps/studio/src/browser.rs', 'apps/studio/src/lib.rs', 'apps/studio/src/r90_local_rotation_tests.rs', 'crates/tria-assets/src/image_decoders.rs', 'crates/tria-assets/src/model.rs', 'crates/tria-math/src/curve.rs', 'crates/tria-render/src/lib.rs', 'crates/tria-render/src/raster.rs', 'crates/tria-render/src/refraction.rs', 'crates/tria-render/tests/r90_screen_absorption_api.rs', 'crates/tria-render/tests/r90_screen_absorption_desired.rs', 'crates/tria-render/tests/r90_screen_absorption_legacy.rs', 'crates/tria-render/tests/r90_screen_absorption_support/mod.rs', 'crates/tria-wasm/src/textures.rs', 'crates/tria-wasm/src/textures/r90_texture_metadata_controls.rs', 'crates/tria-wasm/src/textures/r90_texture_metadata_tests.rs', 'crates/tria-wgpu/src/baked_lightmap.rs', 'crates/tria-wgpu/src/clearcoat_factors.rs', 'crates/tria-wgpu/src/gpu.rs', 'crates/tria-wgpu/src/lib.rs', 'crates/tria-wgpu/src/opacity_map.rs', 'crates/tria-wgpu/src/specular_maps.rs', 'crates/tria-wgpu/tests/r90_gpu_specular_maps_api.rs', 'crates/tria-wgpu/tests/r90_gpu_specular_maps_desired.rs', 'crates/tria-wgpu/tests/r90_gpu_specular_maps_legacy.rs', 'crates/tria-wgpu/tests/r90_gpu_specular_maps_support/mod.rs', 'crates/tria/src/lib.rs', 'crates/tria/tests/r90_bounding_sphere.rs', 'crates/tria/tests/r90_dds_rgb.rs']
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
assert os.environ['GITHUB_SHA']==head and os.environ['GITHUB_REF']=='refs/heads/dot/r90-format-proof'
assert (BASE,BASE_TREE)==('3701e887bccf1c54a2c3b54ec864ef1f61241652','9ee55b6c62f4e7297ba75f91ece551bf264d0e8d')
identity(head,head_tree,[PRE])
identity(PRE,TREE,[CANON])
identity(CANON,CANON_TREE,[BASE])
identity(BASE,BASE_TREE)
# The exact immutable test-only source is retained; only the independently
# admitted Studio verifier correction is allowed as a test-path edit preformat.
canon_paths=git('diff','--name-only',BASE,CANON).decode().splitlines()
overlay='scripts/r90-studio-local-rotation/verify-rotation.py'
assert len(canon_paths)==24 and overlay in canon_paths
assert sha(git('show',CANON+':'+overlay))=='8e1172ce553e9d27d7c400488efcef6e4c95401f68c75f0fead5a8d2db6c852d'
assert sha(git('show',PRE+':'+overlay))=='1bdf12d971156aafbfb85c62a19fe024eb138bab3bc864d28c0f1837d70a0802'
registration={'apps/studio/src/lib.rs','crates/tria-wasm/src/textures.rs'}
for p in registration:
    original=git('show',CANON+':'+p)
    suffix=original[original.rfind(b'\n#[cfg(test)]'):]
    assert suffix and git('show',PRE+':'+p).endswith(suffix),p
for p in canon_paths:
    if p not in registration|{overlay}:
        assert git('show',CANON+':'+p)==git('show',PRE+':'+p),p
helper=git('diff','--name-status','--no-renames',PRE,'HEAD').decode().splitlines()
assert helper==['M\t.github/workflows/ci.yml','A\tscripts/r90-format-proof.py'],helper
assert not git('status','--porcelain')
paths=git('diff','--name-only',BASE,PRE,'--','*.rs').decode().splitlines()
assert paths==ALLOWED and paths==sorted(set(paths)) and paths
assert all(p.endswith('.rs') and P(p).is_file() and not P(p).is_symlink() for p in paths)
out=P('r90-format-artifact'); out.mkdir()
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
