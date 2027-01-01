//! R105 frozen actual native morph-weight storage write witness. Test only.
use super::*;
use crate::RenderedImage;
use std::{
    cell::{Cell, RefCell},
    path::PathBuf,
};
use tria_geometry::{MeshData, MorphTarget, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Material, NodeShadows, ToneMapMode};
use tria_scene::{Node, Scene};

const W: u32 = 256;
const H: u32 = 256;
const ACTORS: usize = 257;
const TARGETS: usize = 64;
const BLACK: [u8; 4] = [0, 0, 0, 255];
const GREEN: [u8; 4] = [0, 255, 0, 255];
const ABORT: &str = "R105 one-shot abort after actual morph weight upload";
#[derive(Clone, Copy, PartialEq, Eq)]
enum Fault {
    None,
    Clear,
    Portable,
    Typed,
    Backend,
}
#[derive(Clone, Copy)]
struct Phase {
    name: &'static str,
    actors: usize,
    capacity: u64,
    offset: usize,
    bytes: usize,
    fault: Fault,
}
const PHASES: [Phase; 25] = [
    Phase {
        name: "warm",
        actors: 64,
        capacity: 16384,
        offset: 0,
        bytes: 16384,
        fault: Fault::None,
    },
    Phase {
        name: "repeat",
        actors: 64,
        capacity: 16384,
        offset: 0,
        bytes: 0,
        fault: Fault::None,
    },
    Phase {
        name: "camera",
        actors: 64,
        capacity: 16384,
        offset: 0,
        bytes: 0,
        fault: Fault::None,
    },
    Phase {
        name: "model",
        actors: 64,
        capacity: 16384,
        offset: 0,
        bytes: 0,
        fault: Fault::None,
    },
    Phase {
        name: "active",
        actors: 64,
        capacity: 16384,
        offset: 2044,
        bytes: 4,
        fault: Fault::None,
    },
    Phase {
        name: "signed-zero",
        actors: 64,
        capacity: 16384,
        offset: 2052,
        bytes: 4,
        fault: Fault::None,
    },
    Phase {
        name: "excess",
        actors: 64,
        capacity: 16384,
        offset: 0,
        bytes: 0,
        fault: Fault::None,
    },
    Phase {
        name: "shrink",
        actors: 32,
        capacity: 16384,
        offset: 0,
        bytes: 0,
        fault: Fault::None,
    },
    Phase {
        name: "regrow",
        actors: 64,
        capacity: 16384,
        offset: 8192,
        bytes: 8192,
        fault: Fault::None,
    },
    Phase {
        name: "reorder",
        actors: 64,
        capacity: 16384,
        offset: 0,
        bytes: 16384,
        fault: Fault::None,
    },
    Phase {
        name: "clear",
        actors: 64,
        capacity: 16384,
        offset: 0,
        bytes: 16384,
        fault: Fault::Clear,
    },
    Phase {
        name: "empty",
        actors: 0,
        capacity: 16384,
        offset: 0,
        bytes: 4,
        fault: Fault::None,
    },
    Phase {
        name: "sentinel",
        actors: 0,
        capacity: 16384,
        offset: 0,
        bytes: 0,
        fault: Fault::None,
    },
    Phase {
        name: "after-empty",
        actors: 64,
        capacity: 16384,
        offset: 0,
        bytes: 16384,
        fault: Fault::None,
    },
    Phase {
        name: "cap",
        actors: 256,
        capacity: 65536,
        offset: 0,
        bytes: 65536,
        fault: Fault::None,
    },
    Phase {
        name: "cap-repeat",
        actors: 256,
        capacity: 65536,
        offset: 0,
        bytes: 0,
        fault: Fault::None,
    },
    Phase {
        name: "over",
        actors: 257,
        capacity: 131072,
        offset: 0,
        bytes: 65792,
        fault: Fault::None,
    },
    Phase {
        name: "over-repeat",
        actors: 257,
        capacity: 131072,
        offset: 0,
        bytes: 65792,
        fault: Fault::None,
    },
    Phase {
        name: "fallback-return",
        actors: 64,
        capacity: 131072,
        offset: 0,
        bytes: 16384,
        fault: Fault::None,
    },
    Phase {
        name: "typed-abort",
        actors: 64,
        capacity: 131072,
        offset: 16124,
        bytes: 4,
        fault: Fault::Typed,
    },
    Phase {
        name: "typed-recovery",
        actors: 64,
        capacity: 131072,
        offset: 0,
        bytes: 16384,
        fault: Fault::None,
    },
    Phase {
        name: "backend-abort",
        actors: 64,
        capacity: 131072,
        offset: 15868,
        bytes: 4,
        fault: Fault::Backend,
    },
    Phase {
        name: "backend-recovery",
        actors: 64,
        capacity: 131072,
        offset: 0,
        bytes: 16384,
        fault: Fault::None,
    },
    Phase {
        name: "portable-recovery",
        actors: 64,
        capacity: 131072,
        offset: 0,
        bytes: 0,
        fault: Fault::Portable,
    },
    Phase {
        name: "final-repeat",
        actors: 64,
        capacity: 131072,
        offset: 0,
        bytes: 0,
        fault: Fault::None,
    },
];
#[derive(Debug)]
struct Upload {
    offset: u64,
    capacity: u64,
    bytes: Vec<u8>,
}
thread_local! {
    static TRACE:RefCell<Option<Vec<Upload>>>=const{RefCell::new(None)};
    static FAULT:Cell<Fault>=const{Cell::new(Fault::None)};
}
// Invoked immediately after the real queue.write_buffer, not prepared data.
pub(crate) fn record_upload(offset: u64, capacity: u64, bytes: &[u8]) {
    TRACE.with_borrow_mut(|trace| {
        if let Some(trace) = trace {
            trace.push(Upload {
                offset,
                capacity,
                bytes: bytes.to_vec(),
            });
        }
    });
}
// Same post-write abort boundary already retained by R101/R102/R103.
pub(super) fn after_cache_update(renderer: &mut Renderer) -> Result<(), GpuError> {
    match FAULT.with(|f| f.replace(Fault::None)) {
        Fault::None => Ok(()),
        Fault::Typed => Err(GpuError::InvalidFrame(ABORT)),
        Fault::Backend => {
            let _invalid = renderer
                .device()
                .create_shader_module(wgpu::ShaderModuleDescriptor {
                    label: Some("R105 real backend fault after morph write"),
                    source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
                });
            let _ = renderer.device().poll(wgpu::Maintain::Wait);
            renderer.check_frame_errors().map(|_| ())
        }
        _ => panic!("only post-write faults may be armed"),
    }
}
struct State {
    active: [bool; ACTORS],
    camera: bool,
    model: bool,
    signed: bool,
    excess: bool,
    reverse: bool,
}
impl State {
    fn new() -> Self {
        Self {
            active: std::array::from_fn(|i| i % 2 == 1),
            camera: false,
            model: false,
            signed: false,
            excess: false,
            reverse: false,
        }
    }
    fn advance(&mut self, n: &str) {
        match n {
            "camera" => self.camera = true,
            "model" => self.model = true,
            "active" => self.active[7] = false,
            "signed-zero" => self.signed = true,
            "excess" => self.excess = true,
            "reorder" => self.reverse = true,
            "typed-abort" => self.active[1] = false,
            "backend-abort" => self.active[2] = true,
            _ => (),
        }
    }
    fn weight(&self, a: usize, j: usize) -> f32 {
        if j == TARGETS - 1 {
            if self.active[a] { 1.0 } else { 0.0 }
        } else if (a, j) == (8, 1) {
            if self.signed { -0.0 } else { 0.0 }
        } else {
            (a * TARGETS + j + 1) as f32 / 65536.0
        }
    }
    fn order(&self, n: usize) -> Vec<usize> {
        if self.reverse {
            (0..n).rev().collect()
        } else {
            (0..n).collect()
        }
    }
    fn camera_x(&self) -> usize {
        usize::from(self.camera) * 2
    }
    fn model_x(&self, a: usize) -> usize {
        usize::from(self.model && a == 10) * 2
    }
}
fn fixture() -> Vec<Draw> {
    let half = 1.0 / 64.0;
    let mesh = MeshData::from_vertices(
        [[-half, -half], [half, -half], [half, half], [-half, half]]
            .into_iter()
            .map(|[x, y]| Vertex {
                position: Vec3::new(x, y, -2.0),
                normal: Vec3::Z,
                uv: [0.0; 2],
            })
            .collect(),
        vec![0, 1, 2, 0, 2, 3],
    )
    .unwrap();
    let mut morphs = vec![MorphTarget::default(); TARGETS];
    morphs[TARGETS - 1].position_deltas = vec![[1.0 / 32.0, 0.0, 0.0]; 4];
    let mesh = Arc::new(mesh.with_morph_targets(morphs).unwrap());
    let material = Arc::new(Material {
        base_color: [0.0, 1.0, 0.0, 1.0],
        unlit: true,
        ..Default::default()
    });
    let mut scene = Scene::new();
    (0..ACTORS)
        .map(|_| {
            Draw::new(
                scene
                    .add_root(Node::new("R105 facial morph actor"))
                    .unwrap(),
                mesh.clone(),
                material.clone(),
                Mat4::IDENTITY,
            )
            .unwrap()
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            })
        })
        .collect()
}
fn authored(state: &State, p: Phase, draws: &[Draw]) -> Frame {
    let camera = state.camera_x() as f32 / 128.0;
    let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 1.0, 5.0).unwrap();
    let mut f = Frame::new_with_camera(
        Mat4::from_translation(Vec3::new(camera, 0.0, 0.0)),
        projection,
        Vec3::new(-camera, 0.0, 0.0),
    );
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.ambient = [0.0; 3];
    f.sun.color = [0.0; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.environment = None;
    f.csm = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = 0.0;
    for a in state.order(p.actors) {
        let x = -1.0 + ((a % 18) * 14 + 6 + state.model_x(a)) as f32 / 128.0;
        let y = 1.0 - ((a / 18) * 14 + 6) as f32 / 128.0;
        let mut weights: Vec<_> = (0..TARGETS).map(|j| state.weight(a, j)).collect();
        if state.excess && a == 6 {
            weights.push(-0.75);
        }
        let mut draw = draws[a].clone().with_morph_weights(weights);
        draw.set_model(Mat4::from_translation(Vec3::new(x, y, 0.0)))
            .unwrap();
        f.draws.push(draw);
    }
    f.validate().unwrap();
    f
}
fn exact_table(s: &State, p: Phase) -> Vec<u8> {
    let mut bytes = Vec::new();
    for a in s.order(p.actors) {
        for j in 0..TARGETS {
            bytes.extend(s.weight(a, j).to_le_bytes());
        }
    }
    if bytes.is_empty() {
        bytes.extend(0.0f32.to_le_bytes());
    }
    bytes
}
fn exact_image(s: &State, p: Phase) -> Vec<u8> {
    let mut rgba = BLACK.repeat((W * H) as usize);
    for a in 0..p.actors {
        let x0 = (a % 18) * 14 + 4 + usize::from(s.active[a]) * 4 + s.camera_x() + s.model_x(a);
        let y0 = (a / 18) * 14 + 4;
        for y in y0..y0 + 4 {
            for x in x0..x0 + 4 {
                assert!(x < W as usize && y < H as usize);
                let i = (y * W as usize + x) * 4;
                assert_eq!(&rgba[i..i + 4], &BLACK);
                rgba[i..i + 4].copy_from_slice(&GREEN);
            }
        }
    }
    rgba
}
fn renderer(mode: &str, samples: u32, role: &str, tier1: bool) -> Renderer {
    let r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        sample_count: samples,
        shadow_size: 0,
        force_tier1: tier1,
    }))
    .unwrap();
    assert_eq!(
        r.tier(),
        if tier1 {
            RenderTier::WebGl2Downlevel
        } else {
            RenderTier::WebGpuFull
        }
    );
    assert_eq!(r.sample_count(), samples);
    assert_eq!(r.hdr_format(), wgpu::TextureFormat::Rgba16Float);
    let info = r.adapter_info();
    assert_eq!(
        (info.backend, info.device_type),
        (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
    );
    assert!(info.name.to_lowercase().contains("llvmpipe"));
    assert!(r.device().limits().max_storage_buffer_binding_size >= 131072 || tier1);
    println!("R105_MORPH_ADAPTER mode={mode} role={role} tier1={tier1} samples={samples} {info:?}");
    r
}
fn storage_capacity(r: &Renderer) -> u64 {
    match &r.cache.frame_data {
        FrameDataStore::StorageBuffers(s) => s.morph_weights.size(),
        _ => panic!("Full storage required"),
    }
}
fn observe(r: &mut Renderer, f: &Frame) -> (Result<RenderedImage, GpuError>, Vec<Upload>) {
    TRACE.with_borrow_mut(|v| assert!(v.replace(Vec::new()).is_none()));
    let image = r.render_to_rgba(f, W, H);
    (image, TRACE.with_borrow_mut(|v| v.take().unwrap()))
}
fn image_check(im: &RenderedImage, s: &State, p: Phase) {
    assert_eq!((im.width, im.height), (W, H));
    assert_eq!(im.stats.instances, p.actors as u32);
    assert_eq!(im.stats.triangles, p.actors as u64 * 2);
    assert_eq!(im.stats.shadow_draws, 0);
    assert_eq!(
        im.rgba,
        exact_image(s, p),
        "exact analytic RGBA phase {}",
        p.name
    );
}
fn raw(mode: &str, phase: &str, role: &str, kind: &str, bytes: &[u8]) {
    let dir =
        PathBuf::from(std::env::var_os("TRIA_R105_MORPH_EVIDENCE").expect("raw output directory"));
    std::fs::create_dir_all(&dir).unwrap();
    let p = dir.join(format!("{mode}-{phase}-{role}.{kind}"));
    assert!(!p.exists());
    std::fs::write(p, bytes).unwrap();
}
fn write_row(mode: &str, p: Phase, role: &str, calls: &[Upload], image: Option<&RenderedImage>) {
    assert!(calls.len() <= 1);
    let (offset, bytes) = calls
        .first()
        .map_or((0, &[][..]), |c| (c.offset, c.bytes.as_slice()));
    raw(mode, p.name, role, "upload", bytes);
    if let Some(im) = image {
        raw(mode, p.name, role, "rgba", &im.rgba);
    }
    println!(
        "R105_MORPH_ROW mode={mode} phase={} role={role} calls={} offset={offset} bytes={} capacity={} image={} exact=true",
        p.name,
        calls.len(),
        bytes.len(),
        p.capacity,
        image.is_some()
    );
}
#[derive(Default)]
struct Replay {
    capacity: u64,
    bytes: Vec<u8>,
}
impl Replay {
    fn apply(&mut self, cap: u64, calls: &[Upload], table: &[u8]) {
        if self.capacity != cap {
            self.capacity = cap;
            self.bytes = vec![0xcd; cap as usize];
            assert_eq!(calls.len(), 1);
            assert_eq!(calls[0].offset, 0);
            assert_eq!(calls[0].bytes.len(), table.len());
        }
        assert!(calls.len() <= 1);
        for c in calls {
            let offset = c.offset as usize;
            let end = offset + c.bytes.len();
            assert_eq!(c.capacity, cap);
            assert!(
                offset.is_multiple_of(4)
                    && c.bytes.len().is_multiple_of(4)
                    && !c.bytes.is_empty()
                    && end <= table.len()
                    && end <= self.bytes.len()
            );
            assert_eq!(c.bytes, table[offset..end]);
            self.bytes[offset..end].copy_from_slice(&c.bytes);
        }
        assert_eq!(&self.bytes[..table.len()], table);
    }
}
#[test]
#[ignore = "requires actual native software Vulkan Full1 and negotiated Full4"]
fn r105_actual_morph_weight_uploads() {
    let old = std::env::var_os("TRIA_R105_EXPECT_OLD_RED").is_some();
    let mut total_red = 0;
    for (mode, samples) in [("full1", 1), ("full4", 4)] {
        let draws = fixture();
        let mut s = State::new();
        let mut candidate = renderer(mode, samples, "candidate", false);
        let mut reference = renderer(mode, samples, "reference", false);
        let mut replay = Replay::default();
        let (mut red, mut count, mut bytes, mut reference_bytes) = (0, 0, 0, 0);
        for p in PHASES {
            s.advance(p.name);
            let f = authored(&s, p, &draws);
            let table = exact_table(&s, p);
            if p.fault == Fault::Clear {
                candidate.clear_cache();
            }
            if p.fault == Fault::Portable {
                let mut bad = f.clone();
                bad.draws[0].morph_weights[0] = f32::NAN;
                let (res, u) = observe(&mut candidate, &bad);
                assert!(matches!(res, Err(GpuError::Frame(_))));
                assert!(u.is_empty());
                candidate.check_errors().unwrap();
                raw(mode, "portable-denial", "candidate", "upload", &[]);
                println!(
                    "R105_MORPH_PORTABLE mode={mode} typed_frame=true nonfinite=true writes=0"
                );
            }
            let abort = matches!(p.fault, Fault::Typed | Fault::Backend);
            if abort {
                FAULT.with(|v| assert!(v.replace(p.fault) == Fault::None));
            }
            let (res, calls) = observe(&mut candidate, &f);
            let image = if abort {
                if p.fault == Fault::Typed {
                    assert!(matches!(res, Err(GpuError::InvalidFrame(ABORT))));
                } else {
                    assert!(matches!(res, Err(GpuError::Backend(_))));
                }
                assert!(FAULT.with(Cell::get) == Fault::None);
                assert_eq!(calls.len(), 1);
                println!(
                    "R105_MORPH_ABORT mode={mode} phase={} typed={} real_backend={} consumed_once=true writes=1",
                    p.name,
                    p.fault == Fault::Typed,
                    p.fault == Fault::Backend
                );
                None
            } else {
                let im = res.unwrap();
                image_check(&im, &s, p);
                Some(im)
            };
            candidate.check_errors().unwrap();
            reference.clear_cache();
            let (res, ref_calls) = observe(&mut reference, &f);
            let cold = res.unwrap();
            reference.check_errors().unwrap();
            image_check(&cold, &s, p);
            if let Some(im) = &image {
                assert_eq!(im.rgba, cold.rgba);
            }
            assert_eq!(storage_capacity(&candidate), p.capacity);
            assert_eq!(storage_capacity(&reference), p.capacity);
            assert_eq!(ref_calls.len(), 1);
            assert_eq!(ref_calls[0].capacity, p.capacity);
            assert_eq!(ref_calls[0].offset, 0);
            assert_eq!(ref_calls[0].bytes, table);
            replay.apply(p.capacity, &calls, &table);
            let (offset, len) = calls
                .first()
                .map_or((0, 0), |c| (c.offset as usize, c.bytes.len()));
            let actual = (calls.len(), offset, len);
            let desired = (usize::from(p.bytes > 0), p.offset, p.bytes);
            red += usize::from(actual != desired);
            assert_eq!(
                actual,
                if old { (1, 0, table.len()) } else { desired },
                "frozen actual queue phase {}",
                p.name
            );
            count += calls.len();
            bytes += len;
            reference_bytes += table.len();
            write_row(mode, p, "candidate", &calls, image.as_ref());
            write_row(mode, p, "reference", &ref_calls, Some(&cold));
        }
        assert_eq!(reference_bytes, 565768);
        assert_eq!(
            (count, bytes, red),
            if old {
                (25, 565768, 14)
            } else {
                (16, 320020, 0)
            }
        );
        total_red += red;
        println!(
            "R105_MORPH_MODE mode={mode} phases=25 red={red} calls={count} bytes={bytes} reference_bytes={reference_bytes} raw=99"
        );
    }
    // Downlevel still uses its existing data texture and never the Full storage observer.
    let draws = fixture();
    let mut s = State::new();
    let mut tier = renderer("tier1", 1, "control", true);
    for p in [PHASES[0], PHASES[4], PHASES[5]] {
        s.advance(p.name);
        let f = authored(&s, p, &draws);
        let (res, calls) = observe(&mut tier, &f);
        let im = res.unwrap();
        assert!(calls.is_empty());
        image_check(&im, &s, p);
        tier.check_errors().unwrap();
        raw("tier1", p.name, "control", "rgba", &im.rgba);
        println!(
            "R105_MORPH_TIER1 phase={} storage_calls=0 image=true exact=true",
            p.name
        );
    }
    println!(
        "R105_MORPH_DONE phase={} modes=2 targets=28 red={total_red} raw=201",
        if old { "legacy" } else { "desired" }
    );
}
