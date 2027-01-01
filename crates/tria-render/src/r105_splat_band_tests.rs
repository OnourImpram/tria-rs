//! R105 frozen old-first CPU Gaussian-splat band work witness.
//! Operations are counted at actual loop entries, not timed.
use super::DrawSplat;
use crate::{Frame, SoftwareFramebuffer, SplatBatch, SplatRecord, ToneMapMode};
use std::sync::{
    Mutex,
    atomic::{AtomicUsize, Ordering},
};
use tria_math::{Mat4, Vec3};

const SIZE: [u32; 2] = [128, 512];
const WORKERS: [(usize, usize); 4] = [(1, 1), (2, 8), (8, 32), (17, 64)];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const RED: [u8; 4] = [188, 0, 0, 255];
static SERIAL: Mutex<()> = Mutex::new(());
static FRAME: AtomicUsize = AtomicUsize::new(0);
static FIRST: AtomicUsize = AtomicUsize::new(0);
static END: AtomicUsize = AtomicUsize::new(0);
static PROJECTED: AtomicUsize = AtomicUsize::new(0);
static VISITS: AtomicUsize = AtomicUsize::new(0);
static CLASSIFIED: AtomicUsize = AtomicUsize::new(0);
static REFS: AtomicUsize = AtomicUsize::new(0);

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
struct Work {
    projected: usize,
    visits: usize,
    classified: usize,
    refs: usize,
}

pub(super) fn register(frame: &Frame, splats: &[DrawSplat]) {
    if FRAME.load(Ordering::Acquire) == frame as *const Frame as usize {
        let first = splats.as_ptr() as usize;
        PROJECTED.store(splats.len(), Ordering::Relaxed);
        END.store(first + std::mem::size_of_val(splats), Ordering::Relaxed);
        FIRST.store(first, Ordering::Release);
    }
}

// Deactivate before the projected Vec is dropped; independently concurrent
// ordinary tests could otherwise reuse its allocation during postprocessing.
pub(super) fn unregister(frame: &Frame) {
    if FRAME.load(Ordering::Acquire) == frame as *const Frame as usize {
        FIRST.store(0, Ordering::Release);
    }
}

fn count(s: &DrawSplat, slot: &AtomicUsize) {
    let p = s as *const DrawSplat as usize;
    let first = FIRST.load(Ordering::Acquire);
    if first != 0 && p >= first && p < END.load(Ordering::Relaxed) {
        slot.fetch_add(1, Ordering::Relaxed);
    }
}

pub(super) fn visit(s: &DrawSplat) {
    count(s, &VISITS);
}

// Future bounded candidate hooks; OLD cannot call these.
#[allow(dead_code)]
pub(super) fn classify(s: &DrawSplat) {
    count(s, &CLASSIFIED);
}

#[allow(dead_code)]
pub(super) fn reference(s: &DrawSplat) {
    count(s, &REFS);
}

struct Capture;

impl Capture {
    fn start(frame: &Frame) -> Self {
        assert_eq!(FRAME.load(Ordering::Acquire), 0);
        for slot in [&FIRST, &END, &PROJECTED, &VISITS, &CLASSIFIED, &REFS] {
            slot.store(0, Ordering::Relaxed);
        }
        FRAME.store(frame as *const Frame as usize, Ordering::Release);
        Self
    }

    fn finish(self) -> Work {
        FIRST.store(0, Ordering::Release);
        FRAME.store(0, Ordering::Release);
        Work {
            projected: PROJECTED.load(Ordering::Relaxed),
            visits: VISITS.load(Ordering::Relaxed),
            classified: CLASSIFIED.load(Ordering::Relaxed),
            refs: REFS.load(Ordering::Relaxed),
        }
    }
}

impl Drop for Capture {
    fn drop(&mut self) {
        FIRST.store(0, Ordering::Release);
        FRAME.store(0, Ordering::Release);
    }
}

fn base() -> Frame {
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame
}

fn record(x: f32, y: f32, z: f32, rgb: [f32; 3]) -> SplatRecord {
    SplatRecord {
        position: [2.0 * x / 128.0 - 1.0, 1.0 - 2.0 * y / 512.0, z],
        opacity: 0.5,
        scale_or_conic: [16.0, 0.0, 16.0],
        rotation: [0.0, 0.0, 0.0, 1.0],
        radius_px: 1.0,
        color: [rgb[0], rgb[1], rgb[2], 0.5],
    }
}

fn batch(frame: &mut Frame, records: Vec<SplatRecord>, projected: bool) {
    frame.splat_batches.push(SplatBatch {
        splats: records.into(),
        projected,
        model: Mat4::IDENTITY,
    });
}

fn dense(blend: bool) -> Frame {
    let mut frame = base();
    let mut records = Vec::with_capacity(8192);
    for y in 0..128 {
        for x in 0..64 {
            records.push(record(
                1.5 + 2.0 * x as f32,
                1.5 + 4.0 * y as f32,
                0.5,
                [1.0, 0.0, 0.0],
            ));
        }
    }
    batch(&mut frame, records, true);
    if blend {
        // Far blue was submitted after red; stable depth sort must place it
        // first. Equal-depth green was submitted after red and remains last.
        batch(
            &mut frame,
            vec![record(1.5, 1.5, 0.75, [0.0, 0.0, 1.0])],
            true,
        );
        batch(
            &mut frame,
            vec![record(1.5, 1.5, 0.5, [0.0, 1.0, 0.0])],
            true,
        );
    }
    frame
}

fn sparse() -> Frame {
    let mut frame = base();
    let mut crossing = record(5.0, 8.0, 0.5, [1.0; 3]);
    crossing.scale_or_conic = [0.0; 3];
    crossing.radius_px = 2.0;
    let mut filtered = record(20.5, 20.5, 0.5, [1.0; 3]);
    filtered.opacity = 0.003;
    batch(
        &mut frame,
        vec![
            record(1.5, 1.5, 0.5, [1.0, 0.0, 0.0]),
            crossing,
            record(10.5, 20.5, 1.0, [1.0; 3]),
            record(-20.5, 20.5, 0.5, [1.0; 3]),
            record(10.5, 600.5, 0.5, [1.0; 3]),
            filtered,
        ],
        true,
    );
    frame
}

fn mixed() -> Frame {
    let mut frame = base();
    let mut raw = record(17.5, 63.5, 0.5, [1.0, 0.0, 0.0]);
    raw.scale_or_conic = [0.001; 3];
    batch(&mut frame, vec![raw], false);
    batch(
        &mut frame,
        vec![record(17.5, 63.5, 0.5, [0.0, 1.0, 0.0])],
        true,
    );
    frame
}

fn render(frame: &Frame, workers: usize) -> (SoftwareFramebuffer, Work) {
    let capture = Capture::start(frame);
    let mut image = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    image.render_with_workers(frame, workers).unwrap();
    (image, capture.finish())
}

fn raw(case: &str, workers: usize, image: &SoftwareFramebuffer, work: Work) {
    println!(
        "R105_SPLAT_WORK case={case} workers={workers} projected={} visits={} classified={} refs={}",
        work.projected, work.visits, work.classified, work.refs,
    );
    if let Some(dir) = std::env::var_os("TRIA_R105_SPLAT_BANDS_RAW") {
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
                "sparse" if (x, y) == (1, 1) => RED,
                "sparse" if (3..7).contains(&x) && (6..10).contains(&y) => [188, 188, 188, 255],
                "mixed" if (x, y) == (17, 63) => [137, 188, 0, 255],
                "mixed" if (16..=18).contains(&x) && (62..=64).contains(&y) => {
                    let red = if x == 17 {
                        100
                    } else if y == 63 {
                        88
                    } else {
                        43
                    };
                    [red, 0, 0, 255]
                }
                "blend" if (x, y) == (1, 1) => [137, 188, 99, 255],
                "dense" | "blend" if x % 2 == 1 && y % 4 == 1 => RED,
                _ => BLACK,
            };
            assert_eq!(image.pixels()[i], expected, "{case} ({x},{y})");
            assert_eq!(image.depth()[i].to_bits(), 1.0_f32.to_bits());
        }
    }
}

fn identical(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert_eq!(a.rgba8(), b.rgba8(), "RGBA bytes");
    assert!(
        a.depth()
            .iter()
            .zip(b.depth())
            .all(|(a, b)| a.to_bits() == b.to_bits())
    );
}

#[test]
fn r105_splat_band_positive_controls() {
    let _serial = SERIAL
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    for (case, frame, n) in [("sparse", sparse(), 5), ("mixed", mixed(), 2)] {
        let (oracle, _) = render(&frame, 1);
        for (workers, bands) in WORKERS {
            let (image, work) = render(&frame, workers);
            literal(&image, case);
            identical(&oracle, &image);
            assert_eq!(
                work,
                Work {
                    projected: n,
                    visits: n * bands,
                    ..Work::default()
                },
            );
            raw(case, workers, &image, work);
        }
    }
    let mut invalid = base();
    let mut bad = record(1.5, 1.5, 0.5, [1.0; 3]);
    bad.opacity = f32::NAN;
    batch(&mut invalid, vec![bad], true);
    let mut image = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    assert!(matches!(
        image.render_with_workers(&invalid, 2),
        Err(crate::FrameError::InvalidBatch)
    ));
    println!("R105_SPLAT_POSITIVE_CONTROLS_PASSED");
}

#[test]
fn r105_splat_band_required_actual_work() {
    let _serial = SERIAL
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let mut mismatches = Vec::new();
    for (case, frame, n) in [("dense", dense(false), 8192), ("blend", dense(true), 8194)] {
        let (oracle, first) = render(&frame, 1);
        literal(&oracle, case);
        assert_eq!(
            first,
            Work {
                projected: n,
                visits: n,
                ..Work::default()
            },
        );
        raw(case, 1, &oracle, first);
        for (workers, _) in WORKERS.into_iter().skip(1) {
            let (image, work) = render(&frame, workers);
            literal(&image, case);
            identical(&oracle, &image);
            raw(case, workers, &image, work);
            let expected = Work {
                projected: n,
                visits: n,
                classified: n,
                refs: n,
            };
            if work != expected {
                mismatches.push((case, workers, work, expected));
            }
        }
    }
    println!("R105_SPLAT_REQUIRED_LITERAL_CONTROLS_PASSED");
    assert!(
        mismatches.is_empty(),
        "R105_SPLAT_BAND_INDEX_REQUIRED: {mismatches:?}"
    );
    println!("R105_SPLAT_DESIRED_WORK_PASSED");
}
