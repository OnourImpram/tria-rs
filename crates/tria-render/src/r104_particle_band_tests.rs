//! R104 frozen old-first CPU particle projection and row-visit proof.
//! Test-only observations count operations; they do not time the renderer.
use crate::{Frame, ParticleBatch, ParticleInstance, SoftwareFramebuffer, Texture, ToneMapMode};
use std::sync::{
    Arc, Mutex,
    atomic::{AtomicUsize, Ordering},
};
use tria_math::{Mat4, Vec3};

const SIZE: [u32; 2] = [128, 512];
const WORKERS: [(usize, usize); 4] = [(1, 1), (2, 8), (8, 32), (17, 64)];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const RED: [u8; 4] = [255, 0, 0, 255];

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
struct Work {
    builds: usize,
    visits: usize,
    transforms: usize,
    nonempty: usize,
    refs: usize,
}

static SERIAL: Mutex<()> = Mutex::new(());
static FRAME: AtomicUsize = AtomicUsize::new(0);
static BUILDS: AtomicUsize = AtomicUsize::new(0);
static VISITS: AtomicUsize = AtomicUsize::new(0);
static TRANSFORMS: AtomicUsize = AtomicUsize::new(0);
static NONEMPTY: AtomicUsize = AtomicUsize::new(0);
static REFS: AtomicUsize = AtomicUsize::new(0);

fn frame_id(frame: &Frame) -> usize {
    frame as *const Frame as usize
}

fn count(frame: &Frame, counter: &AtomicUsize, n: usize) {
    if FRAME.load(Ordering::Acquire) == frame_id(frame) {
        counter.fetch_add(n, Ordering::Relaxed);
    }
}

pub(super) fn visit(frame: &Frame) {
    count(frame, &VISITS, 1);
}

pub(super) fn transform(frame: &Frame) {
    count(frame, &TRANSFORMS, 1);
}

pub(super) fn nonempty(frame: &Frame) {
    count(frame, &NONEMPTY, 1);
}

// Frozen observer API for candidate preparation; OLD must never call these.
#[allow(dead_code)]
pub(super) fn build(frame: &Frame) {
    count(frame, &BUILDS, 1);
}

#[allow(dead_code)]
pub(super) fn references(frame: &Frame, n: usize) {
    count(frame, &REFS, n);
}

struct Capture;

impl Capture {
    fn start(frame: &Frame) -> Self {
        assert_eq!(FRAME.load(Ordering::Acquire), 0);
        for counter in [&BUILDS, &VISITS, &TRANSFORMS, &NONEMPTY, &REFS] {
            counter.store(0, Ordering::Relaxed);
        }
        FRAME.store(frame_id(frame), Ordering::Release);
        Self
    }

    fn finish(self) -> Work {
        FRAME.store(0, Ordering::Release);
        Work {
            builds: BUILDS.load(Ordering::Relaxed),
            visits: VISITS.load(Ordering::Relaxed),
            transforms: TRANSFORMS.load(Ordering::Relaxed),
            nonempty: NONEMPTY.load(Ordering::Relaxed),
            refs: REFS.load(Ordering::Relaxed),
        }
    }
}

impl Drop for Capture {
    fn drop(&mut self) {
        FRAME.store(0, Ordering::Release);
    }
}

fn base() -> Frame {
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z);
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.post_process.tone_map = ToneMapMode::Linear;
    f
}

fn at(x: f32, y: f32, z: f32, size: f32, color: [f32; 4]) -> ParticleInstance {
    ParticleInstance {
        position_size: [
            2.0 * x / SIZE[0] as f32 - 1.0,
            1.0 - 2.0 * y / SIZE[1] as f32,
            z,
            size,
        ],
        color,
    }
}

fn batch(f: &mut Frame, particles: Vec<ParticleInstance>, textured: bool, additive: bool) {
    f.particle_batches.push(ParticleBatch {
        instances: particles.into(),
        additive,
        texture: textured.then(|| Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap())),
    });
}

fn dense(blend: bool) -> Frame {
    let mut f = base();
    let mut particles = Vec::with_capacity(8192);
    for y in 0..128 {
        for x in 0..64 {
            particles.push(at(
                (1 + 2 * x) as f32,
                (1 + 4 * y) as f32,
                0.5,
                1.0 / 1024.0,
                [1.0, 0.0, 0.0, 1.0],
            ));
        }
    }
    batch(&mut f, particles, true, false);
    if blend {
        for (color, additive) in [
            ([0.0, 1.0, 0.0, 0.5], false),
            ([0.0, 0.0, 1.0, 0.5], true),
            ([0.0, 1.0, 0.0, 0.5], false),
        ] {
            batch(
                &mut f,
                vec![at(1.0, 1.0, 0.5, 1.0 / 1024.0, color)],
                true,
                additive,
            );
        }
    }
    f
}

fn sparse() -> Frame {
    let mut f = base();
    // Procedural radius one, four pixel centers at quarter/three-quarter UV.
    batch(
        &mut f,
        vec![at(1.0, 1.0, 0.5, 1.0 / 1024.0, [1.0, 0.0, 0.0, 1.0])],
        false,
        false,
    );
    // Textured radius x=1, y=2 crosses the 8-row strip boundary.
    let white = [1.0; 4];
    batch(
        &mut f,
        vec![
            at(5.0, 8.0, 0.5, 1.0 / 128.0, white),
            at(10.0, 20.0, -0.25, 1.0 / 1024.0, white),
            at(10.0, 20.0, 1.25, 1.0 / 1024.0, white),
            at(10.0, 20.0, 0.5, 0.0, white),
            at(-20.0, 20.0, 0.5, 1.0 / 1024.0, white),
            at(10.0, 20.0, 1.0, 1.0 / 1024.0, white),
        ],
        true,
        false,
    );
    f
}

fn render(f: &Frame, workers: usize) -> (SoftwareFramebuffer, Work) {
    let capture = Capture::start(f);
    let mut image = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    image.render_with_workers(f, workers).unwrap();
    (image, capture.finish())
}

fn raw(case: &str, workers: usize, image: &SoftwareFramebuffer, work: Work) {
    println!(
        "R104_PARTICLE_WORK case={case} workers={workers} builds={} visits={} transforms={} nonempty={} refs={}",
        work.builds, work.visits, work.transforms, work.nonempty, work.refs,
    );
    if let Some(dir) = std::env::var_os("TRIA_R104_PARTICLE_BANDS_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let depth: Vec<u8> = image.depth().iter().flat_map(|v| v.to_le_bytes()).collect();
        std::fs::write(dir.join(format!("{case}-w{workers}.rgba")), image.rgba8()).unwrap();
        std::fs::write(dir.join(format!("{case}-w{workers}.depth")), depth).unwrap();
    }
}

fn literal(image: &SoftwareFramebuffer, case: &str) {
    for y in 0..SIZE[1] as usize {
        for x in 0..SIZE[0] as usize {
            let i = y * SIZE[0] as usize + x;
            let expected = match case {
                "sparse" if x < 2 && y < 2 => [137, 0, 0, 255],
                "sparse" if (4..6).contains(&x) && (6..10).contains(&y) => [255; 4],
                "blend" if x < 2 && y < 2 => [137, 225, 137, 255],
                "dense" | "blend" if y % 4 < 2 => RED,
                _ => BLACK,
            };
            assert_eq!(image.pixels()[i], expected, "{case} ({x},{y})");
            assert_eq!(image.depth()[i].to_bits(), 1.0_f32.to_bits());
        }
    }
}

fn identical(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert_eq!(a.rgba8(), b.rgba8(), "literal RGBA");
    assert!(
        a.depth()
            .iter()
            .zip(b.depth())
            .all(|(a, b)| a.to_bits() == b.to_bits())
    );
}

#[test]
fn r104_particle_band_positive_controls() {
    let _serial = SERIAL
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let f = sparse();
    let (oracle, first) = render(&f, 1);
    literal(&oracle, "sparse");
    assert_eq!(
        first,
        Work {
            visits: 7,
            transforms: 14,
            nonempty: 3,
            ..Work::default()
        }
    );
    raw("sparse", 1, &oracle, first);
    for (workers, bands) in WORKERS.into_iter().skip(1) {
        let (image, actual) = render(&f, workers);
        literal(&image, "sparse");
        identical(&oracle, &image);
        assert_eq!(
            actual,
            Work {
                visits: 7 * bands,
                transforms: 14 * bands,
                nonempty: if workers == 17 { 4 } else { 3 },
                ..Work::default()
            }
        );
        raw("sparse", workers, &image, actual);
    }
    let mut invalid = base();
    batch(
        &mut invalid,
        vec![at(1.0, 1.0, 0.5, f32::NAN, [1.0; 4])],
        true,
        false,
    );
    let mut image = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    assert!(matches!(
        image.render_with_workers(&invalid, 2),
        Err(crate::FrameError::InvalidBatch)
    ));
    println!("R104_PARTICLE_POSITIVE_CONTROLS_PASSED");
}

#[test]
fn r104_particle_band_required_actual_work() {
    let _serial = SERIAL
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let mut mismatches = Vec::new();
    for (case, f, n) in [("dense", dense(false), 8192), ("blend", dense(true), 8195)] {
        let (oracle, first) = render(&f, 1);
        literal(&oracle, case);
        assert_eq!(
            first,
            Work {
                visits: n,
                transforms: n * 3,
                nonempty: n,
                ..Work::default()
            }
        );
        raw(case, 1, &oracle, first);
        for (workers, _) in WORKERS.into_iter().skip(1) {
            let (image, actual) = render(&f, workers);
            literal(&image, case);
            identical(&oracle, &image);
            raw(case, workers, &image, actual);
            let expected = Work {
                builds: n,
                visits: n,
                transforms: n * 3,
                nonempty: n,
                refs: n,
            };
            if actual != expected {
                mismatches.push((case, workers, actual, expected));
            }
        }
    }
    println!("R104_PARTICLE_REQUIRED_LITERAL_CONTROLS_PASSED");
    assert!(
        mismatches.is_empty(),
        "R104_PARTICLE_BAND_INDEX_REQUIRED: {mismatches:?}"
    );
    println!("R104_PARTICLE_DESIRED_WORK_PASSED");
}
