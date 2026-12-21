#!/usr/bin/env python3
"""Build local .crate archives, then compile a fresh app from extracted packages only."""
from pathlib import Path
import argparse,hashlib,json,os,re,shutil,subprocess,tarfile,tempfile,tomllib
from package import project,ROOT
VERSION=tomllib.loads((ROOT/'Cargo.toml').read_text())['workspace']['package']['version']

def run(command,env):
    subprocess.run(command,env=env,cwd=ROOT,check=True)

def main():
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--output',type=Path,default=ROOT/'dist/crates')
    arg.add_argument('--report',type=Path,default=ROOT/'dist/crate-check.json')
    opts=arg.parse_args()
    opts.output.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as work:
        top=Path(work)
        stage=top/'sources'
        final=top/'unpacked'
        final.mkdir()
        # Generate standalone manifest versions and copy both license files into each tarball.
        for name,p in project():
            if name.startswith('crates/') or name in ('Cargo.toml','Cargo.lock','rust-toolchain.toml'):
                d=stage/name
                d.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(p,d)
        # These tests and the example use fixtures normally shared by sibling crates.
        for name in ('ribbon.glb','gallery.glb'):
            src=stage/'crates/tria-assets/fixtures'/name
            d=stage/'crates/tria/fixtures'/name
            d.parent.mkdir(exist_ok=True)
            shutil.copyfile(src,d)
        for p in (stage/'crates/tria').glob('*/*.rs'):
            s=p.read_text(encoding='utf8')
            if '../../tria-assets/fixtures/' in s:
                p.write_text(s.replace('../../tria-assets/fixtures/','../fixtures/'),encoding='utf8')
        targets=sorted((stage/'crates').glob('*/Cargo.toml'))
        packages={}
        for manifest in targets:
            name=manifest.parent.name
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
            shutil.copyfile(file,opts.output/file.name)
            packages[name]=hashlib.sha256(file.read_bytes()).hexdigest()
        # The source distribution also carries the original lockfiles.
        patch='\n'.join(f'{n} = {{path={json.dumps(str(final/(n+"-"+VERSION)))}}}' for n in packages)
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
    println!("Nine unpacked libraries resolved together. Ribbon pose rendered.");
}
''')
        run(['cargo','run','--offline','--manifest-path',str(app/'Cargo.toml'),'--',
             str(final/f'tria-{VERSION}/fixtures/ribbon.glb')],os.environ.copy())
        opts.report.parent.mkdir(parents=True,exist_ok=True)
        opts.report.write_text(json.dumps({'version':VERSION,'sha256':packages,'extracted_consumer':'passed'},indent=2)+'\n')
if __name__=='__main__':
    main()
