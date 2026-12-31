//! R101 frozen actual native skin palette write witness. Test only.
use super::*;
use crate::{
    RenderedImage,
    cache::{R101SkinUpload, r101_start_skin_uploads, r101_take_skin_uploads},
};
use std::{cell::Cell, path::PathBuf};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Material, NodeShadows, SkinPalette, ToneMapMode};
use tria_scene::{Node, Scene};

const W: u32 = 256;
const H: u32 = 128;
const ROW: usize = 64;
const ACTORS: usize = 128;
const JOINTS: usize = 64;
const BLACK: [u8; 4] = [0, 0, 0, 255];
const GREEN: [u8; 4] = [0, 255, 0, 255];
const ABORT: &str = "R101 test-only one-shot abort after actual cache update";

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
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
    extra: usize,
    capacity: u64,
    desired_offset: usize,
    desired_bytes: usize,
    fault: Fault,
}
const PHASES: [Phase; 33] = include!("r101_skin_phases.in");

thread_local! {
    static AFTER_UPLOAD_FAULT: Cell<Fault> = const { Cell::new(Fault::None) };
}

// Invoked only by the test-only hook immediately after actual cache.update
// succeeds and before the product's command submission. No alternate upload.
pub(super) fn after_cache_update(renderer: &mut Renderer) -> Result<(), GpuError> {
    match AFTER_UPLOAD_FAULT.with(|f| f.replace(Fault::None)) {
        Fault::None => Ok(()),
        Fault::Typed => Err(GpuError::InvalidFrame(ABORT)),
        Fault::Backend => {
            let _invalid = renderer
                .device()
                .create_shader_module(wgpu::ShaderModuleDescriptor {
                    label: Some("R101 actual backend diagnostic after skin queue write"),
                    source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
                });
            let _ = renderer.device().poll(wgpu::Maintain::Wait);
            // Real production sticky/error boundary; do not fabricate success or
            // install a replacement error callback.
            renderer.check_frame_errors().map(|_| ())
        }
        _ => panic!("only post-write faults may be armed"),
    }
}

struct State {
    shift: [usize; ACTORS],
    unused_edit: bool,
    model: bool,
    camera: bool,
    rotate: bool,
}
impl State {
    fn new() -> Self {
        Self {
            shift: std::array::from_fn(|i| 2 * (i % 2)),
            unused_edit: false,
            model: false,
            camera: false,
            rotate: false,
        }
    }
    fn advance(&mut self, name: &str) {
        match name {
            "model-only" => self.model = true,
            "camera-only" => self.camera = true,
            "active-edit" => self.shift[31] = 4,
            "unused-edit" => self.unused_edit = true,
            "coarse-edit" => {
                self.shift[31] = 0;
                self.shift[32] = 2;
            }
            "rotate" => self.rotate = true,
            "typed-abort" => self.shift[0] = 2,
            "backend-abort" => self.shift[1] = 0,
            _ => {}
        }
    }
    fn model_x(&self, actor: usize) -> usize {
        usize::from(self.model && actor == 10) * 2
    }
    fn camera_x(&self) -> usize {
        usize::from(self.camera) * 2
    }
    fn order(&self, count: usize) -> Vec<usize> {
        let mut order: Vec<_> = (0..count).collect();
        if self.rotate && count != 0 {
            order.rotate_left(17);
        }
        order
    }
    fn translations(&self, actor: usize, joint: usize) -> (f32, f32) {
        if joint == 63 {
            (
                self.shift[actor] as f32 / 128.0,
                (actor + 1) as f32 / 65536.0,
            )
        } else {
            (
                (actor * JOINTS + joint + 1) as f32 / 32768.0
                    + if self.unused_edit && (actor, joint) == (3, 1) {
                        0.125
                    } else {
                        0.0
                    },
                0.0,
            )
        }
    }
}

fn fixture() -> Vec<Draw> {
    let ax = 1.0 / 64.0;
    let ay = 1.0 / 32.0;
    let mesh = MeshData::from_vertices(
        [[-ax, -ay], [ax, -ay], [ax, ay], [-ax, ay]]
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
    let mesh = Arc::new(
        mesh.with_skinning(vec![[63, 0, 0, 0]; 4], vec![[1.0, 0.0, 0.0, 0.0]; 4])
            .unwrap(),
    );
    let material = Arc::new(Material {
        base_color: [0.0, 1.0, 0.0, 1.0],
        unlit: true,
        ..Default::default()
    });
    let mut scene = Scene::new();
    (0..ACTORS)
        .map(|_| {
            let node = scene
                .add_root(Node::new("R101 skin palette actor"))
                .unwrap();
            Draw::new(node, mesh.clone(), material.clone(), Mat4::IDENTITY)
                .unwrap()
                .with_shadows(NodeShadows {
                    cast: false,
                    receive: false,
                })
        })
        .collect()
}

fn translation(tx: f32, tz: f32) -> Mat4 {
    Mat4::from_translation(Vec3::new(tx, 0.0, tz))
}
fn authored(state: &State, phase: Phase, draws: &[Draw]) -> Frame {
    let camera = state.camera_x() as f32 / 128.0;
    let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 1.0, 5.0).unwrap();
    let mut frame = Frame::new_with_camera(
        translation(camera, 0.0),
        projection,
        Vec3::new(-camera, 0.0, 0.0),
    );
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.ambient = [0.0; 3];
    frame.sun.color = [0.0; 3];
    frame.lights.sun = None;
    frame.lights.hemisphere = None;
    frame.lights.environment = None;
    frame.environment = None;
    frame.csm = None;
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.post_process.outline_width = 0.0;
    let order = state.order(phase.actors);
    let mut indexes = [0u32; ACTORS];
    for (position, &actor) in order.iter().enumerate() {
        indexes[actor] = position as u32;
        frame.skin_palettes.push(SkinPalette::new(
            (0..JOINTS)
                .map(|joint| {
                    let (x, z) = state.translations(actor, joint);
                    translation(x, z)
                })
                .collect(),
        ));
    }
    // Extra finite unreferenced records test the exact cap without changing
    // visible actor/mesh count. Prepared flattens every authored palette.
    if phase.extra > 0 {
        frame.skin_palettes.push(SkinPalette::new(
            (0..phase.extra)
                .map(|j| translation((j + 1) as f32 / 65536.0, 0.0))
                .collect(),
        ));
    }
    for (actor, original) in draws.iter().take(phase.actors).enumerate() {
        let x = -1.0 + ((actor % 16) * 16 + 6 + state.model_x(actor)) as f32 / 128.0;
        let y = 1.0 - ((actor / 16) * 16 + 6) as f32 / 64.0;
        let mut draw = original.clone().with_skin(indexes[actor]);
        draw.set_model(Mat4::from_translation(Vec3::new(x, y, 0.0)))
            .unwrap();
        frame.draws.push(draw);
    }
    frame.validate().unwrap();
    frame
}

// Literal column-major byte layout, independent of Prepared/mat4_cols/bytemuck.
fn append_matrix(out: &mut Vec<u8>, tx: f32, tz: f32) {
    for v in [
        1.0f32, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, tx, 0.0, tz, 1.0,
    ] {
        out.extend(v.to_le_bytes());
    }
}
fn exact_table(state: &State, phase: Phase) -> Vec<u8> {
    let mut out = Vec::with_capacity((phase.actors * JOINTS + phase.extra).max(1) * ROW);
    for actor in state.order(phase.actors) {
        for joint in 0..JOINTS {
            let (x, z) = state.translations(actor, joint);
            append_matrix(&mut out, x, z);
        }
    }
    for j in 0..phase.extra {
        append_matrix(&mut out, (j + 1) as f32 / 65536.0, 0.0);
    }
    if out.is_empty() {
        append_matrix(&mut out, 0.0, 0.0);
    }
    out
}
fn exact_image(state: &State, phase: Phase) -> Vec<u8> {
    let mut rgba = BLACK.repeat((W * H) as usize);
    for actor in 0..phase.actors {
        let x0 =
            (actor % 16) * 16 + 4 + state.shift[actor] + state.model_x(actor) + state.camera_x();
        let y0 = (actor / 16) * 16 + 4;
        for y in y0..y0 + 4 {
            for x in x0..x0 + 4 {
                assert!(x < W as usize && y < H as usize);
                let off = (y * W as usize + x) * 4;
                assert_eq!(&rgba[off..off + 4], &BLACK);
                rgba[off..off + 4].copy_from_slice(&GREEN);
            }
        }
    }
    rgba
}

fn renderer(mode: &str, samples: u32, role: &str) -> Renderer {
    let r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        sample_count: samples,
        shadow_size: 0,
        force_tier1: false,
    }))
    .unwrap();
    assert_eq!(r.tier(), RenderTier::WebGpuFull);
    assert_eq!(r.sample_count(), samples);
    assert_eq!(r.hdr_format(), wgpu::TextureFormat::Rgba16Float);
    assert_eq!(r.format(), wgpu::TextureFormat::Rgba8UnormSrgb);
    let info = r.adapter_info();
    assert_eq!(
        (info.backend, info.device_type),
        (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
    );
    assert!(info.name.to_lowercase().contains("llvmpipe"));
    let limits = r.device().limits();
    assert!(limits.max_buffer_size >= 4 * 1024 * 1024);
    assert!(limits.max_storage_buffer_binding_size >= 4 * 1024 * 1024);
    println!(
        "R101_SKIN_ADAPTER mode={mode} role={role} tier=WebGpuFull samples={samples} {info:?}"
    );
    r
}
fn storage_capacity(r: &Renderer) -> u64 {
    match &r.cache.frame_data {
        FrameDataStore::StorageBuffers(s) => s.skin_matrices.size(),
        FrameDataStore::DataTextures(_) => panic!("expected Full storage"),
    }
}
fn write_raw(mode: &str, phase: &str, role: &str, kind: &str, bytes: &[u8]) {
    let dir = PathBuf::from(
        std::env::var_os("TRIA_R101_SKIN_EVIDENCE").expect("exact evidence destination"),
    );
    std::fs::create_dir_all(&dir).unwrap();
    let path = dir.join(format!("{mode}-{phase}-{role}.{kind}"));
    assert!(!path.exists(), "never overwrite original evidence");
    std::fs::write(path, bytes).unwrap();
}
fn observe(
    r: &mut Renderer,
    frame: &Frame,
) -> (Result<RenderedImage, GpuError>, Vec<R101SkinUpload>) {
    r101_start_skin_uploads();
    let image = r.render_to_rgba(frame, W, H);
    (image, r101_take_skin_uploads())
}
fn image_check(image: &RenderedImage, exact: &[u8], phase: Phase) {
    assert_eq!((image.width, image.height), (W, H));
    assert_eq!(image.stats.instances, phase.actors as u32);
    assert_eq!(image.stats.triangles, (phase.actors as u64) * 2);
    assert_eq!(image.stats.shadow_draws, 0);
    assert_eq!(
        image.rgba, exact,
        "actual independent analytic pixels {}",
        phase.name
    );
}
#[derive(Default)]
struct Replay {
    capacity: u64,
    bytes: Vec<u8>,
}
impl Replay {
    fn apply(&mut self, capacity: u64, calls: &[R101SkinUpload], exact: &[u8]) {
        if self.capacity != capacity {
            self.capacity = capacity;
            self.bytes = vec![0xcd; capacity as usize];
            assert_eq!(calls.len(), 1, "new allocation needs complete write");
            assert_eq!(calls[0].offset, 0);
            assert_eq!(calls[0].bytes.len(), exact.len());
        }
        assert!(calls.len() <= 1, "only one coarse matrix write permitted");
        for call in calls {
            let offset = call.offset as usize;
            assert_eq!(call.capacity, capacity);
            assert!(offset.is_multiple_of(ROW) && call.bytes.len().is_multiple_of(ROW));
            assert!(!call.bytes.is_empty());
            let end = offset + call.bytes.len();
            assert!(end <= self.bytes.len() && end <= exact.len());
            assert_eq!(call.bytes, exact[offset..end]);
            self.bytes[offset..end].copy_from_slice(&call.bytes);
        }
        assert_eq!(
            &self.bytes[..exact.len()],
            exact,
            "exact independent trace replay"
        );
    }
}
fn witness(
    mode: &str,
    phase: Phase,
    role: &str,
    calls: &[R101SkinUpload],
    image: Option<&RenderedImage>,
) {
    assert!(calls.len() <= 1);
    let (offset, raw) = calls
        .first()
        .map_or((0, &[][..]), |c| (c.offset, c.bytes.as_slice()));
    write_raw(mode, phase.name, role, "upload", raw);
    if let Some(img) = image {
        write_raw(mode, phase.name, role, "rgba", &img.rgba);
    }
    println!(
        "R101_SKIN_ROW mode={mode} phase={} role={role} calls={} offset={offset} bytes={} capacity={} image={} table_exact=true",
        phase.name,
        calls.len(),
        raw.len(),
        phase.capacity,
        image.is_some()
    );
}
fn portable_reject(r: &mut Renderer, f: &Frame, mode: &str) {
    let mut bad = f.clone();
    bad.skin_palettes[0].matrices[0].elements[0] = f32::NAN;
    let (result, calls) = observe(r, &bad);
    assert!(matches!(result, Err(GpuError::Frame(_))));
    assert!(calls.is_empty());
    r.check_errors().unwrap();
    write_raw(mode, "portable-denial", "candidate", "upload", &[]);
    println!("R101_SKIN_PORTABLE mode={mode} nonfinite_palette=true typed_frame=true writes=0");
}

#[test]
#[ignore = "requires actual native software Vulkan Full1 and negotiated Full4"]
fn r101_actual_skin_upload_matrix_rows() {
    let old = std::env::var_os("TRIA_R101_EXPECT_OLD_RED").is_some();
    let mut all_unresolved = 0;
    for (mode, samples) in [("full1", 1), ("full4", 4)] {
        let draws = fixture();
        let mut state = State::new();
        let mut candidate = renderer(mode, samples, "candidate");
        let mut reference = renderer(mode, samples, "reference");
        let mut replay = Replay::default();
        let mut unresolved = 0;
        let mut total_calls = 0;
        let mut total_bytes = 0;
        let mut reference_bytes = 0;
        for phase in PHASES {
            state.advance(phase.name);
            let frame = authored(&state, phase, &draws);
            let table = exact_table(&state, phase);
            let expected = exact_image(&state, phase);
            if phase.fault == Fault::Clear {
                candidate.clear_cache();
            }
            if phase.fault == Fault::Portable {
                portable_reject(&mut candidate, &frame, mode);
            }
            let fault = matches!(phase.fault, Fault::Typed | Fault::Backend);
            if fault {
                AFTER_UPLOAD_FAULT.with(|f| assert_eq!(f.replace(phase.fault), Fault::None));
            }
            let (result, calls) = observe(&mut candidate, &frame);
            let image = if fault {
                match phase.fault {
                    Fault::Typed => assert!(matches!(result, Err(GpuError::InvalidFrame(ABORT)))),
                    Fault::Backend => assert!(matches!(result, Err(GpuError::Backend(_)))),
                    _ => unreachable!(),
                }
                assert_eq!(AFTER_UPLOAD_FAULT.with(Cell::get), Fault::None);
                assert_eq!(
                    calls.len(),
                    1,
                    "fault must follow an actual skin queue write"
                );
                candidate.check_errors().unwrap();
                println!(
                    "R101_SKIN_ABORT mode={mode} phase={} typed={} real_backend={} consumed_once=true writes={}",
                    phase.name,
                    phase.fault == Fault::Typed,
                    phase.fault == Fault::Backend,
                    calls.len()
                );
                None
            } else {
                let image = result.unwrap();
                image_check(&image, &expected, phase);
                candidate.check_errors().unwrap();
                Some(image)
            };
            reference.clear_cache();
            let (cold, ref_calls) = observe(&mut reference, &frame);
            let cold = cold.unwrap();
            reference.check_errors().unwrap();
            image_check(&cold, &expected, phase);
            if let Some(img) = &image {
                assert_eq!(img.rgba, cold.rgba);
            }
            assert_eq!(storage_capacity(&candidate), phase.capacity);
            assert_eq!(storage_capacity(&reference), phase.capacity);
            assert_eq!(ref_calls.len(), 1);
            assert_eq!(ref_calls[0].capacity, phase.capacity);
            assert_eq!(ref_calls[0].offset, 0);
            assert_eq!(ref_calls[0].bytes, table);
            replay.apply(phase.capacity, &calls, &table);
            let (offset, bytes) = calls
                .first()
                .map_or((0, 0), |c| (c.offset as usize, c.bytes.len()));
            let differs = (calls.len(), offset, bytes)
                != (
                    usize::from(phase.desired_bytes > 0),
                    phase.desired_offset,
                    phase.desired_bytes,
                );
            unresolved += usize::from(differs);
            if old {
                assert_eq!(
                    (calls.len(), offset, bytes),
                    (1, 0, table.len()),
                    "old current complete upload"
                );
            } else {
                assert_eq!(
                    (calls.len(), offset, bytes),
                    (
                        usize::from(phase.desired_bytes > 0),
                        phase.desired_offset,
                        phase.desired_bytes
                    ),
                    "frozen intended single-span behavior"
                );
            }
            total_calls += calls.len();
            total_bytes += bytes;
            reference_bytes += table.len();
            witness(mode, phase, "candidate", &calls, image.as_ref());
            witness(mode, phase, "reference", &ref_calls, Some(&cold));
        }
        assert_eq!(reference_bytes, 19_726_528);
        assert_eq!(
            (total_calls, total_bytes, unresolved),
            if old {
                (33, 19_726_528, 21)
            } else {
                (18, 10_293_760, 0)
            }
        );
        all_unresolved += unresolved;
        println!(
            "R101_SKIN_MODE mode={mode} phases=33 unresolved={unresolved} calls={total_calls} bytes={total_bytes} reference_bytes={reference_bytes} raw=131"
        );
    }
    println!(
        "R101_SKIN_DONE phase={} modes=2 targets=42 unresolved={all_unresolved} raw=262",
        if old { "legacy" } else { "desired" }
    );
    assert_eq!(
        all_unresolved, 0,
        "R101 redundant native Full skin palette uploads"
    );
}
