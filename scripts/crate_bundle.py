#!/usr/bin/env python3
"""Build local .crate archives, then compile a fresh app from extracted packages only."""
from pathlib import Path
import argparse,hashlib,json,os,re,shutil,subprocess,tarfile,tempfile,tomllib
from package import project,ROOT,SHARED,CRATES
from artifact_inputs import (input_snapshot,build_options,tool_versions,make_binding,
                             INCLUDE_ANY,tracked_path)
from verify_bundle import validate_inventory
VERSION=tomllib.loads((ROOT/'Cargo.toml').read_text())['workspace']['package']['version']

INCLUDE = re.compile(r'(\binclude(?:_bytes|_str)?!\s*\(\s*")([^"\n]+)(")')
PATH_MODULE = re.compile(r'(#\s*\[\s*path\s*=\s*")([^"\n]+)("\s*\])')


def external_path_is_rust(source_name, dest_name):
    return Path(source_name).suffix == Path(dest_name).suffix == '.rs'
# Copy only explicitly approved shared project assets into archive staging. Do not
# maintain duplicate fixtures or rewrite live source files.



def preflight_shared_includes(root, source_names):
    """Read-only, aggregate shared-input validation before any Cargo packaging.

    The actual staged rewrite and extracted include audit still run. This gate
    names every unknown mapping or missing/untracked/conflicting path first;
    it never silently approves a new shared source or writes a fixture.
    """
    root=root.resolve()
    names=set(source_names)
    problems=[]
    unmapped={}
    destinations={}
    external=local=0
    for name in sorted(names):
        relative=Path(name)
        if len(relative.parts)<3 or relative.parts[0]!='crates' or relative.suffix!='.rs':
            continue
        crate=root/Path(*relative.parts[:2])
        source=root/name
        text=source.read_text(encoding="utf8")
        matches=list(INCLUDE.finditer(text))
        if len(matches)!=len(list(INCLUDE_ANY.finditer(text))):
            problems.append(f"{name}: unsupported nonliteral include")
        # A literal #[path] module can be shared too, but only through the
        # same explicit allowlist and regular tracked input checks. No path
        # is approved automatically; relocation is only in archive staging.
        references=[(match,False) for match in matches]
        references.extend((match,True) for match in PATH_MODULE.finditer(text))
        for match,is_module in references:
            try:
                target_name=tracked_path(root,names,source.parent/match[2])
            except ValueError as exc:
                problems.append(f"{name}: {exc}")
                continue
            target=root/target_name
            if target.is_relative_to(crate):
                local+=1
                continue
            external+=1
            if target_name not in SHARED:
                unmapped.setdefault(target_name,set()).add(name)
                continue
            if is_module and not external_path_is_rust(target_name,SHARED[target_name]):
                problems.append(f"{name}: external #[path] must map a Rust module: {target_name}")
                continue
            dest=crate/SHARED[target_name]
            dest_name=dest.relative_to(root).as_posix()
            # Only tracked existing destinations enter staging. Ignore unrelated
            # untracked scratch bytes, not inputs the compiler actually reads.
            previous=destinations.get(dest_name)
            if previous and previous!=target_name:
                problems.append(f"conflicting shared include destination: {dest_name} ({previous}, {target_name})")
            elif dest_name in names and dest.read_bytes()!=target.read_bytes():
                problems.append(f"conflicting shared include destination: {dest_name}")
            destinations[dest_name]=target_name
    for name,users in sorted(unmapped.items()):
        problems.append(f"undeclared shared include: {name} (used by {', '.join(sorted(users))})")
    try:
        validate_inventory(names|set(destinations))
    except ValueError as exc:
        problems.append(str(exc))
    if problems:
        raise ValueError("Shared include preflight failed:\n"+'\n'.join(sorted(set(problems))))
    return {'local_literal_includes':local,'external_literal_includes':external,
            'shared_destinations':dict(sorted(destinations.items()))}


def stage_project_sources(sources, stage):
    """Copy tracked crate sources plus the explicit single-source shared inputs."""
    for name,p in sources:
        if name.startswith('crates/') or name in ('Cargo.toml','Cargo.lock','rust-toolchain.toml') or name in SHARED:
            d=stage/name
            d.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(p,d)


def prepare_shared_includes(stage, crate):
    # macOS temp folders can be /var aliases, and Windows temp directories can
    # use short names. Resolve all roots before testing containment.
    stage = stage.resolve()
    crate = crate.resolve()
    if not crate.is_relative_to(stage):
        raise ValueError("crate outside staged tree")
    changed = []
    for source in sorted(crate.rglob("*.rs")):
        if source.is_symlink() or not source.resolve().is_relative_to(crate):
            raise ValueError("nonlocal crate source: " + str(source))
        text = source.read_text(encoding="utf8")

        def replace(match, is_module=False):
            target = (source.parent / match[2]).resolve()
            if target.is_relative_to(crate):
                return match[0]
            if not target.is_relative_to(stage):
                raise ValueError(f"include outside staged tree: {source}: {match[2]}")
            name = target.relative_to(stage).as_posix()
            if name not in SHARED:
                raise ValueError(f"undeclared shared include: {name}")
            if is_module and not external_path_is_rust(name,SHARED[name]):
                raise ValueError(f"external #[path] must map a Rust module: {name}")
            dest = crate / SHARED[name]
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists() and dest.read_bytes() != target.read_bytes():
                raise ValueError(f"conflicting shared include destination: {dest}")
            shutil.copyfile(target, dest)
            local = os.path.relpath(dest, source.parent).replace(os.sep, "/")
            changed.append({"file": source.relative_to(crate).as_posix(), "source": name,
                            "local": dest.relative_to(crate).as_posix()})
            return match[1] + local + match[3]

        rewritten = INCLUDE.sub(replace, text)
        rewritten = PATH_MODULE.sub(lambda match: replace(match, True), rewritten)
        if rewritten != text:
            source.write_text(rewritten, encoding="utf8", newline="\n")
    return changed


def verify_include_inventory(crate):
    crate = crate.resolve()
    # Catch omitted compile-time assets and explicit modules in the normalized
    # archive, even behind cfg(test), cfg(doctest), or disabled features.
    for source in sorted(crate.rglob("*.rs")):
        text=source.read_text(encoding="utf8")
        for reference in (INCLUDE,PATH_MODULE):
            for match in reference.finditer(text):
                lexical=Path(os.path.abspath(source.parent / match[2]))
                target=lexical.resolve()
                if lexical!=target or not target.is_relative_to(crate) or not target.is_file():
                    raise ValueError(f"{crate.name}: missing or nonlocal {source.relative_to(crate)} include/module {match[2]}")


def run(command,env,cwd=ROOT):
    subprocess.run(command,env=env,cwd=cwd,check=True)

def main():
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--output',type=Path,default=ROOT/'dist/crates')
    arg.add_argument('--report',type=Path,default=ROOT/'dist/crate-check.json')
    arg.add_argument('--preflight',action='store_true',help='Check all tracked shared includes without creating archives or running Cargo')
    opts=arg.parse_args()
    sources=list(project())
    names={name for name,_ in sources}
    try:
        preflight=preflight_shared_includes(ROOT,names)
    except ValueError as exc:
        raise SystemExit(str(exc))
    prepared_inputs=input_snapshot(ROOT,names,'crates')
    missing_binding=set(preflight['shared_destinations'].values())-set(prepared_inputs['files'])
    if missing_binding:
        raise SystemExit("Shared input missing from crate build binding: "+', '.join(sorted(missing_binding)))
    if opts.preflight:
        print(json.dumps({**preflight,'bound_source_files':len(prepared_inputs['files'])},indent=2))
        return
    opts.output.mkdir(exist_ok=True,parents=True)
    options=build_options(ROOT,os.environ,'crates')
    tools=tool_versions(ROOT,os.environ,'crates')
    with tempfile.TemporaryDirectory() as work:
        top=Path(work).resolve()
        stage=top/'sources'
        final=top/'unpacked'
        final.mkdir()
        # Generate standalone manifest versions and copy both license files into each tarball.
        stage_project_sources(sources,stage)
        targets=sorted((stage/'crates').glob('*/Cargo.toml'))
        packages={}
        shared={}
        for manifest in targets:
            name=manifest.parent.name
            includes=prepare_shared_includes(stage,manifest.parent)
            if includes:
                shared[name]=includes
            s=manifest.read_text()
            s=re.sub(r'(?m)^(tria(?:-[a-z]+)?\s*=\s*\{\s*)path\s*=',rf'\1version = "={VERSION}", path =',s)
            manifest.write_text(s)
            for lic in ['LICENSE-MIT','LICENSE-APACHE']:
                shutil.copyfile(ROOT/lic,manifest.parent/lic)
            if not (manifest.parent/'README.md').exists():
                desc=tomllib.loads(s)['package']['description']
                (manifest.parent/'README.md').write_text(f'# {name}\n\n{desc}.\n\nPart of Tria.rs {VERSION}. See the distribution for the API guide, tests and implementation limits.\n')
            env={**os.environ,'CARGO_TARGET_DIR':str(top/'packed')}
            # Avoid querying a public index for unpublished Tria packages. The isolated
            # consumer below verifies the actual normalized manifests and binaries.
            run(['cargo','package','--locked','--offline','--allow-dirty','--no-verify','--exclude-lockfile',
                '--manifest-path',str(manifest)],env)
            file=top/'packed/package'/f'{name}-{VERSION}.crate'
            with tarfile.open(file) as archive:
                archive.extractall(final,filter='data')
            verify_include_inventory(final/f'{name}-{VERSION}')
            shutil.copyfile(file,opts.output/file.name)
            packages[name]=hashlib.sha256(file.read_bytes()).hexdigest()
        # The source distribution also carries the original lockfiles.
        patch='\n'.join(f'{n} = {{path={json.dumps(str(final/(n+"-"+VERSION)))}}}' for n in packages)
        config=final/'.cargo/config.toml'
        config.parent.mkdir()
        config.write_text('[patch.crates-io]\n'+patch+'\n', encoding='utf8')
        app=top/'consumer'
        (app/'src').mkdir(parents=True)
        (app/'Cargo.toml').write_text(f'''[package]
name="tria-unpacked-consumer"
version="0.0.0"
edition="2024"
[dependencies]
tria="={VERSION}"
tria-wgpu="={VERSION}"
[patch.crates-io]
{patch}
[profile.dev]
debug=0
''')
        (app/'src/main.rs').write_text('''use tria::prelude::*;
fn gpu_interface(renderer:&mut tria_wgpu::Renderer,frame:&Frame){
    let _=renderer.render_to_rgba(frame,64,64);
}
fn main(){
    let bytes=std::fs::read(std::env::args_os().nth(1).unwrap()).unwrap();
    let mut model=Imported::glb(&bytes).unwrap();
    model.motion.sample(&mut model.stage,0,0.5,Playback::Once).unwrap();
    let frame=model.stage.extract(Mat4::IDENTITY,Vec3::Z,false).unwrap();
    let mut target=SoftwareFramebuffer::new(32,32).unwrap();
    target.render(&frame).unwrap();
    assert_eq!(frame.draws.len(),1);
    assert!(target.depth().iter().any(|z|*z<1.));
    let _=gpu_interface;
    println!("Unpacked library consumer rendered the ribbon pose.");
}
''')
        # Keep all archive-consumer builds independent of the checkout target dir,
        # while sharing one isolated cache across the exact artifact gates.
        env={**os.environ,'CARGO_TARGET_DIR':str(top/'artifact-target'),'CARGO_PROFILE_DEV_DEBUG':'0',
             'CARGO_PROFILE_TEST_DEBUG':'0'}
        run(['cargo','run','--offline','--manifest-path',str(app/'Cargo.toml'),'--',
             str(final/f'tria-{VERSION}/fixtures/ribbon.glb')],env,cwd=top)
        gates={
            'tria-doctests': ['cargo','test','--offline','--doc','--manifest-path',str(final/f'tria-{VERSION}/Cargo.toml')],
            'tria-cli-tests': ['cargo','test','--offline','--test','cli','--manifest-path',
                               str(final/f'tria-{VERSION}/Cargo.toml')],
            'wasm-assets-tests': ['cargo','test','--offline','--lib','--features','assets','--manifest-path',
                                   str(final/f'tria-wasm-{VERSION}/Cargo.toml')],
            'wgpu-viewer-compile': ['cargo','check','--offline','--features','window','--example','viewer','--manifest-path',
                                    str(final/f'tria-wgpu-{VERSION}/Cargo.toml')],
            'wgpu-point-shadow-seam-compile': ['cargo','test','--offline','--no-run','--test','r28_point_shadow_seam_gpu',
                                               '--manifest-path',str(final/f'tria-wgpu-{VERSION}/Cargo.toml')],
            'wgpu-raw-mask-compile': ['cargo','test','--offline','--no-run','--test','r29_raw_mask_gpu',
                                       '--test','r29_raw_mask_segments_gpu','--manifest-path',
                                       str(final/f'tria-wgpu-{VERSION}/Cargo.toml')],
        }
        for gate in gates.values():
            run(gate,env,cwd=final)
        current_inputs=input_snapshot(ROOT,{name for name,_ in project()},'crates')
        if current_inputs!=prepared_inputs or build_options(ROOT,os.environ,'crates')!=options:
            raise ValueError('Crate build inputs or options changed during packaging; rerun')
        artifact_digests={CRATES+name+'-'+VERSION+'.crate':digest for name,digest in packages.items()}
        binding=make_binding('crates',prepared_inputs,artifact_digests,tools,options)
        report={'version':VERSION,'sha256':packages,'archive_includes':'passed',
                'shared_includes':shared,'extracted_consumer':'passed',
                'archive_gates':dict.fromkeys(gates,'passed'),'binding':binding}
        text=json.dumps(report,indent=2)+'\n'
        # Preserve the standard distribution sidecar even if an independent
        # evidence report is requested outside the dist folder.
        canonical=opts.output.parent/'crate-check.json'
        canonical.write_text(text,encoding='utf8',newline='\n')
        if opts.report.resolve()!=canonical.resolve():
            opts.report.parent.mkdir(parents=True,exist_ok=True)
            opts.report.write_text(text,encoding='utf8',newline='\n')

if __name__=='__main__':
    main()
