//! R106 frozen actual native custom-instance transform queue witness. Test only.
use super::*;
use crate::RenderedImage;
use std::{
    cell::{Cell, RefCell},
    path::PathBuf,
};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    CustomShaderSource, Draw, Fog, Material, NodeShadows, ShadingModel, Store, ToneMapMode,
};
use tria_scene::{Node, Scene};

const W: u32 = 256;
const H: u32 = 256;
const ROW: usize = 112;
const BLACK: [u8; 4] = [0, 0, 0, 255];
const GREEN: [u8; 4] = [0, 255, 0, 255];
const RED: [u8; 4] = [255, 0, 0, 255];
const BLUE: [u8; 4] = [0, 0, 255, 255];
const ABORT: &str = "R106 one-shot abort after actual custom instance upload";
const WGSL: &str = r#"
struct CustomParams { params: array<vec4<f32>, 4>, };
@group(1) @binding(0) var<uniform> u_params: CustomParams;
@fragment fn fs_main(@location(1) world_normal:vec3<f32>) -> @location(0) vec4<f32> {
  if world_normal.z < 0.75 { return vec4<f32>(0.,0.,1.,1.); }
  return u_params.params[0];
}
"#;
#[derive(Clone, Copy)]
struct Phase {
    name: &'static str,
    n: usize,
    capacity: u64,
    offset: usize,
    bytes: usize,
}
const PHASES: [Phase; 26] = [
    Phase {
        name: "warm",
        n: 64,
        capacity: 8192,
        offset: 0,
        bytes: 7168,
    },
    Phase {
        name: "repeat",
        n: 64,
        capacity: 8192,
        offset: 0,
        bytes: 0,
    },
    Phase {
        name: "camera",
        n: 64,
        capacity: 8192,
        offset: 0,
        bytes: 0,
    },
    Phase {
        name: "params",
        n: 64,
        capacity: 8192,
        offset: 0,
        bytes: 0,
    },
    Phase {
        name: "normal",
        n: 64,
        capacity: 8192,
        offset: 784,
        bytes: 112,
    },
    Phase {
        name: "signed-zero",
        n: 64,
        capacity: 8192,
        offset: 896,
        bytes: 112,
    },
    Phase {
        name: "shift",
        n: 64,
        capacity: 8192,
        offset: 1120,
        bytes: 112,
    },
    Phase {
        name: "filtered",
        n: 64,
        capacity: 8192,
        offset: 0,
        bytes: 0,
    },
    Phase {
        name: "shrink",
        n: 32,
        capacity: 8192,
        offset: 0,
        bytes: 0,
    },
    Phase {
        name: "regrow",
        n: 64,
        capacity: 8192,
        offset: 3584,
        bytes: 3584,
    },
    Phase {
        name: "reorder",
        n: 64,
        capacity: 8192,
        offset: 0,
        bytes: 7168,
    },
    Phase {
        name: "clear",
        n: 64,
        capacity: 8192,
        offset: 0,
        bytes: 7168,
    },
    Phase {
        name: "empty",
        n: 0,
        capacity: 8192,
        offset: 0,
        bytes: 0,
    },
    Phase {
        name: "empty-repeat",
        n: 0,
        capacity: 8192,
        offset: 0,
        bytes: 0,
    },
    Phase {
        name: "after-empty",
        n: 64,
        capacity: 8192,
        offset: 0,
        bytes: 7168,
    },
    Phase {
        name: "cap",
        n: 585,
        capacity: 65536,
        offset: 0,
        bytes: 65520,
    },
    Phase {
        name: "cap-repeat",
        n: 585,
        capacity: 65536,
        offset: 0,
        bytes: 0,
    },
    Phase {
        name: "over",
        n: 586,
        capacity: 131072,
        offset: 0,
        bytes: 65632,
    },
    Phase {
        name: "over-repeat",
        n: 586,
        capacity: 131072,
        offset: 0,
        bytes: 65632,
    },
    Phase {
        name: "fallback-return",
        n: 64,
        capacity: 131072,
        offset: 0,
        bytes: 7168,
    },
    Phase {
        name: "typed-abort",
        n: 64,
        capacity: 131072,
        offset: 6944,
        bytes: 112,
    },
    Phase {
        name: "typed-recovery",
        n: 64,
        capacity: 131072,
        offset: 0,
        bytes: 7168,
    },
    Phase {
        name: "backend-abort",
        n: 64,
        capacity: 131072,
        offset: 6832,
        bytes: 112,
    },
    Phase {
        name: "backend-recovery",
        n: 64,
        capacity: 131072,
        offset: 0,
        bytes: 7168,
    },
    Phase {
        name: "portable-recovery",
        n: 64,
        capacity: 131072,
        offset: 0,
        bytes: 0,
    },
    Phase {
        name: "final-repeat",
        n: 64,
        capacity: 131072,
        offset: 0,
        bytes: 0,
    },
];
#[derive(Clone, Copy, PartialEq, Eq)]
enum Fault {
    None,
    Typed,
    Backend,
}
#[derive(Debug)]
struct Upload {
    offset: u64,
    capacity: u64,
    bytes: Vec<u8>,
}
#[derive(Default)]
struct Capture {
    uploads: Vec<Upload>,
    draws: Vec<u8>,
}
thread_local! {
    static TRACE:RefCell<Option<Capture>>=const{RefCell::new(None)};
    static FAULT:Cell<Fault>=const{Cell::new(Fault::None)};
}
pub(crate) fn record_upload(offset: u64, capacity: u64, bytes: &[u8]) {
    TRACE.with_borrow_mut(|v| {
        if let Some(c) = v {
            c.uploads.push(Upload {
                offset,
                capacity,
                bytes: bytes.to_vec(),
            })
        }
    });
}
pub(super) fn record_draw(blend: bool, logical: u32, first: u32, offset: u64, indices: u32) {
    TRACE.with_borrow_mut(|v| {
        if let Some(c) = v {
            for x in [u32::from(blend), logical, first, indices] {
                c.draws.extend(x.to_le_bytes());
            }
            c.draws.extend(offset.to_le_bytes());
        }
    });
}
pub(super) fn after_cache_update(r: &mut Renderer) -> Result<(), GpuError> {
    match FAULT.with(|f| f.replace(Fault::None)) {
        Fault::None => Ok(()),
        Fault::Typed => Err(GpuError::InvalidFrame(ABORT)),
        Fault::Backend => {
            let _invalid = r
                .device()
                .create_shader_module(wgpu::ShaderModuleDescriptor {
                    label: Some("R106 real backend fault after custom instance write"),
                    source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
                });
            let _ = r.device().poll(wgpu::Maintain::Wait);
            r.check_frame_errors().map(|_| ())
        }
    }
}
#[derive(Default)]
struct State {
    camera: bool,
    red: bool,
    normal: bool,
    signed: bool,
    shift: bool,
    reverse: bool,
    typed: bool,
    backend: bool,
}
impl State {
    fn advance(&mut self, name: &str) {
        match name {
            "camera" => self.camera = true,
            "params" => self.red = true,
            "normal" => self.normal = true,
            "signed-zero" => self.signed = true,
            "shift" => self.shift = true,
            "reorder" => self.reverse = true,
            "typed-abort" => self.typed = true,
            "backend-abort" => self.backend = true,
            _ => (),
        }
    }
    fn order(&self, n: usize) -> Vec<usize> {
        if self.reverse {
            (0..n).rev().collect()
        } else {
            (0..n).collect()
        }
    }
    fn changed_normal(&self, a: usize) -> bool {
        (a == 7 && self.normal) || (a == 1 && self.typed) || (a == 2 && self.backend)
    }
    fn model_shift(&self, a: usize) -> usize {
        2 * usize::from(a == 10 && self.shift)
    }
    fn xy(&self, a: usize) -> (f32, f32) {
        (
            -1.0 + ((a % 32) * 8 + 4 + self.model_shift(a)) as f32 / 128.0,
            1.0 - ((a / 32) * 8 + 4) as f32 / 128.0,
        )
    }
    fn model(&self, a: usize) -> Mat4 {
        let (x, y) = self.xy(a);
        let scale = if self.changed_normal(a) { 2.0 } else { 1.0 };
        let mut model = Mat4::from_scale(Vec3::new(1.0, 1.0, scale));
        model.elements[12] = x;
        model.elements[13] = y;
        model.elements[14] = -2.0;
        if a == 8 && self.signed {
            model.elements[3] = -0.0;
        }
        model
    }
}
fn mesh() -> Arc<MeshData> {
    let h = 1.0 / 64.0;
    Arc::new(
        MeshData::from_vertices(
            [[-h, -h], [h, -h], [h, h], [-h, h]]
                .into_iter()
                .map(|[x, y]| Vertex {
                    position: Vec3::new(x, y, 0.0),
                    normal: Vec3::Z,
                    uv: [0.0; 2],
                })
                .collect(),
            vec![0, 1, 2, 0, 2, 3],
        )
        .unwrap(),
    )
}
fn authored(s: &State, p: Phase, mesh: &Arc<MeshData>) -> Frame {
    let camera = if s.camera { 1.0 / 64.0 } else { 0.0 };
    let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 1.0, 5.0).unwrap();
    let mut f = Frame::new_with_camera(
        Mat4::from_translation(Vec3::new(camera, 0.0, 0.0)),
        projection,
        Vec3::new(-camera, 0.0, 0.0),
    );
    f.clear = [0., 0., 0., 1.];
    f.ambient = [0.; 3];
    f.sun.color = [0.; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.lights.fog = Fog::None;
    f.environment = None;
    f.csm = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = 0.;
    f.layer_mask = 1;
    let mut params = [0.; 16];
    params[usize::from(!s.red)] = 1.;
    params[3] = 1.;
    let shader =
        CustomShaderSource::new("R106 transform witness", WGSL).with_uniform_params(params);
    let mut store = Store::default();
    let handle = store.insert(shader.clone());
    f.custom_shaders.insert(handle, Arc::new(shader));
    let mut scene = Scene::new();
    let opaque = Arc::new(Material {
        shading_model: ShadingModel::CustomShader(handle),
        double_sided: true,
        ..Default::default()
    });
    let blended = Arc::new(Material {
        blend: true,
        ..(*opaque).clone()
    });
    let masked = Arc::new(Material {
        alpha_cutoff: Some(2.0),
        ..(*opaque).clone()
    });
    let make = |scene: &mut Scene, a: usize, mat: Arc<Material>| {
        Draw::new(
            scene.add_root(Node::new("R106 custom instance")).unwrap(),
            mesh.clone(),
            mat,
            s.model(a),
        )
        .unwrap()
        .with_shadows(NodeShadows {
            cast: false,
            receive: false,
        })
        .with_layer_mask(1)
    };
    for a in s.order(p.n) {
        f.draws.push(make(
            &mut scene,
            a,
            if a % 2 == 1 {
                blended.clone()
            } else {
                opaque.clone()
            },
        ));
    }
    if p.name == "filtered" {
        f.draws
            .push(make(&mut scene, 100, opaque.clone()).with_layer_mask(2));
        f.draws.push(make(&mut scene, 101, masked));
        f.shadow_casters.push(make(&mut scene, 102, opaque));
    }
    f.validate().unwrap();
    f
}
// Independent exact diagonal inverse-transpose, including affine translation
// in the w lanes of the first three columns. No Prepared/Mat4 inverse oracle.
fn exact_packet(s: &State, p: Phase) -> Vec<u8> {
    let mut out = Vec::new();
    for a in s.order(p.n) {
        let (x, y) = s.xy(a);
        let k = if s.changed_normal(a) { 2.0 } else { 1.0 };
        let signed = if a == 8 && s.signed { -0.0f32 } else { 0.0 };
        for v in [
            1.,
            0.,
            0.,
            signed,
            0.,
            1.,
            0.,
            0.,
            0.,
            0.,
            k,
            0.,
            x,
            y,
            -2.,
            1.,
            1.,
            0.,
            0.,
            -x,
            0.,
            1.,
            0.,
            -y,
            0.,
            0.,
            1. / k,
            2. / k,
        ] {
            out.extend(v.to_le_bytes());
        }
    }
    assert_eq!(out.len(), p.n * ROW);
    out
}
fn exact_draws(s: &State, p: Phase, first: bool) -> Vec<u8> {
    let order = s.order(p.n);
    let mut out = Vec::new();
    for blend in [false, true] {
        for (i, &_a) in order
            .iter()
            .enumerate()
            .filter(|&(_, a)| (*a % 2 == 1) == blend)
        {
            let id = i as u32;
            for v in [u32::from(blend), id, if first { id } else { 0 }, 6] {
                out.extend(v.to_le_bytes());
            }
            out.extend((if first { 0 } else { id as u64 * ROW as u64 }).to_le_bytes());
        }
    }
    out
}
fn exact_image(s: &State, p: Phase) -> Vec<u8> {
    let mut out = BLACK.repeat((W * H) as usize);
    for a in 0..p.n {
        let x0 = (a % 32) * 8 + 2 + s.model_shift(a) + 2 * usize::from(s.camera);
        let y0 = (a / 32) * 8 + 2;
        let color = if s.changed_normal(a) {
            BLUE
        } else if s.red {
            RED
        } else {
            GREEN
        };
        for y in y0..y0 + 4 {
            for x in x0..x0 + 4 {
                assert!(x < W as usize && y < H as usize);
                let i = (y * W as usize + x) * 4;
                assert_eq!(&out[i..i + 4], &BLACK);
                out[i..i + 4].copy_from_slice(&color);
            }
        }
    }
    out
}
fn renderer(mode: &str, role: &str, samples: u32, tier1: bool) -> Renderer {
    let r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        force_tier1: tier1,
        sample_count: samples,
        shadow_size: 0,
    }))
    .unwrap();
    let info = r.adapter_info();
    assert_eq!(
        (info.backend, info.device_type),
        (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
    );
    assert!(info.name.to_lowercase().contains("llvmpipe"));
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
    assert!(r.device().limits().max_buffer_size >= 131072);
    assert!(!tier1 || !r.supports_first_instance);
    println!(
        "R106_CUSTOM_ADAPTER mode={mode} role={role} tier1={tier1} samples={samples} first={} {info:?}",
        r.supports_first_instance
    );
    r
}
fn observed(r: &mut Renderer, f: &Frame) -> (Result<RenderedImage, GpuError>, Capture) {
    TRACE.with_borrow_mut(|v| assert!(v.replace(Capture::default()).is_none()));
    let image = r.render_to_rgba(f, W, H);
    (image, TRACE.with_borrow_mut(|v| v.take().unwrap()))
}
fn image_check(im: &RenderedImage, s: &State, p: Phase) {
    assert_eq!((im.width, im.height), (W, H));
    assert_eq!(im.stats.instances, p.n as u32);
    assert_eq!(im.stats.triangles, p.n as u64 * 2);
    assert_eq!(im.stats.shadow_draws, 0);
    assert_eq!(im.rgba, exact_image(s, p), "analytic image {}", p.name);
}
fn raw(mode: &str, p: &str, role: &str, kind: &str, bytes: &[u8]) {
    let dir = PathBuf::from(
        std::env::var_os("TRIA_R106_CUSTOM_INSTANCE_RAW").expect("raw output directory"),
    );
    std::fs::create_dir_all(&dir).unwrap();
    let path = dir.join(format!("{mode}-{p}-{role}.{kind}"));
    assert!(!path.exists());
    std::fs::write(path, bytes).unwrap();
}
fn record(mode: &str, p: Phase, role: &str, c: &Capture, im: Option<&RenderedImage>) {
    assert!(c.uploads.len() <= 1);
    let (offset, bytes) = c
        .uploads
        .first()
        .map_or((0, &[][..]), |v| (v.offset, v.bytes.as_slice()));
    raw(mode, p.name, role, "upload", bytes);
    raw(mode, p.name, role, "draw", &c.draws);
    if let Some(im) = im {
        raw(mode, p.name, role, "rgba", &im.rgba)
    }
    println!(
        "R106_CUSTOM_ROW mode={mode} phase={} role={role} calls={} offset={offset} bytes={} capacity={} draws={} image={} exact=true",
        p.name,
        c.uploads.len(),
        bytes.len(),
        p.capacity,
        c.draws.len() / 24,
        im.is_some()
    );
}
#[derive(Default)]
struct Replay {
    capacity: u64,
    bytes: Vec<u8>,
}
impl Replay {
    fn apply(&mut self, cap: u64, c: &Capture, table: &[u8]) {
        if self.capacity != cap {
            self.capacity = cap;
            self.bytes = vec![0xcd; cap as usize];
            assert_eq!(c.uploads.len(), 1);
            assert_eq!(c.uploads[0].offset, 0);
            assert_eq!(c.uploads[0].bytes.len(), table.len());
        }
        assert!(c.uploads.len() <= 1);
        for v in &c.uploads {
            let off = v.offset as usize;
            let end = off + v.bytes.len();
            assert_eq!(v.capacity, cap);
            assert!(
                off.is_multiple_of(ROW)
                    && v.bytes.len().is_multiple_of(ROW)
                    && !v.bytes.is_empty()
                    && end <= table.len()
                    && end <= self.bytes.len()
            );
            assert_eq!(v.bytes, table[off..end]);
            self.bytes[off..end].copy_from_slice(&v.bytes);
        }
        assert_eq!(&self.bytes[..table.len()], table);
    }
}
fn actual_mode(mode: &str, samples: u32, old: bool) {
    let mut candidate = renderer(mode, "candidate", samples, false);
    let mut cold = renderer(mode, "reference", samples, false);
    let mut s = State::default();
    let mesh = mesh();
    let mut replay = Replay::default();
    let (mut red, mut writes, mut bytes, mut refs) = (0, 0, 0, 0);
    for p in PHASES {
        s.advance(p.name);
        let f = authored(&s, p, &mesh);
        let table = exact_packet(&s, p);
        if p.name == "clear" {
            candidate.clear_cache();
        }
        if p.name == "portable-recovery" {
            let mut bad = f.clone();
            bad.clear[0] = f32::NAN;
            let (res, c) = observed(&mut candidate, &bad);
            assert!(matches!(res, Err(GpuError::Frame(_))));
            assert!(c.uploads.is_empty() && c.draws.is_empty());
            candidate.check_errors().unwrap();
            raw(mode, "portable-denial", "candidate", "upload", &[]);
            raw(mode, "portable-denial", "candidate", "draw", &[]);
            println!("R106_CUSTOM_PORTABLE mode={mode} typed_frame=true writes=0 draws=0");
        }
        let fault = match p.name {
            "typed-abort" => Fault::Typed,
            "backend-abort" => Fault::Backend,
            _ => Fault::None,
        };
        if fault != Fault::None {
            FAULT.with(|v| assert!(v.replace(fault) == Fault::None));
        }
        let (res, c) = observed(&mut candidate, &f);
        let im = if fault == Fault::None {
            let im = res.unwrap();
            image_check(&im, &s, p);
            assert_eq!(
                c.draws,
                exact_draws(&s, p, candidate.supports_first_instance)
            );
            Some(im)
        } else {
            assert!(if fault == Fault::Typed {
                matches!(res, Err(GpuError::InvalidFrame(ABORT)))
            } else {
                matches!(res, Err(GpuError::Backend(_)))
            });
            assert!(FAULT.with(Cell::get) == Fault::None);
            assert_eq!(c.uploads.len(), 1);
            assert!(c.draws.is_empty());
            println!(
                "R106_CUSTOM_ABORT mode={mode} phase={} typed={} backend={} consumed_once=true writes=1 draws=0",
                p.name,
                fault == Fault::Typed,
                fault == Fault::Backend
            );
            None
        };
        candidate.check_errors().unwrap();
        cold.clear_cache();
        let (res, reference) = observed(&mut cold, &f);
        let reference_im = res.unwrap();
        cold.check_errors().unwrap();
        image_check(&reference_im, &s, p);
        if let Some(im) = &im {
            assert_eq!(im.rgba, reference_im.rgba);
        }
        assert_eq!(candidate.cache.custom_instances.size(), p.capacity);
        assert_eq!(cold.cache.custom_instances.size(), p.capacity);
        assert_eq!(
            reference.draws,
            exact_draws(&s, p, cold.supports_first_instance)
        );
        assert_eq!(reference.uploads.len(), usize::from(p.n > 0));
        if let Some(v) = reference.uploads.first() {
            assert_eq!((v.offset, v.capacity), (0, p.capacity));
            assert_eq!(v.bytes, table);
        }
        replay.apply(p.capacity, &c, &table);
        let (offset, len) = c
            .uploads
            .first()
            .map_or((0, 0), |v| (v.offset as usize, v.bytes.len()));
        let actual = (c.uploads.len(), offset, len);
        let desired = (usize::from(p.bytes > 0), p.offset, p.bytes);
        red += usize::from(actual != desired);
        assert_eq!(
            actual,
            if old {
                (usize::from(p.n > 0), 0, table.len())
            } else {
                desired
            },
            "frozen actual queue phase {}",
            p.name
        );
        writes += c.uploads.len();
        bytes += len;
        refs += table.len();
        record(mode, p, "candidate", &c, im.as_ref());
        record(mode, p, "reference", &reference, Some(&reference_im));
    }
    assert_eq!(refs, 402080);
    assert_eq!(
        (writes, bytes, red),
        if old {
            (24, 402080, 14)
        } else {
            (16, 251104, 0)
        }
    );
    println!(
        "R106_CUSTOM_MODE mode={mode} phases=26 red={red} calls={writes} bytes={bytes} reference_bytes={refs} raw=156"
    );
}
#[test]
#[ignore = "requires actual native software Vulkan Full1 and negotiated Full4"]
fn r106_actual_custom_instance_uploads() {
    assert_eq!(size_of::<crate::scene::CustomInstance>(), ROW);
    let old = std::env::var_os("TRIA_R106_EXPECT_OLD_RED").is_some();
    actual_mode("full1", 1, old);
    actual_mode("full4", 4, old);
    let mut s = State::default();
    let mesh = mesh();
    let mut r = renderer("tier1", "control", 1, true);
    for p in [
        PHASES[0], PHASES[1], PHASES[2], PHASES[3], PHASES[4], PHASES[5], PHASES[12], PHASES[14],
    ] {
        s.advance(p.name);
        let f = authored(&s, p, &mesh);
        let table = exact_packet(&s, p);
        let (res, c) = observed(&mut r, &f);
        let im = res.unwrap();
        image_check(&im, &s, p);
        r.check_errors().unwrap();
        assert_eq!(c.draws, exact_draws(&s, p, false));
        assert_eq!(r.cache.custom_instances.size(), p.capacity);
        assert_eq!(c.uploads.len(), usize::from(p.n > 0));
        if let Some(v) = c.uploads.first() {
            assert_eq!((v.offset, v.capacity), (0, p.capacity));
            assert_eq!(v.bytes, table);
        }
        record("tier1", p, "control", &c, Some(&im));
    }
    println!(
        "R106_CUSTOM_DONE phase={} targets=28 red={} raw=336",
        if old { "legacy" } else { "desired" },
        if old { 28 } else { 0 }
    );
}
