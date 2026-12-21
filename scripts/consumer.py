#!/usr/bin/env python3
"""Exercise the library outside all three workspaces, against only the public API."""
from pathlib import Path
import json,subprocess,tempfile
root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as folder:
    project=Path(folder)
    source=project/'src'
    source.mkdir()
    manifest=project/'Cargo.toml'
    manifest.write_text('[package]\nname="tria-consumer"\nversion="0.0.0"\nedition="2024"\n'
                        '[dependencies]\ntria = { path='+json.dumps(str(root/'crates/tria'))+' }\n',encoding='utf8')
    (source/'main.rs').write_text('''use tria::prelude::*;
fn main()->Result<(),Box<dyn std::error::Error>> {
    let bytes=std::fs::read(std::env::args_os().nth(1).unwrap())?;
    let mut object=Imported::glb(&bytes)?;
    object.motion.sample(&mut object.stage,0,0.5,Playback::Once)?;
    let eye=Vec3::Z*4.;
    let cam=PerspectiveCamera::new(eye,Vec3::ZERO,Vec3::Y,1.,1.,0.01,100.)?;
    let frame=object.stage.frame(cam.view_projection_matrix()?,eye)?;
    let mut img=SoftwareFramebuffer::new(256,256).unwrap();
    img.render(&frame)?;
    let selected=frame.picker()?.pick(cam.ray_from_ndc(0.,0.)?).unwrap();
    assert_eq!(object.stage.scene.node(selected.node).unwrap().name(),"Ribbon");
    assert!(img.depth()[128*256+128]<1.);
    println!("Consumer rendered and picked Ribbon, {} triangles",frame.draws[0].mesh.triangle_count());
    Ok(())
}
''',encoding='utf8')
    subprocess.run(['cargo','run','--offline','--manifest-path',str(manifest),'--',str(root/'crates/tria-assets/fixtures/ribbon.glb')],cwd=root,check=True)
    import re
    readme=(root/'README.md').read_text(encoding='utf8')
    sample=re.findall(r'```rust\n(.+?)\n```',readme,re.DOTALL)[0]
    (source/'main.rs').write_text(sample.replace('"copper.ppm"',json.dumps(str(project/'copper.ppm'))),encoding='utf8')
    subprocess.run(['cargo','run','--offline','--manifest-path',str(manifest)],cwd=root,check=True)
    data=(project/'copper.ppm').read_bytes()
    assert data.startswith(b'P6') and len(data)>512*512*3
    print('README rendered a 512 x 512 PPM and the center ray selected Copper')
