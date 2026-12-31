//! Actual native Full particle queue payload and rendered batch witness.
use super::*;
use crate::{
    RenderedImage,
    cache::{R102ParticleUpload, r102_start_particle_uploads, r102_take_particle_uploads},
};
use std::{
    cell::{Cell, RefCell},
    ops::Range,
    path::PathBuf,
};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, ParticleBatch, ParticleInstance, Texture, TextureFilter, ToneMapMode,
};

const W: u32 = 64;
const H: u32 = 64;
const ROW: usize = 32;
const N: usize = 65_536;
const BLACK: [u8; 4] = [0, 0, 0, 255];
const ABORT: &str = "R102 test-only one-shot abort after particle cache update";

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
    rows: usize,
    capacity: u64,
    desired_offset: usize,
    desired_bytes: usize,
    fault: Fault,
}

const PHASES: [Phase; 26] = include!("r102_particle_phases.in");

#[derive(Clone, Debug, PartialEq, Eq)]
struct DrawWitness {
    logical: Range<u32>,
    buffer_offset: u64,
    actual: Range<u32>,
    additive: bool,
    textured: bool,
    first_instance: bool,
}

thread_local! {
    static AFTER_UPLOAD_FAULT: Cell<Fault> = const { Cell::new(Fault::None) };
    static PARTICLE_DRAWS: RefCell<Option<Vec<DrawWitness>>> = const { RefCell::new(None) };
}

// The test hook is called after actual particle cache writes, before submission.
// No production error or callback is replaced.
pub(super) fn after_cache_update(renderer: &mut Renderer) -> Result<(), GpuError> {
    match AFTER_UPLOAD_FAULT.with(|f| f.replace(Fault::None)) {
        Fault::None => Ok(()),
        Fault::Typed => Err(GpuError::InvalidFrame(ABORT)),
        Fault::Backend => {
            let _invalid = renderer
                .device()
                .create_shader_module(wgpu::ShaderModuleDescriptor {
                    label: Some("R102 real backend fault after particle queue write"),
                    source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
                });
            let _ = renderer.device().poll(wgpu::Maintain::Wait);
            renderer.check_frame_errors().map(|_| ())
        }
        _ => panic!("only post-write faults may be armed"),
    }
}

// Observe the actual render pass arguments after its selected draw call.
pub(super) fn record_draw(
    logical: Range<u32>,
    buffer_offset: u64,
    actual: Range<u32>,
    additive: bool,
    textured: bool,
    first_instance: bool,
) {
    PARTICLE_DRAWS.with(|trace| {
        if let Some(draws) = trace.borrow_mut().as_mut() {
            draws.push(DrawWitness {
                logical,
                buffer_offset,
                actual,
                additive,
                textured,
                first_instance,
            });
        }
    });
}

fn literal_particle(index: usize) -> ParticleInstance {
    let (position_size, color) = match index {
        0 => ([-0.5, 0.0, -2.0, 0.25], [1.0, 0.0, 0.0, 0.5]),
        1 => ([-0.5, 0.0, -2.0, 0.25], [0.0, 0.0, 1.0, 0.25]),
        17 => ([0.5, 0.5, -2.0, 0.125], [0.0, 1.0, 0.0, 1.0]),
        32 => ([0.5, -0.5, -2.0, 0.125], [0.875, 0.0, 0.0, 0.5]),
        33 => ([0.5, -0.5, -2.0, 0.125], [0.0, 0.0, 1.0, 0.75]),
        // Finite clipped zero-size filler. Distinct binary-exact rows, including
        // both signs of zero, keep the stream large without heavy raster work.
        i => (
            [
                8.0 + (i % 32) as f32 / 32.0,
                (i % 8) as f32 / 8.0,
                -2.0,
                if i.is_multiple_of(2) { -0.0 } else { 0.0 },
            ],
            [
                (i % 64) as f32 / 64.0,
                ((i / 64) % 64) as f32 / 64.0,
                ((i / 4096) % 32) as f32 / 32.0,
                0.5,
            ],
        ),
    };
    ParticleInstance {
        position_size,
        color,
    }
}

struct State {
    rows: Vec<ParticleInstance>,
    camera: bool,
    additive: bool,
    tinted: bool,
    split: bool,
}

impl State {
    fn new() -> Self {
        Self {
            rows: (0..=N).map(literal_particle).collect(),
            camera: false,
            additive: false,
            tinted: false,
            split: false,
        }
    }

    fn advance(&mut self, name: &str) {
        match name {
            "camera" => self.camera = true,
            "blend" => self.additive = true,
            "texture" => self.tinted = true,
            "split" => self.split = true,
            "active-edit" => self.rows[17].position_size[0] = 0.25,
            "adjacent-reorder" => self.rows.swap(32, 33),
            "typed-abort" => self.rows[0].position_size[0] = -0.25,
            "backend-abort" => self.rows[1].color = [0.0, 1.0, 0.0, 0.25],
            _ => {}
        }
    }

    fn ranges(&self, count: usize) -> Vec<(Range<usize>, bool)> {
        if count == 0 {
            return Vec::new();
        }
        assert!(count >= 16);
        if self.split {
            vec![(0..2, self.additive), (2..16, false), (16..count, false)]
        } else {
            vec![(0..2, self.additive), (2..count, false)]
        }
    }
}

struct Textures {
    white: Arc<Texture>,
    tinted: Arc<Texture>,
}

impl Textures {
    fn new() -> Self {
        let make = |rgba: [u8; 4]| {
            Arc::new(
                Texture::new(1, 1, rgba.to_vec())
                    .unwrap()
                    .with_color_space(ColorSpace::Linear)
                    .with_filter(TextureFilter::Nearest),
            )
        };
        Self {
            white: make([255; 4]),
            tinted: make([64, 255, 64, 255]),
        }
    }
}

fn authored(state: &State, phase: Phase, textures: &Textures) -> Frame {
    let camera = if state.camera { 0.125 } else { 0.0 };
    let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.0, 4.0).unwrap();
    let mut frame = Frame::new_with_camera(
        Mat4::from_translation(Vec3::new(camera, 0.0, 0.0)),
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
    for (range, additive) in state.ranges(phase.rows) {
        let texture = if range.start == 0 && state.tinted {
            textures.tinted.clone()
        } else {
            textures.white.clone()
        };
        frame.particle_batches.push(ParticleBatch {
            instances: state.rows[range].to_vec().into(),
            additive,
            texture: Some(texture),
        });
    }
    frame.validate().unwrap();
    frame
}

// Literal little-endian field packing; no Prepared, bytemuck or product helper.
fn exact_table(state: &State, phase: Phase) -> Vec<u8> {
    let mut bytes = Vec::with_capacity(phase.rows * ROW);
    for row in &state.rows[..phase.rows] {
        for v in row.position_size.into_iter().chain(row.color) {
            bytes.extend(v.to_le_bytes());
        }
    }
    bytes
}

fn expected_draws(state: &State, phase: Phase, first_instance: bool) -> Vec<DrawWitness> {
    state
        .ranges(phase.rows)
        .into_iter()
        .map(|(r, additive)| {
            let logical = r.start as u32..r.end as u32;
            let (buffer_offset, actual) = if first_instance {
                (0, logical.clone())
            } else {
                (
                    u64::from(logical.start) * ROW as u64,
                    0..(logical.end - logical.start),
                )
            };
            DrawWitness {
                logical,
                buffer_offset,
                actual,
                additive,
                textured: true,
                first_instance,
            }
        })
        .collect()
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
    assert!(r.device().limits().max_buffer_size >= 4 * 1024 * 1024);
    println!(
        "R102_PARTICLE_ADAPTER mode={mode} role={role} tier=WebGpuFull samples={samples} first_instance={} {info:?}",
        r.supports_first_instance
    );
    r
}

fn raw(mode: &str, phase: &str, role: &str, kind: &str, bytes: &[u8]) {
    let dir = PathBuf::from(
        std::env::var_os("TRIA_R102_PARTICLE_EVIDENCE").expect("exact evidence destination"),
    );
    std::fs::create_dir_all(&dir).unwrap();
    let path = dir.join(format!("{mode}-{phase}-{role}.{kind}"));
    assert!(!path.exists(), "never overwrite original particle evidence");
    std::fs::write(path, bytes).unwrap();
}

type Observed = (
    Result<RenderedImage, GpuError>,
    Vec<R102ParticleUpload>,
    Vec<DrawWitness>,
);

fn observe(renderer: &mut Renderer, frame: &Frame) -> Observed {
    r102_start_particle_uploads();
    PARTICLE_DRAWS.with(|f| assert!(f.replace(Some(Vec::new())).is_none()));
    let image = renderer.render_to_rgba(frame, W, H);
    let calls = r102_take_particle_uploads();
    let draws = PARTICLE_DRAWS.with(|f| f.take().expect("active particle draw observation"));
    (image, calls, draws)
}

fn pixel(rgba: &[u8], x: usize, y: usize) -> [u8; 4] {
    let i = (y * W as usize + x) * 4;
    rgba[i..i + 4].try_into().unwrap()
}

// Independent positional/channel probes make the cold-reference comparison
// non-tautological and detect omitted metadata or an empty render.
fn image_progress(phase: Phase, image: &[u8], previous: Option<&[u8]>) {
    assert_eq!(image.len(), (W * H * 4) as usize);
    assert_eq!(pixel(image, 2, 2), BLACK);
    if phase.name == "empty" {
        assert!(image.as_chunks::<4>().0.iter().all(|&p| p == BLACK));
    } else {
        assert!(
            image
                .as_chunks::<4>()
                .0
                .iter()
                .filter(|&&p| p != BLACK)
                .count()
                > 80
        );
    }
    if phase.name == "cold" {
        assert!(previous.is_none());
        let overlap = pixel(image, 16, 32);
        assert!(overlap[0] > overlap[2] && overlap[2] > 0);
        assert!(pixel(image, 48, 16)[1] > 0);
        let ordered = pixel(image, 48, 48);
        assert!(ordered[2] > ordered[0] && ordered[0] > 0);
        return;
    }
    let prev = previous.expect("previous cold actual image");
    match phase.name {
        "camera" => {
            assert_ne!(image, prev);
            assert_ne!(pixel(prev, 9, 32), BLACK);
            assert_eq!(pixel(image, 9, 32), BLACK);
            assert_eq!(pixel(prev, 26, 32), BLACK);
            assert_ne!(pixel(image, 26, 32), BLACK);
        }
        "blend" => {
            assert_ne!(image, prev);
            assert!(pixel(image, 20, 32)[0] > pixel(prev, 20, 32)[0]);
        }
        "texture" => {
            assert_ne!(image, prev);
            let (a, b) = (pixel(prev, 20, 32), pixel(image, 20, 32));
            assert!(b[0] < a[0] && b[2] < a[2] && b[0] > 0 && b[2] > 0);
        }
        "active-edit" => {
            assert_ne!(image, prev);
            assert!(pixel(prev, 52, 16)[1] > 0);
            assert_eq!(pixel(image, 52, 16), BLACK);
            assert_eq!(pixel(prev, 44, 16), BLACK);
            assert!(pixel(image, 44, 16)[1] > 0);
        }
        "adjacent-reorder" => {
            assert_ne!(image, prev);
            let (a, b) = (pixel(prev, 52, 48), pixel(image, 52, 48));
            assert!(a[2] > a[0] && b[0] > b[2]);
        }
        "typed-abort" => {
            assert_ne!(image, prev);
            assert_eq!(pixel(prev, 34, 32), BLACK);
            assert!(pixel(image, 34, 32)[0] > 0);
        }
        "backend-abort" => {
            assert_ne!(image, prev);
            let (a, b) = (pixel(prev, 17, 32), pixel(image, 17, 32));
            assert!(b[1] > a[1] && b[2] < a[2]);
        }
        "empty" | "restore" => assert_ne!(image, prev),
        _ => assert_eq!(image, prev, "unchanged consumer visual {}", phase.name),
    }
}

fn image_stats(image: &RenderedImage) -> (u32, u64, u32, u32) {
    assert_eq!((image.width, image.height), (W, H));
    let s = image.stats;
    (s.instances, s.triangles, s.color_draws, s.shadow_draws)
}

#[derive(Default)]
struct Replay {
    capacity: u64,
    bytes: Vec<u8>,
}

impl Replay {
    fn apply(&mut self, capacity: u64, calls: &[R102ParticleUpload], exact: &[u8]) {
        if self.capacity != capacity {
            self.capacity = capacity;
            self.bytes = vec![0xcd; capacity as usize];
            assert_eq!(calls.len(), 1, "new allocation needs complete write");
            assert_eq!(calls[0].offset, 0);
            assert_eq!(calls[0].bytes.len(), exact.len());
        }
        assert!(
            calls.len() <= 1,
            "only one coarse particle-row write permitted"
        );
        for c in calls {
            let start = c.offset as usize;
            let end = start + c.bytes.len();
            assert_eq!(c.capacity, capacity);
            assert!(start.is_multiple_of(ROW) && c.bytes.len().is_multiple_of(ROW));
            assert!(!c.bytes.is_empty() && end <= self.bytes.len() && end <= exact.len());
            assert_eq!(c.bytes, exact[start..end]);
            self.bytes[start..end].copy_from_slice(&c.bytes);
        }
        assert_eq!(
            &self.bytes[..exact.len()],
            exact,
            "exact replay active prefix"
        );
    }
}

fn witness(
    mode: &str,
    phase: Phase,
    role: &str,
    calls: &[R102ParticleUpload],
    draws: &[DrawWitness],
    image: Option<&RenderedImage>,
) {
    let (off, bytes) = calls
        .first()
        .map_or((0, &[][..]), |c| (c.offset, c.bytes.as_slice()));
    raw(mode, phase.name, role, "upload", bytes);
    if let Some(i) = image {
        raw(mode, phase.name, role, "rgba", &i.rgba);
    }
    println!(
        "R102_PARTICLE_ROW mode={mode} phase={} role={role} calls={} offset={off} bytes={} capacity={} image={} table_exact=true draws={}",
        phase.name,
        calls.len(),
        bytes.len(),
        phase.capacity,
        image.is_some(),
        draws.len()
    );
    for (index, d) in draws.iter().enumerate() {
        println!(
            "R102_PARTICLE_DRAW mode={mode} phase={} role={role} index={index} logical={}..{} offset={} actual={}..{} additive={} textured={} first_instance={}",
            phase.name,
            d.logical.start,
            d.logical.end,
            d.buffer_offset,
            d.actual.start,
            d.actual.end,
            d.additive,
            d.textured,
            d.first_instance
        );
    }
}

fn portable_deny(renderer: &mut Renderer, frame: &Frame, mode: &str) {
    let mut bad = frame.clone();
    let old_revision = bad.particle_batches[0].instances.revision();
    bad.particle_batches[0].instances.to_mut()[0].position_size[0] = f32::NAN;
    assert_ne!(bad.particle_batches[0].instances.revision(), old_revision);
    let (result, calls, draws) = observe(renderer, &bad);
    assert!(matches!(result, Err(GpuError::Frame(_))));
    assert!(calls.is_empty() && draws.is_empty());
    renderer.check_errors().unwrap();
    raw(mode, "portable-denial", "candidate", "upload", &[]);
    println!(
        "R102_PARTICLE_PORTABLE mode={mode} nonfinite_particle=true new_revision=true typed_frame=true writes=0 draws=0"
    );
}

#[test]
#[ignore = "requires actual native software Vulkan Full1 and negotiated Full4"]
fn r102_actual_particle_instance_rows() {
    let old = std::env::var_os("TRIA_R102_EXPECT_OLD_RED").is_some();
    let mut all_unresolved = 0;
    for (mode, samples) in [("full1", 1), ("full4", 4)] {
        let textures = Textures::new();
        let mut state = State::new();
        let mut candidate = renderer(mode, samples, "candidate");
        let mut reference = renderer(mode, samples, "reference");
        let mut replay = Replay::default();
        let mut previous = None;
        let (mut total_calls, mut total_bytes, mut reference_bytes, mut unresolved) = (0, 0, 0, 0);
        for phase in PHASES {
            state.advance(phase.name);
            let frame = authored(&state, phase, &textures);
            let table = exact_table(&state, phase);
            assert_eq!(table.len(), phase.rows * ROW);
            if phase.fault == Fault::Clear {
                candidate.clear_cache();
            }
            if phase.fault == Fault::Portable {
                portable_deny(&mut candidate, &frame, mode);
            }
            let fault = matches!(phase.fault, Fault::Typed | Fault::Backend);
            if fault {
                AFTER_UPLOAD_FAULT.with(|f| assert_eq!(f.replace(phase.fault), Fault::None));
            }
            let (result, calls, draws) = observe(&mut candidate, &frame);
            let image = if fault {
                match phase.fault {
                    Fault::Typed => assert!(matches!(result, Err(GpuError::InvalidFrame(ABORT)))),
                    Fault::Backend => assert!(matches!(result, Err(GpuError::Backend(_)))),
                    _ => unreachable!(),
                }
                assert_eq!(AFTER_UPLOAD_FAULT.with(Cell::get), Fault::None);
                assert_eq!(calls.len(), 1, "fault follows actual queue write");
                assert!(draws.is_empty(), "no actual particle draw after abort");
                candidate.check_errors().unwrap();
                println!(
                    "R102_PARTICLE_ABORT mode={mode} phase={} typed={} real_backend={} consumed_once=true writes=1 draws=0",
                    phase.name,
                    phase.fault == Fault::Typed,
                    phase.fault == Fault::Backend
                );
                None
            } else {
                let image = result.unwrap();
                candidate.check_errors().unwrap();
                assert_eq!(
                    draws,
                    expected_draws(&state, phase, candidate.supports_first_instance)
                );
                Some(image)
            };
            reference.clear_cache();
            let (cold, ref_calls, ref_draws) = observe(&mut reference, &frame);
            let cold = cold.unwrap();
            reference.check_errors().unwrap();
            assert_eq!(
                ref_draws,
                expected_draws(&state, phase, reference.supports_first_instance)
            );
            image_progress(phase, &cold.rgba, previous.as_deref());
            if let Some(img) = &image {
                assert_eq!(image_stats(img), image_stats(&cold));
                assert_eq!(
                    img.rgba, cold.rgba,
                    "candidate actual image equals cold reference {}",
                    phase.name
                );
            }
            assert_eq!(candidate.cache.particle_instances.size(), phase.capacity);
            assert_eq!(reference.cache.particle_instances.size(), phase.capacity);
            assert_eq!(ref_calls.len(), usize::from(!table.is_empty()));
            if let Some(c) = ref_calls.first() {
                assert_eq!((c.offset, c.capacity), (0, phase.capacity));
                assert_eq!(c.bytes, table);
            }
            replay.apply(phase.capacity, &calls, &table);
            let (off, bytes) = calls
                .first()
                .map_or((0, 0), |c| (c.offset as usize, c.bytes.len()));
            let desired = (phase.desired_offset, phase.desired_bytes);
            let expected = if old { (0, table.len()) } else { desired };
            assert_eq!(
                (calls.len(), off, bytes),
                (usize::from(expected.1 != 0), expected.0, expected.1),
                "actual particle call mode={mode} phase={}",
                phase.name
            );
            unresolved += usize::from((off, bytes) != desired);
            total_calls += calls.len();
            total_bytes += bytes;
            reference_bytes += table.len();
            witness(mode, phase, "candidate", &calls, &draws, image.as_ref());
            witness(
                mode,
                phase,
                "reference",
                &ref_calls,
                &ref_draws,
                Some(&cold),
            );
            previous = Some(cold.rgba);
        }
        let expected = if old {
            (25, 51_380_288, 17)
        } else {
            (13, 17_826_016, 0)
        };
        assert_eq!((total_calls, total_bytes, unresolved), expected);
        assert_eq!(reference_bytes, 51_380_288);
        all_unresolved += unresolved;
        println!(
            "R102_PARTICLE_MODE mode={mode} phases=26 unresolved={unresolved} calls={total_calls} bytes={total_bytes} reference_bytes={reference_bytes} raw=103"
        );
    }
    println!(
        "R102_PARTICLE_DONE phase={} modes=2 targets=34 unresolved={all_unresolved} raw=206",
        if old { "legacy" } else { "desired" }
    );
    assert_eq!(
        all_unresolved, 0,
        "R102 redundant native Full particle instance uploads after all exact healthy controls"
    );
}
