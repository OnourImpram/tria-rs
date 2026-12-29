#!/usr/bin/env python3
"""R93 isolated exact Rustfmt proof; source only, no product/helper promotion."""
import hashlib,json,os,pathlib,subprocess
P=pathlib.Path
PRE='3072031c3a5fe9d6f51536fbb5ae01f523f7ac5b'
TREE='9a88416d696a8870c6d2370b924a192014511809'
BASE='5bfa7b5177bfd65b0f041a8860b88cca199b2974'
BASE_TREE='ba5f3385d6c52e75049a7021a6c65dd2a2d8e965'
CANON='da298ef4f01571925a1e71f38a782f47030ff03f'
CANON_TREE='545014c84392f1eb0de5906ec31ccf88ab3a7e4e'
ALLOWED=['apps/studio/src/browser.rs', 'apps/studio/src/lib.rs', 'apps/studio/src/r93_frame_group_tests.rs', 'crates/tria-geometry/src/pcd.rs', 'crates/tria-geometry/tests/r93_pcd_organized.rs', 'crates/tria-geometry/tests/r93_pcd_organized_support/mod.rs', 'crates/tria-math/src/mat4.rs', 'crates/tria-render/src/lib.rs', 'crates/tria-render/src/vertex_displacement.rs', 'crates/tria-render/tests/r93_displacement_api.rs', 'crates/tria-render/tests/r93_displacement_desired.rs', 'crates/tria-render/tests/r93_displacement_legacy.rs', 'crates/tria-render/tests/r93_displacement_support/mod.rs', 'crates/tria-wasm/src/geometry.rs', 'crates/tria-wasm/src/geometry/r93_color_range_controls.rs', 'crates/tria-wasm/src/geometry/r93_color_range_tests.rs', 'crates/tria-wgpu/src/gpu.rs', 'crates/tria-wgpu/src/ibl_occlusion.rs', 'crates/tria-wgpu/src/lib.rs', 'crates/tria-wgpu/src/opacity_map.rs', 'crates/tria-wgpu/tests/r93_gpu_ibl_occlusion_api.rs', 'crates/tria-wgpu/tests/r93_gpu_ibl_occlusion_desired.rs', 'crates/tria-wgpu/tests/r93_gpu_ibl_occlusion_legacy.rs', 'crates/tria-wgpu/tests/r93_gpu_ibl_occlusion_support/mod.rs', 'crates/tria/src/lib.rs', 'crates/tria/tests/r93_mat4_product.rs']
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
assert os.environ['GITHUB_SHA']==head and os.environ['GITHUB_REF']=='refs/heads/dot/r93-format-proof'
assert (BASE,BASE_TREE)==('5bfa7b5177bfd65b0f041a8860b88cca199b2974','ba5f3385d6c52e75049a7021a6c65dd2a2d8e965')
identity(head,head_tree,[PRE])
identity(PRE,TREE,[CANON])
identity(CANON,CANON_TREE,[BASE])
identity(BASE,BASE_TREE)
# Preserve all frozen canonical paths except product-bearing registration modules;
# those retain their exact literal cfg(test) suffix from the accepted main.
canon_paths=git('diff','--name-only',BASE,CANON).decode().splitlines()
assert len(canon_paths)==28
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
assert helper==['M\t.github/workflows/ci.yml','A\tscripts/r93-format-proof.py'],helper
assert not git('status','--porcelain')
paths=git('diff','--name-only',BASE,PRE,'--','*.rs').decode().splitlines()
assert paths==ALLOWED and paths==sorted(set(paths)) and paths
assert all(p.endswith('.rs') and P(p).is_file() and not P(p).is_symlink() for p in paths)
out=P('r93-format-artifact'); out.mkdir()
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
