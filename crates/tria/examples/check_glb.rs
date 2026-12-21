//! Read one GLB from stdin. Fit bounds, sample every clip and count non-background pixels.
//! Uses the public facade. Does not need a GPU, a window, or a source model on disk.
use std::io::{self, Read};
use tria::prelude::*;
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut bytes = vec![];
    io::stdin()
        .take(64 * 1024 * 1024 + 1)
        .read_to_end(&mut bytes)?;
    let mut object = Imported::glb(&bytes)?;
    let mut pixels = SoftwareFramebuffer::new(192, 144).ok_or("framebuffer")?;
    let mut cover = Vec::new();
    let mut triangles = 0;
    let clips: Vec<_> = object
        .motion
        .clips()
        .map(|(_, duration)| duration)
        .collect();
    for pose in 0..=clips.len() {
        if pose > 0 {
            object.motion.sample(
                &mut object.stage,
                pose - 1,
                clips[pose - 1] * 0.5,
                Playback::Once,
            )?
        }
        let snapshot = object.stage.extract(Mat4::IDENTITY, Vec3::Z, false)?;
        let bounds = snapshot
            .draws
            .iter()
            .filter_map(|d| d.mesh.bounds()?.transformed(d.model))
            .reduce(Aabb::union)
            .ok_or("empty")?;
        let r = bounds.half_extents().length();
        let target = bounds.center();
        let eye = target + Vec3::new(0.87, 0.48, 2.44) * r;
        let cam = PerspectiveCamera::new(eye, target, Vec3::Y, 0.94, 4. / 3., r * 0.02, r * 6.)?;
        let mut frame = object.stage.frame(cam.view_projection_matrix()?, eye)?;
        frame.clear = [0., 0., 0., 0.];
        triangles = frame
            .draws
            .iter()
            .map(|d| d.mesh.triangle_count())
            .sum::<usize>();
        if triangles > 2_000_000 {
            return Err("probe triangle limit".into());
        }
        pixels.render(&frame)?;
        cover.push(pixels.pixels().iter().filter(|v| v[3] > 0).count());
    }
    println!(
        "{{\"triangles\":{triangles},\"warnings\":{},\"covered\":{cover:?}}}",
        object.warnings.len()
    );
    if cover.contains(&0) {
        return Err("empty projection".into());
    }
    Ok(())
}
