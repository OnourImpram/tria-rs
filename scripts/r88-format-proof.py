#!/usr/bin/env python3
"""R88 isolated exact Rustfmt proof; source only, no product/helper promotion."""
import hashlib,json,os,pathlib,subprocess
P=pathlib.Path
PRE='443f782bd8916db18040f0a954d09109964c7ca3'
TREE='bb9eb109124b4a6fb9ab6a4dd3a0c11419b1b5bb'
BASE='e5ab42d05b891e39f356ba754d6b190f7b034cad'
BASE_TREE='692c4c20b5714f2a889e74ec76c55338cfce6603'
CANON='8973931060e66f2ab0b95d0a00552d02863a542f'
CANON_TREE='8dc3055c1b3f0f7d8c9f4d961db5d4ddbedff396'
OLD_CANON='aa6745582393a57601a5a215efc0b27f58df373a'
OLD_CANON_TREE='81a3644cbd13ceb0e0b00961fcdef7059f8646f3'
ALLOWED=[
    "apps/studio/src/browser.rs",
    "apps/studio/src/lib.rs",
    "apps/studio/src/r88_clip_preview_tests.rs",
    "crates/tria-assets/src/image_decoders.rs",
    "crates/tria-assets/src/model.rs",
    "crates/tria-math/src/mat4.rs",
    "crates/tria-render/src/anisotropy_map.rs",
    "crates/tria-render/src/clearcoat_normal_map.rs",
    "crates/tria-render/src/lib.rs",
    "crates/tria-render/src/raster.rs",
    "crates/tria-render/tests/r88_clearcoat_normal_api.rs",
    "crates/tria-render/tests/r88_clearcoat_normal_desired.rs",
    "crates/tria-render/tests/r88_clearcoat_normal_legacy.rs",
    "crates/tria-render/tests/r88_clearcoat_normal_support/mod.rs",
    "crates/tria-wasm/src/geometry.rs",
    "crates/tria-wasm/src/geometry/r88_tangent_regeneration_controls.rs",
    "crates/tria-wasm/src/geometry/r88_tangent_regeneration_tests.rs",
    "crates/tria-wgpu/src/depth_capture.rs",
    "crates/tria-wgpu/src/gpu.rs",
    "crates/tria-wgpu/src/r88_ordinary_full4_depth_graph_tests.rs",
    "crates/tria-wgpu/src/transient.rs",
    "crates/tria-wgpu/tests/r88_gpu_depth_resolve_api.rs",
    "crates/tria-wgpu/tests/r88_gpu_depth_resolve_desired.rs",
    "crates/tria-wgpu/tests/r88_gpu_depth_resolve_legacy.rs",
    "crates/tria-wgpu/tests/r88_gpu_depth_resolve_support/mod.rs",
    "crates/tria/src/lib.rs",
    "crates/tria/tests/r88_dds_bc1.rs",
    "crates/tria/tests/r88_homogeneous_point.rs"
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
assert os.environ['GITHUB_SHA']==head and os.environ['GITHUB_REF']=='refs/heads/dot/r88-format-proof'
assert (BASE,BASE_TREE)==('e5ab42d05b891e39f356ba754d6b190f7b034cad','692c4c20b5714f2a889e74ec76c55338cfce6603')
identity(head,head_tree,[PRE])
identity(PRE,TREE,[CANON])
identity(CANON,CANON_TREE,[OLD_CANON])
identity(OLD_CANON,OLD_CANON_TREE,[BASE])
identity(BASE,BASE_TREE)
assert git('diff','--name-status','--no-renames',OLD_CANON,CANON).decode().splitlines()==[
    'M\tcrates/tria-wgpu/tests/r88_gpu_depth_resolve_support/mod.rs',
    'M\tscripts/r88-gpu-depth-resolve/verify.py',
]
helper=git('diff','--name-status','--no-renames',PRE,'HEAD').decode().splitlines()
assert helper==['M\t.github/workflows/ci.yml','A\tscripts/r88-format-proof.py'],helper
assert not git('status','--porcelain')
paths=git('diff','--name-only',BASE,PRE,'--','*.rs').decode().splitlines()
assert paths==ALLOWED and paths==sorted(set(paths)) and paths
assert all(p.endswith('.rs') and P(p).is_file() and not P(p).is_symlink() for p in paths)
out=P('r88-format-artifact'); out.mkdir()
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
