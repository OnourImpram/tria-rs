//! Test-first actual opaque command recording/replay and full image controls.
//! Logical Stats remain scene draws; observer counts only native encoder calls.
use super::*;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{CsmSettings, Draw, Material, NodeShadows, ToneMapMode};
use tria_scene::{Node, Scene};

const W: u32 = 192;
const H: u32 = 160;
const PALETTE: [[f32; 4]; 4] = [
    [1.0, 0.0, 0.0, 1.0],
    [0.0, 1.0, 0.0, 1.0],
    [0.0, 0.0, 1.0, 1.0],
    [1.0, 1.0, 0.0, 1.0],
];
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];

fn grid(n: usize, shared: bool) -> Frame {
    let mut scene = Scene::new();
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.0);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
    let columns = if n <= 128 { 16 } else { 32 };
    let rows = n.div_ceil(columns);
    let cell = Vec3::new(2.0 / columns as f32, 2.0 / rows as f32, 0.0);
    let geometry = || Arc::new(MeshData::plane(0.70 * cell.x, 0.70 * cell.y).unwrap());
    let shared_source = shared.then(geometry);
    let materials = PALETTE.map(|base_color| {
        Arc::new(Material {
            unlit: true,
            base_color,
            ..Default::default()
        })
    });
    for i in 0..n {
        let mesh = shared_source.clone().unwrap_or_else(geometry);
        let node = scene
            .add_root(Node::new("R54 distinct opaque allocation"))
            .unwrap();
        let x = -1.0 + (i % columns) as f32 * cell.x + 0.5 * cell.x;
        let y = 1.0 - (i / columns) as f32 * cell.y - 0.5 * cell.y;
        frame.draws.push(
            Draw::new(
                node,
                mesh,
                materials[i % 4].clone(),
                Mat4::from_translation(Vec3::new(x, y, 0.5)),
            )
            .unwrap()
            .with_shadows(NodeShadows {
                cast: false,
                receive: true,
            }),
        );
    }
    let unique = frame
        .draws
        .iter()
        .map(|d| Arc::as_ptr(&d.mesh))
        .collect::<std::collections::HashSet<_>>();
    assert_eq!(unique.len(), if shared { 1 } else { n });
    frame
}

fn pixel(image: &[u8], width: u32, height: u32, source: &Draw) -> [u8; 4] {
    let x = ((source.model.elements[12] + 1.0) * 0.5 * width as f32) as usize;
    let y = ((1.0 - source.model.elements[13]) * 0.5 * height as f32) as usize;
    image[(y * width as usize + x) * 4..(y * width as usize + x) * 4 + 4]
        .try_into()
        .unwrap()
}
fn rgba(color: [f32; 4]) -> [u8; 4] {
    color.map(|x| (x * 255.0) as u8)
}
fn write_raw(name: &str, data: &[u8]) {
    if let Some(dir) = std::env::var_os("TRIA_R54_BUNDLE_EVIDENCE") {
        let path = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&path).unwrap();
        std::fs::write(path.join(name), data).unwrap();
    }
}

#[derive(Clone, Copy, Debug)]
enum Kind {
    Cold,
    Record,
    Replay,
    Fallback,
}
struct Pair {
    gpu: Renderer,
    direct: Renderer,
    mode: usize,
    rows: usize,
    red: usize,
    token: u64,
}
impl Pair {
    fn new(mode: usize) -> Self {
        let (force_tier1, samples, tier) = MODES[mode];
        let options = Options {
            force_fallback_adapter: true,
            force_tier1,
            sample_count: samples,
            ..Default::default()
        };
        let create = || {
            pollster::block_on(Renderer::headless(options)).expect("actual software Vulkan adapter")
        };
        let gpu = create();
        let mut direct = create();
        direct.r54_force_direct = true;
        for r in [&gpu, &direct] {
            assert_eq!(r.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(r.adapter_info().device_type, wgpu::DeviceType::Cpu);
            assert_eq!(r.tier(), tier);
            assert_eq!(r.sample_count(), samples);
            assert_eq!(r.hdr_format(), wgpu::TextureFormat::Rgba16Float);
            assert_eq!(r.supports_first_instance, !force_tier1);
        }
        assert_eq!(gpu.adapter_info(), direct.adapter_info());
        println!(
            "R54_ADAPTER mode={mode} {tier:?} samples={samples} {:?}",
            gpu.adapter_info()
        );
        Self {
            gpu,
            direct,
            mode,
            rows: 0,
            red: 0,
            token: 0,
        }
    }
    fn row(
        &mut self,
        name: &str,
        frame: &Frame,
        kind: Kind,
        size: [u32; 2],
        grid_probes: bool,
    ) -> crate::RenderedImage {
        let [w, h] = size;
        let reference = self.direct.render_to_rgba(frame, w, h).unwrap();
        let actual = self.gpu.render_to_rgba(frame, w, h).unwrap();
        let a = self.gpu.r54_trace;
        let b = self.direct.r54_trace;
        let state = self.gpu.r54_cache_state();
        assert!(self.direct.r54_force_direct);
        assert_eq!(self.direct.r54_cache_state(), (0, false));
        assert_eq!((b.created, b.recorded, b.executed, b.serial), (0, 0, 0, 0));
        assert_eq!(actual.stats, reference.stats, "{name} stats");
        assert_eq!(actual.rgba, reference.rgba, "{name} RGBA");
        assert_eq!(actual.rgba.len(), (w * h * 4) as usize);
        assert!(actual.rgba.as_chunks::<4>().0.iter().all(|p| p[3] == 255));
        assert!(
            actual
                .rgba
                .as_chunks::<4>()
                .0
                .iter()
                .filter(|p| p[..3] != [0, 0, 0])
                .count()
                > 24
        );
        if grid_probes {
            assert_eq!(actual.stats.instances, frame.draws.len() as u32);
            assert_eq!(actual.stats.triangles, frame.draws.len() as u64 * 2);
            for d in &frame.draws {
                assert_eq!(
                    pixel(&actual.rgba, w, h, d),
                    rgba(d.material.base_color),
                    "{name} center"
                );
            }
            assert_eq!(actual.rgba[..4], [0, 0, 0, 255]);
        }
        let observed_kind = if self.mode == 2 { Kind::Fallback } else { kind };
        let slots = b.direct as usize;
        let target = match observed_kind {
            Kind::Cold => {
                a.direct == b.direct
                    && a.created == 0
                    && a.recorded == 0
                    && a.executed == 0
                    && a.serial == 0
                    && state == (slots, false)
            }
            Kind::Record => {
                a.direct == 0
                    && a.created == 1
                    && a.recorded == b.direct
                    && a.executed == 1
                    && a.serial > self.token
                    && state == (slots, true)
            }
            Kind::Replay => {
                a.direct == 0
                    && a.created == 0
                    && a.recorded == 0
                    && a.executed == 1
                    && a.serial != 0
                    && a.serial == self.token
                    && state == (slots, true)
            }
            Kind::Fallback => {
                a.direct == b.direct
                    && a.created == 0
                    && a.recorded == 0
                    && a.executed == 0
                    && a.serial == 0
                    && state == (0, false)
            }
        };
        if a.executed > 0 {
            self.token = a.serial;
        }
        if matches!(observed_kind, Kind::Fallback) {
            assert!(target, "healthy direct path {name}");
        } else {
            assert!(b.direct >= 128 && b.direct <= 1024);
            assert_eq!(reference.stats.color_draws, b.direct);
        }
        self.red += usize::from(!target);
        self.rows += 1;
        self.gpu.check_errors().unwrap();
        self.direct.check_errors().unwrap();
        write_raw(&format!("mode{}-{name}.rgba", self.mode), &actual.rgba);
        write_raw(
            &format!("mode{}-{name}.stats", self.mode),
            format!("{:?}\n", actual.stats).as_bytes(),
        );
        println!(
            "R54_ROW mode={} {name} expected={observed_kind:?} direct={} created={} recorded={} executed={} serial={} slots={} ready={} logical={} instances={} triangles={} shadow={} resident={} uploads={} reference_direct={} width={w} height={h} exact=true target={target}",
            self.mode,
            a.direct,
            a.created,
            a.recorded,
            a.executed,
            a.serial,
            state.0,
            state.1,
            actual.stats.color_draws,
            actual.stats.instances,
            actual.stats.triangles,
            actual.stats.shadow_draws,
            actual.stats.resident_meshes,
            actual.stats.mesh_uploads,
            b.direct
        );
        actual
    }
}

#[test]
#[ignore = "actual software Vulkan adapter required; use explicit ICD"]
fn r54_static_opaque_bundle_actual_reuse_and_fallback() {
    let mut total_rows = 0;
    let mut total_red = 0;
    for mode in 0..MODES.len() {
        let mut p = Pair::new(mode);
        let mut f = grid(128, false);
        let size = [W, H];
        let cold = p.row("128-cold", &f, Kind::Cold, size, true);
        assert_eq!(cold.stats.color_draws, 128);
        assert_eq!(cold.stats.mesh_uploads, 128);
        assert_eq!(cold.stats.resident_meshes, 128);
        let before = p.gpu.r54_cache_state();
        assert!(matches!(
            p.gpu.render_to_rgba(&f, 0, H),
            Err(GpuError::Size { .. })
        ));
        assert!(matches!(
            p.direct.render_to_rgba(&f, 0, H),
            Err(GpuError::Size { .. })
        ));
        assert_eq!(
            p.gpu.r54_cache_state(),
            before,
            "early extent rejection does not seed/consume a cache entry"
        );
        println!("R54_REJECT mode={mode} typed_size=true cache_unchanged=true");
        for (name, kind) in [
            ("128-record", Kind::Record),
            ("128-replay-1", Kind::Replay),
            ("128-replay-2", Kind::Replay),
        ] {
            let image = p.row(name, &f, kind, size, true);
            assert_eq!(image.rgba, cold.rgba);
            assert_eq!(image.stats.mesh_uploads, 0);
        }
        f.draws[0].material = f.draws[2].material.clone();
        let color = p.row("128-color", &f, Kind::Replay, size, true);
        assert_ne!(color.rgba, cold.rgba);
        let overlap = f.draws[0].model;
        f.draws[1].set_model(overlap).unwrap();
        let a = p.row("128-overlap", &f, Kind::Replay, size, false);
        assert_eq!(pixel(&a.rgba, W, H, &f.draws[0]), [0, 0, 255, 255]);
        assert_ne!(a.rgba, color.rgba);
        f.draws.swap(0, 1);
        let b = p.row("128-reorder", &f, Kind::Cold, size, false);
        assert_eq!(pixel(&b.rgba, W, H, &f.draws[0]), [0, 255, 0, 255]);
        assert_ne!(b.rgba, a.rgba);
        for (name, kind) in [
            ("128-reorder-record", Kind::Record),
            ("128-reorder-replay", Kind::Replay),
        ] {
            assert_eq!(p.row(name, &f, kind, size, false).rgba, b.rgba);
        }
        let old = Arc::downgrade(&f.draws[0].mesh);
        f.draws[0].mesh = Arc::new(MeshData::plane(0.036, 0.075).unwrap());
        assert_eq!(old.strong_count(), 0, "retired source has no owner");
        let replacement = p.row("128-replace", &f, Kind::Cold, size, false);
        assert_eq!(replacement.stats.mesh_uploads, 1);
        assert_eq!(replacement.stats.resident_meshes, 128);
        assert_ne!(replacement.rgba, b.rgba);
        for (name, kind) in [
            ("128-replace-record", Kind::Record),
            ("128-replace-replay", Kind::Replay),
        ] {
            assert_eq!(p.row(name, &f, kind, size, false).rgba, replacement.rgba);
        }
        let resized = [W + 8, H + 8];
        let a = p.row("128-resize", &f, Kind::Cold, resized, false);
        for (name, kind) in [
            ("128-resize-record", Kind::Record),
            ("128-resize-replay", Kind::Replay),
        ] {
            assert_eq!(p.row(name, &f, kind, resized, false).rgba, a.rgba);
        }
        p.gpu.clear_cache();
        p.direct.clear_cache();
        assert_eq!(p.gpu.r54_cache_state(), (0, false));
        let cold = p.row("128-clear", &f, Kind::Cold, resized, false);
        assert_eq!(cold.stats.mesh_uploads, 128);
        assert_eq!(cold.rgba, a.rgba);
        for (name, kind) in [
            ("128-clear-record", Kind::Record),
            ("128-clear-replay", Kind::Replay),
        ] {
            assert_eq!(p.row(name, &f, kind, resized, false).rgba, a.rgba);
        }
        // Controlled existing already-consumed asynchronous fault marker (not a
        // claimed physical loss). The next mutable boundary must drop reuse.
        p.gpu.faults.lock().unwrap().temporal_backend_fault = true;
        p.direct.faults.lock().unwrap().temporal_backend_fault = true;
        for (name, kind) in [
            ("128-fault-marker", Kind::Cold),
            ("128-fault-record", Kind::Record),
            ("128-fault-replay", Kind::Replay),
        ] {
            assert_eq!(p.row(name, &f, kind, resized, false).rgba, a.rgba);
        }
        // Exclusive initial eligibility. Genuine individual mixed paths.
        let mut mixed = f.clone();
        mixed.draws[5].material = Arc::new(Material {
            unlit: true,
            blend: true,
            base_color: [1.0, 0.0, 1.0, 0.5],
            ..Default::default()
        });
        p.row("128-blend", &mixed, Kind::Fallback, resized, false);
        drop(mixed);
        let mut selected = f.clone();
        selected.draws[8].selected = true;
        p.row("128-selected", &selected, Kind::Fallback, resized, false);
        drop(selected);
        let mut shadow = f.clone();
        shadow.csm = Some(CsmSettings {
            resolution: 64,
            ..Default::default()
        });
        shadow.draws[8].shadows.cast = true;
        assert!(
            p.row("128-shadow", &shadow, Kind::Fallback, resized, false)
                .stats
                .shadow_draws
                > 0
        );
        drop(shadow);
        let mut bloom = f.clone();
        bloom.post_process.bloom_enabled = true;
        p.row("128-bloom", &bloom, Kind::Fallback, resized, false);
        drop(bloom);
        let mut line = f.clone();
        let vertex = |x, y| Vertex {
            position: Vec3::new(x, y, 0.0),
            normal: Vec3::Z,
            uv: [0.0; 2],
        };
        line.draws[9].mesh = Arc::new(
            MeshData::from_lines(vec![vertex(-0.05, -0.05), vertex(0.05, 0.05)], vec![0, 1])
                .unwrap(),
        );
        p.row("128-line", &line, Kind::Fallback, resized, false);
        drop(line);
        for (name, kind) in [
            ("128-return", Kind::Cold),
            ("128-return-record", Kind::Record),
            ("128-return-replay", Kind::Replay),
        ] {
            assert_eq!(p.row(name, &f, kind, resized, false).rgba, a.rgba);
        }
        // Growth also reallocates actual draw-id and storage buffers; do not
        // retain old mesh allocations across new cohorts.
        f = grid(512, false);
        for (name, kind) in [
            ("512-cold", Kind::Cold),
            ("512-record", Kind::Record),
            ("512-replay", Kind::Replay),
        ] {
            assert_eq!(p.row(name, &f, kind, size, true).stats.color_draws, 512);
        }
        f = grid(1024, false);
        for (name, kind) in [
            ("1024-cold", Kind::Cold),
            ("1024-record", Kind::Record),
            ("1024-replay", Kind::Replay),
        ] {
            assert_eq!(p.row(name, &f, kind, size, true).stats.color_draws, 1024);
        }
        f = grid(1025, false);
        assert_eq!(
            p.row("1025-cap", &f, Kind::Fallback, size, true)
                .stats
                .color_draws,
            1025
        );
        f = grid(127, false);
        assert_eq!(
            p.row("127-below", &f, Kind::Fallback, size, true)
                .stats
                .color_draws,
            127
        );
        f = grid(128, true);
        assert_eq!(
            p.row("128-shared", &f, Kind::Fallback, size, true)
                .stats
                .color_draws,
            1
        );
        assert_eq!(p.rows, 38);
        total_rows += p.rows;
        total_red += p.red;
    }
    assert_eq!(total_rows, 114);
    println!("R54_FINISHED rows={total_rows} target_red={total_red}");
    assert_eq!(
        total_red, 0,
        "eligible large warmed streams must reuse real native render bundles; exact controls precede target assertion"
    );
}

// The R55 split pass must invalidate an exclusive R54 bundle without
// introducing stale snapshot state. Read actual stored product depth, not a
// duplicate reference renderer or a claim based solely on pipeline state.
fn r55_depth(renderer: &Renderer, width: u32, height: u32) -> Vec<u8> {
    let pool = renderer.pool.as_ref().unwrap();
    assert!(pool.plan.key.screen_refraction);
    let texture = &pool.slot(pool.plan.res_depth)._texture;
    assert_eq!(texture.format(), wgpu::TextureFormat::Depth32Float);
    assert!(texture.usage().contains(wgpu::TextureUsages::COPY_SRC));
    let row = width * 4;
    let stride = row.next_multiple_of(wgpu::COPY_BYTES_PER_ROW_ALIGNMENT);
    let len = u64::from(stride) * u64::from(height);
    let device = renderer.device();
    let buffer = device.create_buffer(&wgpu::BufferDescriptor {
        label: Some("R55 test-only product depth readback"),
        size: len,
        usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
        mapped_at_creation: false,
    });
    let mut encoder =
        device.create_command_encoder(&wgpu::CommandEncoderDescriptor { label: None });
    encoder.copy_texture_to_buffer(
        wgpu::TexelCopyTextureInfo {
            texture,
            mip_level: 0,
            origin: wgpu::Origin3d::ZERO,
            aspect: wgpu::TextureAspect::DepthOnly,
        },
        wgpu::TexelCopyBufferInfo {
            buffer: &buffer,
            layout: wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(stride),
                rows_per_image: Some(height),
            },
        },
        extent(width, height),
    );
    renderer.queue().submit([encoder.finish()]);
    let slice = buffer.slice(..);
    let (sender, receiver) = std::sync::mpsc::sync_channel(1);
    slice.map_async(wgpu::MapMode::Read, move |r| {
        let _ = sender.send(r);
    });
    let _ = device.poll(wgpu::Maintain::Wait);
    renderer.check_errors().unwrap();
    receiver.try_recv().unwrap().unwrap();
    let mut out = Vec::with_capacity((row * height) as usize);
    {
        let mapped = slice.get_mapped_range();
        for line in mapped.chunks_exact(stride as usize) {
            out.extend_from_slice(&line[..row as usize]);
        }
    }
    buffer.unmap();
    assert_eq!(out.len(), (row * height) as usize);
    out
}

fn r55_camera() -> Frame {
    let eye = Vec3::Z * 4.;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::orthographic_rh_zo(-1., 1., -1., 1., 0.1, 20.).unwrap();
    let mut frame = Frame::new_with_camera(view, projection, eye);
    frame.clear = [0., 0., 0., 1.];
    frame.ambient = [0.; 3];
    frame.lights.sun = None;
    frame.lights.hemisphere = None;
    frame.lights.environment = None;
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame
}

fn r55_sheet(x: [f32; 2], y: [f32; 2], z: f32, tilt: f32, material: Material) -> Draw {
    let normal = Vec3::new(tilt, 0., 1.).try_normalize().unwrap();
    let mesh = MeshData::from_vertices(
        [[x[0], y[0]], [x[1], y[0]], [x[1], y[1]], [x[0], y[1]]]
            .map(|[x, y]| Vertex {
                position: Vec3::new(x, y, z - tilt * x),
                normal,
                uv: [0.; 2],
            })
            .to_vec(),
        vec![0, 1, 2, 0, 2, 3],
    )
    .unwrap();
    let node = Scene::new()
        .add_root(Node::new("R55 native depth/graph fixture"))
        .unwrap();
    Draw::new(node, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY)
        .unwrap()
        .with_shadows(NodeShadows {
            cast: false,
            receive: true,
        })
}

fn r55_glass(color: [f32; 4]) -> Material {
    Material {
        base_color: color,
        metallic: 0.,
        roughness: 0.045,
        ior: 1.5,
        transmission: 1.,
        specular: 0.,
        shading_model: tria_render::ShadingModel::Standard,
        ..Default::default()
    }
}

#[test]
#[ignore = "requires real native software Vulkan Full1 and product depth copy support"]
fn r55_screen_refraction_bundle_depth_and_lifecycle() {
    use crate::{GpuScreenRefractionFallback as F, GpuScreenRefractionStatus as S};
    let mut p = Pair::new(0);
    let mut opaque = r55_camera();
    opaque.draws = grid(128, false).draws;
    let desired = ScreenRefractionSettings { ray_length: 0. };
    let ordinary = p.direct.render_to_rgba(&opaque, W, H).unwrap();
    let cold = p.gpu.render_to_rgba(&opaque, W, H).unwrap();
    assert_eq!(cold.rgba, ordinary.rgba);
    assert_eq!(
        (p.gpu.r54_trace.direct, p.gpu.r54_cache_state()),
        (128, (128, false))
    );
    let warm = p.gpu.render_to_rgba(&opaque, W, H).unwrap();
    assert_eq!(warm.rgba, ordinary.rgba);
    assert_eq!(
        (
            p.gpu.r54_trace.created,
            p.gpu.r54_trace.recorded,
            p.gpu.r54_trace.executed
        ),
        (1, 128, 1)
    );
    let token = p.gpu.r54_trace.serial;
    let (same, status) = p
        .gpu
        .render_to_rgba_with_screen_refraction(&opaque, W, H, desired)
        .unwrap();
    assert_eq!(status, S::NoOpticalDraw);
    assert_eq!(same.rgba, ordinary.rgba);
    assert_eq!(
        (
            p.gpu.r54_trace.serial,
            p.gpu.r54_trace.executed,
            p.gpu.r54_trace.created
        ),
        (token, 1, 0)
    );
    assert!(p.gpu.screen_refraction_pipeline.is_none());
    assert_eq!(p.gpu.r55_trace, (0, 0));
    let (same, status) = p
        .gpu
        .render_to_rgba_with_screen_refraction(
            &opaque,
            W,
            H,
            ScreenRefractionSettings {
                ray_length: f32::NAN,
            },
        )
        .unwrap();
    assert_eq!(
        status,
        S::LegacyFallback(F::Profile(
            tria_render::ScreenRefractionFallback::InvalidSettings
        ))
    );
    assert_eq!(same.rgba, ordinary.rgba);
    assert_eq!(p.gpu.r54_trace.serial, token);
    assert_eq!(p.gpu.r55_trace, (0, 0));

    let mut optical = opaque.clone();
    optical.draws.push(r55_sheet(
        [-0.4, 0.4],
        [-0.4, 0.4],
        1.0,
        0.75,
        r55_glass([0.5, 1., 0.5, 1.]),
    ));
    let mut off = optical.clone();
    off.draws
        .last_mut()
        .unwrap()
        .set_model(Mat4::from_translation(Vec3::X * 10.))
        .unwrap();
    let (off_image, status) = p
        .gpu
        .render_to_rgba_with_screen_refraction(&off, W, H, desired)
        .unwrap();
    let applied = S::Applied {
        snapshot_bytes: W as usize * H as usize * 12,
    };
    assert_eq!(status, applied);
    assert_eq!(off_image.rgba, ordinary.rgba);
    assert_eq!(p.gpu.r55_trace, (2, 1));
    assert_eq!(p.gpu.r54_trace.direct, 128);
    assert_eq!(p.gpu.r54_trace.executed, 0);
    assert_eq!(p.gpu.r54_cache_state(), (0, false));
    let untouched_depth = r55_depth(&p.gpu, W, H);
    let nonclear = untouched_depth
        .as_chunks::<4>()
        .0
        .iter()
        .filter(|&&b| f32::from_le_bytes(b) < 1.)
        .count();
    assert!(nonclear > 1000);
    let (image, status) = p
        .gpu
        .render_to_rgba_with_screen_refraction(&optical, W, H, desired)
        .unwrap();
    assert_eq!(status, applied);
    assert_eq!(image.stats.color_draws, 129);
    assert_eq!(image.stats.instances, 129);
    assert_eq!(image.stats.triangles, 258);
    assert_eq!(image.stats.mesh_uploads, 0);
    assert_eq!(p.gpu.r55_trace, (2, 1));
    assert_eq!(r55_depth(&p.gpu, W, H), untouched_depth);
    let changed = image
        .rgba
        .as_chunks::<4>()
        .0
        .iter()
        .zip(ordinary.rgba.as_chunks::<4>().0.iter())
        .filter(|(a, b)| a != b)
        .count();
    assert!(
        changed > 100,
        "visible optical target despite unchanged depth"
    );
    assert_eq!(&image.rgba[..4], &ordinary.rgba[..4]);
    let bent = ScreenRefractionSettings { ray_length: 1. };
    let (bent_image, status) = p
        .gpu
        .render_to_rgba_with_screen_refraction(&optical, W, H, bent)
        .unwrap();
    assert_eq!(status, applied);
    assert_ne!(bent_image.rgba, image.rgba);
    assert_eq!(r55_depth(&p.gpu, W, H), untouched_depth);
    let (extreme, status) = p
        .gpu
        .render_to_rgba_with_screen_refraction(
            &optical,
            W,
            H,
            ScreenRefractionSettings {
                ray_length: f32::MAX,
            },
        )
        .unwrap();
    assert_eq!(status, applied);
    assert_eq!(
        extreme.rgba, image.rgba,
        "largest finite ray returns guarded straight sample"
    );
    assert_eq!(r55_depth(&p.gpu, W, H), untouched_depth);
    let (again, _) = p
        .gpu
        .render_to_rgba_with_screen_refraction(&optical, W, H, desired)
        .unwrap();
    assert_eq!(again.rgba, image.rgba);
    // Reallocation cannot retain a previous viewport's transient bind group.
    let (resized, status) = p
        .gpu
        .render_to_rgba_with_screen_refraction(&optical, W + 7, H + 5, bent)
        .unwrap();
    assert_eq!(
        status,
        S::Applied {
            snapshot_bytes: (W + 7) as usize * (H + 5) as usize * 12
        }
    );
    let (resized_ref, _) = p
        .direct
        .render_to_rgba_with_screen_refraction(&optical, W + 7, H + 5, bent)
        .unwrap();
    assert_eq!(resized.rgba, resized_ref.rgba);
    let (again, _) = p
        .gpu
        .render_to_rgba_with_screen_refraction(&optical, W, H, desired)
        .unwrap();
    assert_eq!(again.rgba, image.rgba);
    // A real cached-pipeline handle is invalidated at an existing consumed
    // fault-marker boundary (not a simulated physical driver failure claim).
    let old_pipeline = p
        .gpu
        .screen_refraction_pipeline
        .as_ref()
        .unwrap()
        .pipeline
        .clone();
    let old_snapshot = {
        let pool = p.gpu.pool.as_ref().unwrap();
        pool.slot(pool.plan.res_screen_color.unwrap())
            ._texture
            .clone()
    };
    p.gpu.faults.lock().unwrap().temporal_backend_fault = true;
    let (after, _) = p
        .gpu
        .render_to_rgba_with_screen_refraction(&optical, W, H, desired)
        .unwrap();
    assert_eq!(after.rgba, image.rgba);
    assert_ne!(
        p.gpu.screen_refraction_pipeline.as_ref().unwrap().pipeline,
        old_pipeline
    );
    let pool = p.gpu.pool.as_ref().unwrap();
    assert_ne!(
        pool.slot(pool.plan.res_screen_color.unwrap())._texture,
        old_snapshot
    );
    p.gpu.clear_cache();
    assert!(p.gpu.pool.is_none() && p.gpu.screen_refraction_pipeline.is_none());
    let (after, _) = p
        .gpu
        .render_to_rgba_with_screen_refraction(&optical, W, H, desired)
        .unwrap();
    assert_eq!(after.rgba, image.rgba);
    assert_eq!(r55_depth(&p.gpu, W, H), untouched_depth);
    // Return to ordinary exclusive bundle using the original binding proof.
    let cold = p.gpu.render_to_rgba(&opaque, W, H).unwrap();
    assert_eq!(cold.rgba, ordinary.rgba);
    assert_eq!(
        (
            p.gpu.r54_trace.direct,
            p.gpu.r55_trace,
            p.gpu.r54_cache_state()
        ),
        (128, (0, 0), (128, false))
    );
    let record = p.gpu.render_to_rgba(&opaque, W, H).unwrap();
    assert_eq!(record.rgba, ordinary.rgba);
    assert_eq!((p.gpu.r54_trace.created, p.gpu.r54_trace.executed), (1, 1));
    assert!(p.gpu.r54_trace.serial > token);
    let new_token = p.gpu.r54_trace.serial;
    let replay = p.gpu.render_to_rgba(&opaque, W, H).unwrap();
    assert_eq!(replay.rgba, ordinary.rgba);
    assert_eq!(
        (
            p.gpu.r54_trace.serial,
            p.gpu.r54_trace.created,
            p.gpu.r54_trace.executed
        ),
        (new_token, 0, 1)
    );
    println!(
        "R55_LIFECYCLE depth_bytes={} nonclear={nonclear} changed_pixels={changed} old_bundle={token} new_bundle={new_token} copies=2 glass_draws=1 ordinary_exact=true resize_exact=true fault_recreated=true clear_recreated=true extreme_ray_exact=true",
        untouched_depth.len()
    );
}

#[test]
#[ignore = "requires genuine native Full1 Vulkan active shadow receiver"]
fn r55_screen_refraction_retains_real_shadow_receiver() {
    use crate::GpuScreenRefractionStatus as S;
    let mut p = Pair::new(0);
    let mut opaque = r55_camera();
    opaque.sun = tria_render::Sun {
        direction: Vec3::new(0.6, 0., 0.8),
        color: [1.; 3],
    };
    opaque.lights.sun = Some(opaque.sun);
    opaque.csm = Some(CsmSettings {
        resolution: 128,
        ..Default::default()
    });
    let black = Material {
        unlit: true,
        base_color: [0., 0., 0., 1.],
        ..Default::default()
    };
    opaque
        .draws
        .push(r55_sheet([-2., 2.], [-2., 2.], -2., 0., black.clone()));
    let mut blocker = r55_sheet([0.43, 0.77], [-0.17, 0.17], 0.8, 0., black);
    blocker.shadows.cast = true;
    opaque.draws.push(blocker);
    let mut reflective = r55_glass([0., 0., 0., 1.]);
    reflective.specular = 1.;
    reflective.transmission = 0.;
    opaque
        .draws
        .push(r55_sheet([-0.4, 0.4], [-0.4, 0.4], 0., 1. / 3., reflective));
    let [w, h] = [129, 97];
    let mut no_shadow = opaque.clone();
    no_shadow.draws[1].shadows.cast = false;
    let shadowed = p.gpu.render_to_rgba(&opaque, w, h).unwrap();
    let bright = p.gpu.render_to_rgba(&no_shadow, w, h).unwrap();
    assert!(shadowed.stats.shadow_draws > 0);
    let center = |image: &crate::RenderedImage| -> [u8; 4] {
        let i = ((h / 2 * w + w / 2) * 4) as usize;
        image.rgba[i..i + 4].try_into().unwrap()
    };
    assert!(
        center(&bright)[0] > center(&shadowed)[0],
        "real independent shadow receiver"
    );
    let mut through = opaque.clone();
    Arc::make_mut(&mut through.draws.last_mut().unwrap().material).transmission = 1.;
    let (actual, status) = p
        .gpu
        .render_to_rgba_with_screen_refraction(
            &through,
            w,
            h,
            ScreenRefractionSettings { ray_length: 1. },
        )
        .unwrap();
    assert_eq!(
        status,
        S::Applied {
            snapshot_bytes: (w * h) as usize * 12
        }
    );
    assert_eq!(actual.rgba, shadowed.rgba);
    assert_eq!(actual.stats.shadow_draws, shadowed.stats.shadow_draws);
    assert_eq!(p.gpu.r55_trace, (2, 1));
    println!(
        "R55_SHADOW unshadowed={:?} shadowed={:?} actual={:?} shadow_draws={} full_rgba_exact=true",
        center(&bright),
        center(&shadowed),
        center(&actual),
        actual.stats.shadow_draws
    );
}

#[test]
#[ignore = "requires actual Full4 and downlevel1 Vulkan fallback modes"]
fn r55_screen_refraction_unsupported_modes_allocate_no_snapshot() {
    use crate::{GpuScreenRefractionFallback as F, GpuScreenRefractionStatus as S};
    let mut frame = r55_camera();
    frame.draws.push(r55_sheet(
        [-2., 2.],
        [-2., 2.],
        -2.,
        0.,
        Material {
            unlit: true,
            base_color: [0., 0., 1., 1.],
            ..Default::default()
        },
    ));
    frame.draws.push(r55_sheet(
        [-0.4, 0.4],
        [-0.4, 0.4],
        0.,
        0.75,
        r55_glass([1.; 4]),
    ));
    for (force_tier1, samples, expected) in [
        (false, 4, F::UnsupportedSamples),
        (true, 1, F::UnsupportedTier),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1,
            sample_count: samples,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
        assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
        assert_eq!(gpu.sample_count(), samples);
        assert_eq!(
            gpu.tier(),
            if force_tier1 {
                RenderTier::WebGl2Downlevel
            } else {
                RenderTier::WebGpuFull
            }
        );
        let old = gpu.render_to_rgba(&frame, 129, 97).unwrap();
        let (actual, status) = gpu
            .render_to_rgba_with_screen_refraction(
                &frame,
                129,
                97,
                ScreenRefractionSettings { ray_length: 1. },
            )
            .unwrap();
        assert_eq!(status, S::LegacyFallback(expected));
        assert_eq!(old.rgba, actual.rgba);
        assert_eq!(gpu.r55_trace, (0, 0));
        assert!(gpu.screen_refraction_pipeline.is_none());
        let plan = &gpu.pool.as_ref().unwrap().plan;
        assert!(!plan.key.screen_refraction);
        assert!(plan.res_screen_color.is_none() && plan.res_screen_depth.is_none());
        assert!(plan.pass_screen_snapshot.is_none() && plan.pass_screen_glass.is_none());
        println!(
            "R55_ZERO_ALLOC tier={:?} samples={} status={status:?} copies=0 glass=0 snapshot_resources=0 legacy_exact=true",
            gpu.tier(),
            gpu.sample_count()
        );
    }
}

// R56 explicitly owns one panorama source cache; it does not inherit the
// ordinary material/IBL cache or turn a sky into a draw in the Frame.
fn r56_camera() -> Frame {
    let eye = Vec3::Z * 4.;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let proj = Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, W as f32 / H as f32, 0.1, 20.)
        .unwrap();
    let mut frame = Frame::new_with_camera(view, proj, eye);
    frame.clear = [0., 0., 0., 1.];
    frame.ambient = [0.; 3];
    frame.lights.sun = None;
    frame.lights.hemisphere = None;
    frame.lights.environment = None;
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame
}
fn r56_profile(
    map: &tria_render::EnvironmentMap,
    intensity: f32,
) -> tria_render::NativeRenderProfile<'_> {
    tria_render::NativeRenderProfile {
        environment_background: Some(tria_render::EnvironmentBackground {
            source: map,
            intensity,
        }),
        ..Default::default()
    }
}
fn r56_color(map: &tria_render::EnvironmentMap) -> [f32; 4] {
    let tria_render::EnvironmentMap::EquirectangularHdr { data, .. } = map else {
        unreachable!()
    };
    [data[0], data[1], data[2], 1.]
}

#[test]
#[ignore = "requires real native Full1 Vulkan background and R55 stored depth"]
fn r56_background_bundle_source_cache_depth_and_lifecycle() {
    use crate::{GpuEnvironmentBackgroundStatus as S, GpuScreenRefractionStatus};
    use tria_render::EnvironmentMap;
    let mut p = Pair::new(0);
    let mut frame = r56_camera();
    frame.draws = grid(128, false).draws;
    let ordinary = p.gpu.render_to_rgba(&frame, W, H).unwrap();
    let warmed = p.gpu.render_to_rgba(&frame, W, H).unwrap();
    assert_eq!(ordinary.rgba, warmed.rgba);
    assert_eq!(p.gpu.r54_trace.executed, 1);
    let token = p.gpu.r54_trace.serial;
    let old = EnvironmentMap::EquirectangularHdr {
        width: 2,
        height: 2,
        data: [1., 0., 0.].repeat(4).into(),
    };
    let mut changed = old.clone();
    let EnvironmentMap::EquirectangularHdr { data, .. } = &mut changed else {
        unreachable!()
    };
    for rgb in data.to_mut().as_chunks_mut::<3>().0 {
        *rgb = [0., 0., 1.];
    }
    let mut uploads = 0;
    for (map, intensity, expected_upload) in [
        (&old, 1., 1),
        (&old, 0.5, 0),
        (&old, 1., 0),
        (&changed, 1., 1),
        (&old, 1., 1),
    ] {
        let mut solid = frame.clone();
        let [r, g, b, _] = r56_color(map);
        solid.clear = [r * intensity, g * intensity, b * intensity, 1.];
        let reference = p.direct.render_to_rgba(&solid, W, H).unwrap();
        let (actual, status) = p
            .gpu
            .render_to_rgba_with_profile(&frame, W, H, r56_profile(map, intensity))
            .unwrap();
        assert_eq!(
            status.environment_background,
            Some(S::Applied { texture_bytes: 32 })
        );
        assert_eq!(status.screen_refraction, None);
        assert_eq!(p.gpu.r56_background_trace, (expected_upload, 1));
        assert_eq!(p.gpu.r54_trace.executed, 0);
        assert!(!p.gpu.r54_cache_state().1);
        assert_eq!(actual.rgba, reference.rgba);
        assert_eq!(
            (
                actual.stats.color_draws,
                actual.stats.instances,
                actual.stats.triangles
            ),
            (
                ordinary.stats.color_draws,
                ordinary.stats.instances,
                ordinary.stats.triangles
            )
        );
        uploads += expected_upload;
    }
    // A viewport resize preserves the independently cached source, while
    // rebuilding the ordinary graph's attachments and updating ray uniforms.
    let mut solid = frame.clone();
    solid.clear = r56_color(&old);
    let reference = p.direct.render_to_rgba(&solid, W + 7, H + 5).unwrap();
    let (actual, _) = p
        .gpu
        .render_to_rgba_with_profile(&frame, W + 7, H + 5, r56_profile(&old, 1.))
        .unwrap();
    assert_eq!(actual.rgba, reference.rgba);
    assert_eq!(p.gpu.r56_background_trace, (0, 1));
    // An authored invalid profile falls back and retires the optional source.
    let (actual, status) = p
        .gpu
        .render_to_rgba_with_profile(&frame, W, H, r56_profile(&old, -1.))
        .unwrap();
    assert!(matches!(
        status.environment_background,
        Some(S::LegacyFallback(_))
    ));
    assert_eq!(actual.rgba, ordinary.rgba);
    assert!(p.gpu.background_pipeline.is_none());
    assert_eq!(p.gpu.r56_background_trace, (0, 0));
    let (actual, _) = p
        .gpu
        .render_to_rgba_with_profile(&frame, W, H, r56_profile(&old, 1.))
        .unwrap();
    let reference = p.direct.render_to_rgba(&solid, W, H).unwrap();
    assert_eq!(actual.rgba, reference.rgba);
    assert_eq!(p.gpu.r56_background_trace, (1, 1));
    // Existing consumed-fault marker is a controlled lifetime boundary, not
    // an injected hardware failure claim.
    p.gpu.faults.lock().unwrap().temporal_backend_fault = true;
    let (actual, _) = p
        .gpu
        .render_to_rgba_with_profile(&frame, W, H, r56_profile(&old, 1.))
        .unwrap();
    assert_eq!(actual.rgba, reference.rgba);
    assert_eq!(p.gpu.r56_background_trace, (1, 1));
    p.gpu.clear_cache();
    assert!(p.gpu.background_pipeline.is_none());
    let (actual, _) = p
        .gpu
        .render_to_rgba_with_profile(&frame, W, H, r56_profile(&old, 1.))
        .unwrap();
    assert_eq!(actual.rgba, reference.rgba);
    assert_eq!(p.gpu.r56_background_trace, (1, 1));

    // Existing R55 copied depth allows actual depth readback, without adding
    // a depth COPY_SRC usage or a test-only pass to ordinary background-only rendering.
    let mut optical = r56_camera();
    optical.draws.push(r55_sheet(
        [-0.12, 0.12],
        [-0.12, 0.12],
        1.,
        0.,
        Material {
            unlit: true,
            base_color: [0., 1., 0., 1.],
            ..Default::default()
        },
    ));
    optical.draws.push(r55_sheet(
        [-0.65, 0.65],
        [-0.65, 0.65],
        0.,
        0.75,
        r55_glass([1.; 4]),
    ));
    let mut optical_solid = optical.clone();
    optical_solid.clear = r56_color(&old);
    let settings = tria_render::ScreenRefractionSettings { ray_length: 2. };
    let (reference, ref_status) = p
        .direct
        .render_to_rgba_with_screen_refraction(&optical_solid, W, H, settings)
        .unwrap();
    let depth = r55_depth(&p.direct, W, H);
    let (actual, status) = p
        .gpu
        .render_to_rgba_with_profile(
            &optical,
            W,
            H,
            tria_render::NativeRenderProfile {
                screen_refraction: Some(settings),
                ..r56_profile(&old, 1.)
            },
        )
        .unwrap();
    assert_eq!(status.screen_refraction, Some(ref_status));
    assert!(matches!(
        status.screen_refraction,
        Some(GpuScreenRefractionStatus::Applied { .. })
    ));
    assert_eq!(
        status.environment_background,
        Some(S::Applied { texture_bytes: 32 })
    );
    assert_eq!(actual.rgba, reference.rgba);
    assert_eq!(r55_depth(&p.gpu, W, H), depth);
    assert_eq!(p.gpu.r55_trace, (2, 1));
    assert_eq!(p.gpu.r56_background_trace, (0, 1));
    let nonclear = depth
        .as_chunks::<4>()
        .0
        .iter()
        .filter(|&&bytes| f32::from_le_bytes(bytes) < 1.)
        .count();
    assert!(nonclear > 0 && nonclear < (W * H) as usize);
    assert_eq!(f32::from_le_bytes(depth[..4].try_into().unwrap()), 1.);
    let at = ((H / 2 * W + W / 2) * 4) as usize;
    assert_eq!(&actual.rgba[at..at + 4], &[0, 255, 0, 255]);
    assert_eq!(&actual.rgba[..4], &[255, 0, 0, 255]);
    // An ordinary return retires the sky and records/reuses the native bundle
    // afresh, keeping the authored clear and full original image.
    let cold = p.gpu.render_to_rgba(&frame, W, H).unwrap();
    assert_eq!(cold.rgba, ordinary.rgba);
    assert!(p.gpu.background_pipeline.is_none());
    assert_eq!(p.gpu.r56_background_trace, (0, 0));
    assert_eq!(p.gpu.r54_trace.executed, 0);
    let record = p.gpu.render_to_rgba(&frame, W, H).unwrap();
    assert_eq!(record.rgba, ordinary.rgba);
    assert_eq!(p.gpu.r54_trace.executed, 1);
    let new_token = p.gpu.r54_trace.serial;
    assert!(new_token > token);
    let replay = p.gpu.render_to_rgba(&frame, W, H).unwrap();
    assert_eq!(replay.rgba, ordinary.rgba);
    assert_eq!(p.gpu.r54_trace.serial, new_token);
    println!(
        "R56_GPU_LIFECYCLE source_sequence_uploads={uploads} reuse_and_resize_exact=true fault_recreated=true clear_recreated=true ordinary_bundle_retired_recreated=true old_bundle={token} new_bundle={new_token} depth_bytes={} nonclear={nonclear} depth_exact=true glass_copies=2 sky_draws=1",
        depth.len()
    );
}

#[test]
#[ignore = "requires genuine invalid Full4 profile and downlevel1 software Vulkan fallback"]
fn r56_background_modes_allocate_no_private_source() {
    use crate::{GpuEnvironmentBackgroundFallback as F, GpuEnvironmentBackgroundStatus as S};
    let frame = r56_camera();
    let map = tria_render::EnvironmentMap::EquirectangularHdr {
        width: 1,
        height: 1,
        data: vec![1., 0., 0.].into(),
    };
    for (force_tier1, sample_count, intensity, reason) in [
        (
            false,
            4,
            -1.,
            F::Profile(tria_render::EnvironmentBackgroundFallback::InvalidIntensity),
        ),
        (true, 1, 1., F::UnsupportedTier),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1,
            sample_count,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
        assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
        assert_eq!(gpu.sample_count(), sample_count);
        let old = gpu.render_to_rgba(&frame, W, H).unwrap();
        let (actual, status) = gpu
            .render_to_rgba_with_profile(&frame, W, H, r56_profile(&map, intensity))
            .unwrap();
        assert_eq!(
            status.environment_background,
            Some(S::LegacyFallback(reason))
        );
        assert_eq!(actual.rgba, old.rgba);
        assert!(gpu.background_pipeline.is_none());
        assert_eq!(gpu.r56_background_trace, (0, 0));
        assert!(!gpu.pool.as_ref().unwrap().plan.key.screen_refraction);
        println!(
            "R56_GPU_ZERO_ALLOC tier={:?} samples={} uploads=0 draws=0 pipeline=false exact=true",
            gpu.tier(),
            gpu.sample_count()
        );
    }
}

#[test]
#[ignore = "requires real native Full1 Vulkan background tone uniforms and cache"]
fn r57_background_exposure_reuses_source_and_independent_graph() {
    use crate::{
        GpuEnvironmentBackgroundFallback as F, GpuEnvironmentBackgroundStatus as S,
        GpuScreenRefractionFallback, GpuScreenRefractionStatus,
    };
    use tria_render::{EnvironmentBackgroundFallback, EnvironmentMap, ScreenRefractionFallback};
    let mut p = Pair::new(0);
    let mut frame = r56_camera();
    let map = EnvironmentMap::EquirectangularHdr {
        width: 2,
        height: 2,
        data: [4., 2., 0.5].repeat(4).into(),
    };
    let mut first = None;
    for (mode, exposure, upload, gold) in [
        (ToneMapMode::Linear, 1., 1, [255_u8, 255, 137, 255]),
        (ToneMapMode::Reinhard, 1., 0, [213, 188, 124, 255]),
        (ToneMapMode::Aces, 2., 0, [252, 245, 206, 255]),
        (ToneMapMode::Linear, 1., 0, [255, 255, 137, 255]),
    ] {
        frame.post_process.tone_map = mode;
        frame.post_process.exposure = exposure;
        let (image, status) = p
            .gpu
            .render_to_rgba_with_profile(&frame, W, H, r56_profile(&map, 0.5))
            .unwrap();
        assert_eq!(
            status.environment_background,
            Some(S::Applied { texture_bytes: 32 })
        );
        assert_eq!(p.gpu.r56_background_trace, (upload, 1));
        assert!(p.gpu.background_pipeline.is_some());
        assert!(
            image
                .rgba
                .as_chunks::<4>()
                .0
                .iter()
                .all(|&pix| pix == image.rgba[..4])
        );
        for (&actual, ideal) in image.rgba[..4].iter().zip(gold) {
            if ideal == 0 || ideal == 255 {
                assert_eq!(actual, ideal);
            } else {
                assert!(actual.abs_diff(ideal) <= 1);
            }
        }
        if mode == ToneMapMode::Linear {
            if let Some(initial) = &first {
                assert_eq!(&image.rgba, initial);
            } else {
                first = Some(image.rgba);
            }
        }
    }
    frame.post_process.tone_map = ToneMapMode::Reinhard;
    frame.post_process.exposure = f32::from_bits(1_f32.to_bits() + 1);
    let old = p.direct.render_to_rgba(&frame, W, H).unwrap();
    let (current, status) = p
        .gpu
        .render_to_rgba_with_profile(&frame, W, H, r56_profile(&map, 0.5))
        .unwrap();
    assert_eq!(current.rgba, old.rgba);
    assert_eq!(
        status.environment_background,
        Some(S::LegacyFallback(F::Profile(
            EnvironmentBackgroundFallback::UnsupportedPost
        )))
    );
    assert_eq!(p.gpu.r56_background_trace, (0, 0));
    assert!(p.gpu.background_pipeline.is_none());
    frame.post_process.tone_map = ToneMapMode::Aces;
    frame.post_process.exposure = 2.;
    frame.draws.push(r55_sheet(
        [-0.65, 0.65],
        [-0.65, 0.65],
        0.,
        0.75,
        r55_glass([1.; 4]),
    ));
    let (bg_only, status) = p
        .gpu
        .render_to_rgba_with_profile(&frame, W, H, r56_profile(&map, 0.5))
        .unwrap();
    assert_eq!(
        status.environment_background,
        Some(S::Applied { texture_bytes: 32 })
    );
    assert_eq!(p.gpu.r56_background_trace, (1, 1));
    let (both, status) = p
        .gpu
        .render_to_rgba_with_profile(
            &frame,
            W,
            H,
            tria_render::NativeRenderProfile {
                screen_refraction: Some(tria_render::ScreenRefractionSettings { ray_length: 2. }),
                ..r56_profile(&map, 0.5)
            },
        )
        .unwrap();
    assert_eq!(both.rgba, bg_only.rgba);
    assert_eq!(
        status.environment_background,
        Some(S::Applied { texture_bytes: 32 })
    );
    assert_eq!(
        status.screen_refraction,
        Some(GpuScreenRefractionStatus::LegacyFallback(
            GpuScreenRefractionFallback::Profile(ScreenRefractionFallback::UnsupportedPost)
        ))
    );
    assert_eq!(p.gpu.r56_background_trace, (0, 1));
    assert_eq!(p.gpu.r55_trace, (0, 0));
    assert!(p.gpu.screen_refraction_pipeline.is_none());
    let plan = &p.gpu.pool.as_ref().unwrap().plan;
    assert!(!plan.key.screen_refraction);
    assert!(plan.res_screen_color.is_none() && plan.res_screen_depth.is_none());
    assert!(plan.pass_screen_snapshot.is_none() && plan.pass_screen_glass.is_none());
    println!(
        "R57_GPU_TONE_LIFECYCLE uploads=1,0,0,0 repeated_linear_exact=true unsupported_retires=true reapply_upload=1 non_linear_glass_copies=0 glass_draws=0 snapshot_resources=0 background_exact=true"
    );
}

// Exact existing graph, not a second background render target or optical
// snapshot. Resource identities below are only compared within one device.
fn r58_full4_graph(gpu: &Renderer) -> (GraphKey, Vec<wgpu::Texture>) {
    let pool = gpu.pool.as_ref().unwrap();
    let plan = &pool.plan;
    assert_eq!(plan.key.sample_count, 4);
    assert_eq!(plan.key.hdr_format, wgpu::TextureFormat::Rgba16Float);
    let hdr_msaa = pool.slot(plan.res_hdr_msaa.unwrap());
    let depth = pool.slot(plan.res_depth);
    let resolved = pool.slot(plan.res_hdr_color);
    for slot in [hdr_msaa, depth] {
        assert_eq!(slot.desc.sample_count, 4);
        assert_eq!(slot._texture.sample_count(), 4);
    }
    assert_eq!(resolved.desc.sample_count, 1);
    assert_eq!(resolved._texture.sample_count(), 1);
    assert_ne!(hdr_msaa._texture, resolved._texture);
    assert_ne!(depth._texture, resolved._texture);
    assert!(!plan.key.screen_refraction);
    assert!(plan.res_screen_color.is_none() && plan.res_screen_depth.is_none());
    assert!(plan.pass_screen_snapshot.is_none() && plan.pass_screen_glass.is_none());
    (
        plan.key,
        pool.slots
            .iter()
            .map(|slot| slot._texture.clone())
            .collect(),
    )
}

#[test]
#[ignore = "requires real native Full4 Vulkan background resource and bundle lifetime"]
fn r58_background_full4_cache_and_graph_lifecycle() {
    use crate::{
        GpuEnvironmentBackgroundFallback as F, GpuEnvironmentBackgroundStatus as S,
        GpuScreenRefractionFallback, GpuScreenRefractionStatus,
    };
    use tria_render::{EnvironmentBackgroundFallback, EnvironmentMap};
    let mut p = Pair::new(1);
    let mut frame = r56_camera();
    frame.draws = grid(128, false).draws;
    let ordinary = p.gpu.render_to_rgba(&frame, W, H).unwrap();
    let warmed = p.gpu.render_to_rgba(&frame, W, H).unwrap();
    assert_eq!(ordinary.rgba, warmed.rgba);
    assert_eq!(p.gpu.r54_trace.executed, 1);
    let bundle_token = p.gpu.r54_trace.serial;
    let graph = r58_full4_graph(&p.gpu);

    let old = EnvironmentMap::EquirectangularHdr {
        width: 2,
        height: 2,
        data: [1., 0., 0.].repeat(4).into(),
    };
    let mut changed = old.clone();
    let EnvironmentMap::EquirectangularHdr { data, .. } = &mut changed else {
        unreachable!();
    };
    for rgb in data.to_mut().as_chunks_mut::<3>().0 {
        *rgb = [0., 0., 1.];
    }
    let mut previous: Option<(wgpu::RenderPipeline, wgpu::Texture)> = None;
    let mut uploads = 0;
    for (map, intensity, expected_upload) in [
        (&old, 1., 1),
        (&old, 0.5, 0),
        (&old, 1., 0),
        (&changed, 1., 1),
        (&old, 1., 1),
    ] {
        let mut solid = frame.clone();
        let [r, g, b, _] = r56_color(map);
        solid.clear = [r * intensity, g * intensity, b * intensity, 1.];
        let reference = p.direct.render_to_rgba(&solid, W, H).unwrap();
        let (actual, status) = p
            .gpu
            .render_to_rgba_with_profile(&frame, W, H, r56_profile(map, intensity))
            .unwrap();
        assert_eq!(
            status.environment_background,
            Some(S::Applied { texture_bytes: 32 })
        );
        assert_eq!(status.screen_refraction, None);
        assert_eq!(actual.rgba, reference.rgba);
        assert_eq!(
            (
                actual.stats.color_draws,
                actual.stats.instances,
                actual.stats.triangles
            ),
            (
                ordinary.stats.color_draws,
                ordinary.stats.instances,
                ordinary.stats.triangles
            )
        );
        assert_eq!(p.gpu.r56_background_trace, (expected_upload, 1));
        assert_eq!(p.gpu.r54_trace.executed, 0);
        assert!(!p.gpu.r54_cache_state().1);
        assert_eq!(r58_full4_graph(&p.gpu), graph);
        let (pipe, source) = p.gpu.background_pipeline.as_ref().unwrap().r58_handles();
        assert_eq!(source.sample_count(), 1);
        assert_eq!(source.format(), wgpu::TextureFormat::Rgba16Float);
        if let Some((old_pipe, old_source)) = &previous {
            assert_eq!(pipe, old_pipe);
            assert_eq!(source == old_source, expected_upload == 0);
        }
        previous = Some((pipe.clone(), source.clone()));
        uploads += expected_upload;
    }
    assert_eq!(uploads, 3);
    let handles = previous.unwrap();

    // Changing only post/tone or extent keeps the original immutable source
    // and exact sample-specific pipeline, while resize alone rebuilds the
    // ordinary graph as before.
    for (mode, exposure) in [(ToneMapMode::Aces, 2.), (ToneMapMode::Linear, 1.)] {
        frame.post_process.tone_map = mode;
        frame.post_process.exposure = exposure;
        let mut solid = frame.clone();
        solid.clear = r56_color(&old);
        let reference = p.direct.render_to_rgba(&solid, W, H).unwrap();
        let (actual, status) = p
            .gpu
            .render_to_rgba_with_profile(&frame, W, H, r56_profile(&old, 1.))
            .unwrap();
        assert_eq!(
            status.environment_background,
            Some(S::Applied { texture_bytes: 32 })
        );
        assert_eq!(actual.rgba, reference.rgba);
        assert_eq!(p.gpu.r56_background_trace, (0, 1));
        assert_eq!(r58_full4_graph(&p.gpu), graph);
        assert_eq!(
            p.gpu.background_pipeline.as_ref().unwrap().r58_handles(),
            (&handles.0, &handles.1)
        );
    }
    let mut solid = frame.clone();
    solid.clear = r56_color(&old);
    let reference = p.direct.render_to_rgba(&solid, W + 7, H + 5).unwrap();
    let (actual, status) = p
        .gpu
        .render_to_rgba_with_profile(&frame, W + 7, H + 5, r56_profile(&old, 1.))
        .unwrap();
    assert_eq!(
        status.environment_background,
        Some(S::Applied { texture_bytes: 32 })
    );
    assert_eq!(actual.rgba, reference.rgba);
    assert_eq!(p.gpu.r56_background_trace, (0, 1));
    assert_eq!(
        p.gpu.background_pipeline.as_ref().unwrap().r58_handles(),
        (&handles.0, &handles.1)
    );
    let resized = r58_full4_graph(&p.gpu);
    assert_ne!(graph.0, resized.0);
    assert_eq!(graph.1.len(), resized.1.len());
    assert!(graph.1.iter().zip(&resized.1).all(|(a, b)| a != b));

    // An invalid explicitly requested Full4 background retires the optional
    // resources. The normal graph and selected sample count are untouched.
    let legacy = p.direct.render_to_rgba(&frame, W + 7, H + 5).unwrap();
    let (actual, status) = p
        .gpu
        .render_to_rgba_with_profile(&frame, W + 7, H + 5, r56_profile(&old, -1.))
        .unwrap();
    assert_eq!(actual.rgba, legacy.rgba);
    assert_eq!(
        status.environment_background,
        Some(S::LegacyFallback(F::Profile(
            EnvironmentBackgroundFallback::InvalidIntensity
        )))
    );
    assert!(p.gpu.background_pipeline.is_none());
    assert_eq!(p.gpu.r56_background_trace, (0, 0));
    assert_eq!(r58_full4_graph(&p.gpu), resized);
    let (actual, _) = p
        .gpu
        .render_to_rgba_with_profile(&frame, W + 7, H + 5, r56_profile(&old, 1.))
        .unwrap();
    assert_eq!(actual.rgba, reference.rgba);
    assert_eq!(p.gpu.r56_background_trace, (1, 1));
    let recreated = p.gpu.background_pipeline.as_ref().unwrap().r58_handles();
    assert_ne!(recreated.0, &handles.0);
    assert_ne!(recreated.1, &handles.1);
    let recreated = (recreated.0.clone(), recreated.1.clone());

    // Existing consumed-error marker demonstrates lifetime retirement, not
    // an injected hardware device-loss claim.
    p.gpu.faults.lock().unwrap().temporal_backend_fault = true;
    let (actual, _) = p
        .gpu
        .render_to_rgba_with_profile(&frame, W + 7, H + 5, r56_profile(&old, 1.))
        .unwrap();
    assert_eq!(actual.rgba, reference.rgba);
    assert_eq!(p.gpu.r56_background_trace, (1, 1));
    let fault_recreated = p.gpu.background_pipeline.as_ref().unwrap().r58_handles();
    assert_ne!(fault_recreated.0, &recreated.0);
    assert_ne!(fault_recreated.1, &recreated.1);
    let fault_recreated = (fault_recreated.0.clone(), fault_recreated.1.clone());
    p.gpu.clear_cache();
    assert!(p.gpu.background_pipeline.is_none());
    let (actual, _) = p
        .gpu
        .render_to_rgba_with_profile(&frame, W, H, r56_profile(&old, 1.))
        .unwrap();
    let reference = p.direct.render_to_rgba(&solid, W, H).unwrap();
    assert_eq!(actual.rgba, reference.rgba);
    assert_eq!(p.gpu.r56_background_trace, (1, 1));
    let clear_recreated = p.gpu.background_pipeline.as_ref().unwrap().r58_handles();
    assert_ne!(clear_recreated.0, &fault_recreated.0);
    assert_ne!(clear_recreated.1, &fault_recreated.1);
    assert_eq!(clear_recreated.1.sample_count(), 1);

    // The valid HDR panorama and valid R55 optical request are independent.
    // Full4 retains the optical approximation and never allocates/copies the
    // single-sample screen-space snapshot.
    let mut optical = r56_camera();
    optical.draws.push(r55_sheet(
        [-0.65, 0.65],
        [-0.65, 0.65],
        0.,
        0.75,
        r55_glass([1.; 4]),
    ));
    let mut optical_solid = optical.clone();
    optical_solid.clear = r56_color(&old);
    let reference = p.direct.render_to_rgba(&optical_solid, W, H).unwrap();
    let (actual, status) = p
        .gpu
        .render_to_rgba_with_profile(
            &optical,
            W,
            H,
            tria_render::NativeRenderProfile {
                screen_refraction: Some(tria_render::ScreenRefractionSettings { ray_length: 2. }),
                ..r56_profile(&old, 1.)
            },
        )
        .unwrap();
    assert_eq!(actual.rgba, reference.rgba);
    assert_eq!(
        status.environment_background,
        Some(S::Applied { texture_bytes: 32 })
    );
    assert_eq!(
        status.screen_refraction,
        Some(GpuScreenRefractionStatus::LegacyFallback(
            GpuScreenRefractionFallback::UnsupportedSamples
        ))
    );
    assert_eq!(p.gpu.r55_trace, (0, 0));
    assert_eq!(p.gpu.r56_background_trace, (0, 1));
    assert!(p.gpu.screen_refraction_pipeline.is_none());
    let _ = r58_full4_graph(&p.gpu);

    // An ordinary return drops the optional resources; static bundle
    // recording/replay remains eligible and renders exactly the old scene.
    let cold = p.gpu.render_to_rgba(&frame, W, H).unwrap();
    assert_eq!(cold.rgba, ordinary.rgba);
    assert!(p.gpu.background_pipeline.is_none());
    assert_eq!(p.gpu.r56_background_trace, (0, 0));
    assert_eq!(p.gpu.r54_trace.executed, 0);
    let record = p.gpu.render_to_rgba(&frame, W, H).unwrap();
    assert_eq!(record.rgba, ordinary.rgba);
    assert_eq!(p.gpu.r54_trace.executed, 1);
    let new_bundle = p.gpu.r54_trace.serial;
    assert!(new_bundle > bundle_token);
    let replay = p.gpu.render_to_rgba(&frame, W, H).unwrap();
    assert_eq!(replay.rgba, ordinary.rgba);
    assert_eq!(p.gpu.r54_trace.serial, new_bundle);
    println!(
        "R58_GPU_FULL4_LIFECYCLE source_uploads=1,0,0,1,1 source_samples=1 scene_samples=4 resolved_samples=1 graph_exact=true source_identity_exact=true tone_reuse=true resize_reuse=true invalid_retires=true fault_recreated=true clear_recreated=true glass_copies=0 glass_draws=0 snapshot_resources=0 bundle_retired_recreated=true old_bundle={bundle_token} new_bundle={new_bundle} rgba_exact=true"
    );
}
