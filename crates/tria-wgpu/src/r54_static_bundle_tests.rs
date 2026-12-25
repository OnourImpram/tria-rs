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
