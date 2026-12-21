//! Save actual CPU and GPU frames, compare output, and emit wall-clock CSV.
use std::{fs::File, io::BufWriter, path::Path, time::Instant};
use tria::prelude::*;
use tria_studio::Exhibit;
use tria_wgpu::{Options, Renderer};
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
fn save(path: &Path, rgba: &[u8], w: u32, h: u32) -> Result<()> {
    let mut encoder = png::Encoder::new(BufWriter::new(File::create(path)?), w, h);
    encoder.set_color(png::ColorType::Rgba);
    encoder.set_depth(png::BitDepth::Eight);
    let mut file = encoder.write_header()?;
    file.write_image_data(rgba)?;
    file.finish()?;
    Ok(())
}
fn main() -> Result<()> {
    let out = std::env::args_os()
        .nth(1)
        .unwrap_or_else(|| "captures".into());
    let out = Path::new(&out);
    std::fs::create_dir_all(out)?;
    let mut gpu = pollster::block_on(Renderer::headless(Options {
        shadow_size: 0,
        ..Default::default()
    }))?;
    eprintln!("Adapter {:?}", gpu.adapter_info());
    let (w, h) = (641, 480);
    let mut cpu = SoftwareFramebuffer::new(w, h).unwrap();
    let mut high = pollster::block_on(Renderer::headless(Options {
        shadow_size: 1536,
        sample_count: 4,
        ..Default::default()
    }))?;
    println!("scene,backend,sample,microseconds");
    for mode in 0..3 {
        let mut scene = Exhibit::new(mode)?;
        let spec = tria_studio::SCENE_SPECS[mode as usize];
        let (mut f, cam) = scene.frame(
            w as f32 / h as f32,
            0.,
            spec.default_yaw,
            spec.default_pitch,
            spec.default_zoom,
            -0.28,
        )?;
        let name = scene.select(&f, cam, 0., 0.)?;
        if mode == 0 {
            assert!(!name.is_empty())
        }
        let mut parity_f = f.clone();
        parity_f.csm = None;
        parity_f.environment = None;
        parity_f.post_process = PostProcessConfig::default();
        cpu.render(&parity_f)?;
        let image = gpu.render_to_rgba(&parity_f, w, h)?;
        eprintln!(
            "Scene {mode} ({}) pick {name:?} {:?}",
            spec.title, image.stats
        );
        let count = cpu.depth().iter().filter(|&&d| d < 1.).count();
        assert!(count > 2000);
        let delta: u64 = image
            .rgba
            .iter()
            .zip(cpu.rgba8())
            .map(|(a, b)| a.abs_diff(*b) as u64)
            .sum();
        let mae = delta as f64 / (3. * count as f64);
        eprintln!(
            "Scene {mode} covered {count} pixels. Absolute error / (3 × CPU covered pixels) = {mae:.5}"
        );
        assert!(mae < 4.0, "CPU / GPU mismatch");
        save(&out.join(format!("cpu-{mode}.png")), cpu.rgba8(), w, h)?;
        save(&out.join(format!("gpu-{mode}.png")), &image.rgba, w, h)?;
        f.view_projection = cam.view_projection_matrix()?;
        let photo = high.render_to_rgba(&f, 1440, 1080)?;
        save(
            &out.join(format!("gallery-{mode}.png")),
            &photo.rgba,
            1440,
            1080,
        )?;
        for i in 0..15 {
            for cpu_first in [i % 2 == 0, i % 2 != 0] {
                let now = Instant::now();
                let label = if cpu_first {
                    cpu.render(&parity_f)?;
                    "cpu"
                } else {
                    let g = gpu.render_to_rgba(&parity_f, w, h)?;
                    assert_eq!(g.stats.mesh_uploads, 0);
                    assert_eq!(g.stats.texture_uploads, 0);
                    "wgpu_readback"
                };
                println!("{mode},{label},{i},{}", now.elapsed().as_micros());
            }
        }
    }
    Ok(())
}
