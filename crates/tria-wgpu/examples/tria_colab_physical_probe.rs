//! A standalone native diagnostic overlay for accepted R68 (not engine code).
//! Actual hardware and adapter identity are mandatory; no software fallback.
use std::{
    error::Error,
    fs::{self, File},
    io::{BufWriter, Write},
    path::Path,
    sync::Arc,
    time::{Instant, SystemTime, UNIX_EPOCH},
};
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, NodeShadows, Sun, ToneMapMode, encode_png};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, Stats, wgpu};

const COUNTS: [usize; 3] = [256, 1024, 4096];
const WARMUP: usize = 8;
const SAMPLES: usize = 20;

fn stamp() -> u128 {
    SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_millis()
}

fn geometry(n: usize, i: usize, phase: usize) -> (f32, f32, usize) {
    // All requested counts are exact squares. The phase-B motion is only a
    // small cell-relative horizontal translation; every center stays visible.
    let side = match n { 256 => 16, 1024 => 32, 4096 => 64, _ => unreachable!() };
    let cell = 2.0 / side as f32;
    let x = -1.0 + (i % side) as f32 * cell + 0.5 * cell
        + if phase == 1 { 0.125 * cell } else { 0.0 };
    let y = 1.0 - (i / side) as f32 * cell - 0.5 * cell;
    (x, y, (i + phase) % 2)
}

fn make_frames(n: usize) -> Result<[Frame; 2], Box<dyn Error>> {
    let side = match n { 256 => 16, 1024 => 32, 4096 => 64, _ => unreachable!() };
    let cell = 2.0 / side as f32;
    let mesh = Arc::new(MeshData::cuboid(cell * 0.6, cell * 0.6, cell * 0.5)?);
    assert_eq!(mesh.triangle_count(), 12);
    let colors = [
        Arc::new(Material { unlit: true, base_color: [1., 0., 0., 1.], ..Default::default() }),
        Arc::new(Material { unlit: true, base_color: [0., 1., 0., 1.], ..Default::default() }),
    ];
    let mut a = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.0);
    a.clear = [0.; 4];
    a.ambient = [0.; 3];
    a.sun = Sun { direction: Vec3::Z, color: [0.; 3] };
    a.lights.sun = Some(a.sun);
    a.lights.hemisphere = None;
    a.lights.environment = None;
    a.environment = None;
    a.csm = None;
    a.post_process.tone_map = ToneMapMode::Linear;
    let mut b = a.clone();
    let mut scene = Scene::new();
    for i in 0..n {
        let id = scene.add_root(Node::new("native Colab physical cube"))?;
        for (phase, f) in [&mut a, &mut b].into_iter().enumerate() {
            let (x, y, color) = geometry(n, i, phase);
            f.draws.push(Draw::new(
                id, Arc::clone(&mesh), Arc::clone(&colors[color]),
                Mat4::from_translation(Vec3::new(x, y, 0.5)),
            )?.with_shadows(NodeShadows { cast: false, receive: false }));
        }
    }
    a.validate()?;
    b.validate()?;
    Ok([a, b])
}

fn assert_stats(s: Stats, n: usize, warm: bool) {
    assert_eq!(s.instances as usize, n);
    assert_eq!(s.triangles, (n as u64) * 12);
    assert_eq!(s.color_draws, 1);
    assert_eq!(s.shadow_draws, 0);
    assert_eq!(s.resident_meshes, 1);
    assert_eq!(s.resident_textures, 0);
    if warm {
        assert_eq!(s.mesh_uploads + s.texture_uploads, 0);
    }
}

fn verify_pixels(rgba: &[u8], n: usize, phase: usize, width: u32, height: u32) {
    assert_eq!(rgba.len(), width as usize * height as usize * 4);
    assert_eq!(&rgba[..4], &[0, 0, 0, 0]);
    assert_eq!(&rgba[rgba.len() - 4..], &[0, 0, 0, 0]);
    for i in 0..n {
        let (x, y, color) = geometry(n, i, phase);
        let px = ((x + 1.0) * 0.5 * width as f32).floor() as usize;
        let py = ((1.0 - y) * 0.5 * height as f32).floor() as usize;
        let p = (py * width as usize + px) * 4;
        let expected = if color == 0 { [255, 0, 0, 255] } else { [0, 255, 0, 255] };
        assert_eq!(&rgba[p..p + 4], &expected, "n={n} phase={phase} object={i}");
    }
}

fn positive_adapter(renderer: &Renderer, samples: u32) {
    let info = renderer.adapter_info();
    assert_eq!(info.vendor, 0x10de, "selected adapter is not NVIDIA");
    assert_eq!(info.device_type, wgpu::DeviceType::DiscreteGpu);
    assert_eq!(info.backend, wgpu::Backend::Vulkan);
    assert!(info.name.to_lowercase().contains("rtx pro 6000"), "unexpected hardware: {info:?}");
    assert_eq!(renderer.tier(), RenderTier::WebGpuFull);
    assert_eq!(renderer.sample_count(), samples);
    assert_eq!(renderer.hdr_format(), wgpu::TextureFormat::Rgba16Float);
    println!("TRIA_PHYSICAL_ADAPTER samples={samples} vendor=0x{:04x} device=0x{:04x} backend={:?} type={:?} tier={:?} hdr={:?} name={:?} driver={:?} driver_info={:?}",
             info.vendor, info.device, info.backend, info.device_type, renderer.tier(), renderer.hdr_format(), info.name, info.driver, info.driver_info);
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args().collect();
    assert_eq!(args.len(), 4, "usage: native-probe OUT WIDTH HEIGHT");
    let root = Path::new(&args[1]);
    let width: u32 = args[2].parse()?;
    let height: u32 = args[3].parse()?;
    assert!((width, height) == (1920, 1080) || (width, height) == (3840, 2160));
    fs::create_dir(root)?;
    let mut csv = BufWriter::new(File::create(root.join("latency.tsv"))?);
    writeln!(csv, "samples\tobjects\tworkload\titeration\tphase\tnanoseconds\tinstances\ttriangles\tcolor_draws\tshadow_draws\tmesh_uploads\ttexture_uploads\tresident_meshes\tresident_textures")?;

    for samples in [1, 4] {
        println!("TRIA_PHYSICAL_STAGE event=device-start samples={samples} timestamp_ms={}", stamp());
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: false, force_tier1: false, sample_count: samples, shadow_size: 0,
        }))?;
        positive_adapter(&gpu, samples);
        let target = gpu.device().create_texture(&wgpu::TextureDescriptor {
            label: Some("Colab native fixed offscreen target"),
            size: wgpu::Extent3d { width, height, depth_or_array_layers: 1 },
            mip_level_count: 1, sample_count: 1, dimension: wgpu::TextureDimension::D2,
            format: gpu.format(),
            usage: wgpu::TextureUsages::RENDER_ATTACHMENT | wgpu::TextureUsages::COPY_SRC,
            view_formats: &[],
        });
        for n in COUNTS {
            gpu.clear_cache();
            let frames = make_frames(n)?;
            let cold = gpu.render_to_rgba(&frames[0], width, height)?;
            assert_stats(cold.stats, n, false);
            verify_pixels(&cold.rgba, n, 0, width, height);
            assert_eq!(cold.stats.mesh_uploads, 1);
            assert_eq!(cold.stats.texture_uploads, 0);
            println!("TRIA_PHYSICAL_COLD samples={samples} objects={n} mesh_uploads={} texture_uploads={} resident_meshes={} resident_textures={} timestamp_ms={}",
                     cold.stats.mesh_uploads,cold.stats.texture_uploads,cold.stats.resident_meshes,cold.stats.resident_textures,stamp());

            for (phase, frame) in frames.iter().enumerate() {
                let first = gpu.render_to_rgba(frame, width, height)?;
                let repeat = gpu.render_to_rgba(frame, width, height)?;
                assert_stats(first.stats, n, true);
                assert_stats(repeat.stats, n, true);
                verify_pixels(&first.rgba, n, phase, width, height);
                assert_eq!(first.rgba, repeat.rgba);
                if phase == 0 { assert_eq!(cold.rgba, first.rgba); }
                else { assert_ne!(cold.rgba, first.rgba); }
                let stem = format!("s{samples}-n{n}-p{phase}");
                fs::write(root.join(format!("{stem}.rgba")), &first.rgba)?;
                fs::write(root.join(format!("{stem}-repeat.rgba")), &repeat.rgba)?;
                fs::write(root.join(format!("{stem}.png")), encode_png(width,height,&first.rgba).unwrap())?;
            }
            for workload in ["static", "dynamic"] {
                println!("TRIA_PHYSICAL_STAGE event=warm-start samples={samples} objects={n} workload={workload} timestamp_ms={}",stamp());
                for i in 0..WARMUP {
                    let phase = if workload == "dynamic" {i % 2} else {0};
                    let s = gpu.render(&frames[phase], &target)?;
                    let _ = gpu.device().poll(wgpu::Maintain::Wait);
                    gpu.check_errors()?;
                    assert_stats(s,n,true);
                }
                println!("TRIA_PHYSICAL_STAGE event=measure-start samples={samples} objects={n} workload={workload} timestamp_ms={}",stamp());
                for i in 0..SAMPLES {
                    let phase = if workload == "dynamic" {i % 2} else {0};
                    let started = Instant::now();
                    let s = gpu.render(&frames[phase], &target)?;
                    let _ = gpu.device().poll(wgpu::Maintain::Wait);
                    gpu.check_errors()?;
                    let ns=started.elapsed().as_nanos();
                    assert_stats(s,n,true);
                    assert!(ns>0);
                    writeln!(csv,"{samples}\t{n}\t{workload}\t{i}\t{phase}\t{ns}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                             s.instances,s.triangles,s.color_draws,s.shadow_draws,s.mesh_uploads,s.texture_uploads,s.resident_meshes,s.resident_textures)?;
                }
                csv.flush()?;
                println!("TRIA_PHYSICAL_STAGE event=measure-end samples={samples} objects={n} workload={workload} timestamp_ms={}",stamp());
            }
            let restored=gpu.render_to_rgba(&frames[0],width,height)?;
            assert_stats(restored.stats,n,true);
            assert_eq!(restored.rgba,cold.rgba);
            fs::write(root.join(format!("s{samples}-n{n}-post.rgba")), &restored.rgba)?;
            gpu.check_errors()?;
        }
        gpu.clear_cache();
        let _ = gpu.device().poll(wgpu::Maintain::Wait);
        gpu.check_errors()?;
        drop(target);
        drop(gpu);
        println!("TRIA_PHYSICAL_STAGE event=device-drop samples={samples} timestamp_ms={}",stamp());
    }
    println!("TRIA_PHYSICAL_DONE profiles=2 scene_sizes=3 workloads=12 samples=240 raw=30 png=12 width={width} height={height}");
    Ok(())
}
