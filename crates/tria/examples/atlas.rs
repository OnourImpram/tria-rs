//! Offline GLB to PPM. No window or graphics adapter required.
use tria::prelude::*;
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let model = Imported::glb(include_bytes!("../../tria-assets/fixtures/gallery.glb"))?;
    for warning in model.warnings {
        eprintln!("{warning}")
    }
    let eye = Vec3::new(5.5, 4.3, 7.9);
    let vp = Mat4::perspective_rh_zo(32f32.to_radians(), 1.25, 0.05, 120.)
        .unwrap()
        .mul_mat4(Mat4::look_at_rh(eye, Vec3::new(0., 2., 0.), Vec3::Y).unwrap());
    let frame = model.stage.frame(vp, eye)?;
    let mut target = SoftwareFramebuffer::new(1000, 800).unwrap();
    target.render(&frame)?;
    EffectChain::new(vec![
        Effect::Bloom {
            threshold: 0.6,
            strength: 0.44,
            radius: 10,
        },
        Effect::Vignette(0.38),
    ])?
    .apply(&mut target)?;
    target.write_ppm(
        std::env::args_os()
            .nth(1)
            .unwrap_or_else(|| "atlas.ppm".into()),
    )?;
    println!(
        "{} draws, {} indexed triangles",
        frame.draws.len(),
        frame
            .draws
            .iter()
            .map(|d| d.mesh.triangle_count())
            .sum::<usize>()
    );
    Ok(())
}
