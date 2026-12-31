//! R103 old-first actual raw PointList source-occurrence work witness.
//! No timing, GPU, or visual approximation claims. Only cfg(test) observes
//! the existing raw raster loop. Product indexing is deliberately absent.
use crate::{Draw, Frame, Material, SoftwareFramebuffer};
use std::sync::{
    Arc, Mutex,
    atomic::{AtomicBool, Ordering},
};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_scene::{Node, NodeId, Scene};

const SIZE: [u32; 2] = [128, 512];
const RED: [u8; 4] = [255, 0, 0, 255];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const DEPTH: f32 = 0.5;

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
struct Work {
    builds: usize,
    visits: usize,
    attached: usize,
    cells: usize,
    references: usize,
}

fn direct(n: usize, bands: usize) -> Work {
    Work {
        visits: n * bands,
        ..Work::default()
    }
}

fn indexed(n: usize, valid: usize, bands: usize) -> Work {
    Work {
        builds: n,
        visits: valid,
        attached: 1,
        cells: bands,
        references: valid,
    }
}

struct Entry {
    mesh: usize,
    node: NodeId,
    work: Work,
}
static SERIAL: Mutex<()> = Mutex::new(());
static TRACE: Mutex<Option<Entry>> = Mutex::new(None);
static ACTIVE: AtomicBool = AtomicBool::new(false);

fn identity(draw: &Draw) -> usize {
    Arc::as_ptr(&draw.mesh) as usize
}

fn update(draw: &Draw, f: impl FnOnce(&mut Work)) {
    if !ACTIVE.load(Ordering::Acquire) {
        return;
    }
    let mut trace = TRACE.lock().unwrap();
    if let Some(entry) = trace.as_mut()
        && entry.mesh == identity(draw)
        && entry.node == draw.node
    {
        f(&mut entry.work);
    }
}

pub(super) fn raster_visit(draw: &Draw) {
    update(draw, |w| w.visits += 1);
}

// Frozen interface for future candidate preparation, not invoked by OLD.
#[allow(dead_code)]
pub(super) fn build_visit(draw: &Draw) {
    update(draw, |w| w.builds += 1);
}

// Frozen interface for successful attachment, not invoked by OLD.
#[allow(dead_code)]
pub(super) fn attached(draw: &Draw, cells: usize, references: usize) {
    update(draw, |w| {
        w.attached += 1;
        w.cells += cells;
        w.references += references;
    });
}

struct Capture;
impl Capture {
    fn start(draw: &Draw) -> Self {
        let mut trace = TRACE.lock().unwrap();
        assert!(trace.is_none());
        *trace = Some(Entry {
            mesh: identity(draw),
            node: draw.node,
            work: Work::default(),
        });
        drop(trace);
        ACTIVE.store(true, Ordering::Release);
        Self
    }

    fn finish(self) -> Work {
        ACTIVE.store(false, Ordering::Release);
        let mut trace = TRACE.lock().unwrap();
        let work = trace.take().unwrap().work;
        drop(trace);
        work
    }
}
impl Drop for Capture {
    fn drop(&mut self) {
        ACTIVE.store(false, Ordering::Release);
        if let Ok(mut trace) = TRACE.lock() {
            *trace = None;
        }
    }
}

fn ndc(x: f32, y: f32, z: f32) -> Vertex {
    Vertex {
        position: Vec3::new(x, y, z),
        normal: Vec3::Z,
        uv: [0.0, 0.0],
    }
}

fn pixel(x: usize, y: usize, z: f32) -> Vertex {
    // Dyadic NDC centers for this exact power-of-two viewport.
    ndc(
        2.0 * (x as f32 + 0.5) / SIZE[0] as f32 - 1.0,
        1.0 - 2.0 * (y as f32 + 0.5) / SIZE[1] as f32,
        z,
    )
}

fn frame(mesh: MeshData, material: Material) -> Frame {
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z);
    f.clear = [0.0, 0.0, 0.0, 1.0];
    let node = Scene::new()
        .add_root(Node::new("R103 raw point rows"))
        .unwrap();
    f.draws
        .push(Draw::new(node, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY).unwrap());
    f.validate().unwrap();
    f
}

fn red() -> Material {
    Material {
        unlit: true,
        base_color: [1.0, 0.0, 0.0, 1.0],
        ..Default::default()
    }
}

fn sparse() -> Frame {
    let v: Vec<_> = (0..32)
        .map(|i| pixel(1, if i == 31 { 509 } else { 1 + 16 * i }, DEPTH))
        .collect();
    let ids = (0..32).collect();
    frame(MeshData::from_points(v, ids).unwrap(), red())
}

fn dense(blend: bool) -> Frame {
    let mut v = Vec::new();
    for y in 0..128 {
        for x in 0..64 {
            v.push(pixel(1 + 2 * x, 1 + 4 * y, DEPTH));
        }
    }
    let mut ids: Vec<u32> = (0..8192).collect();
    if !blend {
        return frame(MeshData::from_points(v, ids).unwrap(), red());
    }
    let mut colors = vec![[1.0, 0.0, 0.0, 0.5]; v.len()];
    // Two additional vertices at the first pixel. Repeat the green
    // occurrence after blue: source-over order, with no depth write, matters.
    v.extend([pixel(1, 1, DEPTH), pixel(1, 1, DEPTH)]);
    colors.extend([[0.0, 1.0, 0.0, 0.5], [0.0, 0.0, 1.0, 0.5]]);
    ids.extend([8192, 8193, 8192]);
    // Right and bottom viewport edges floor outside; the third is clipped.
    // Keep the original index occurrences and do not alter projection.
    v.extend([
        ndc(1.0, 0.0, DEPTH),
        ndc(0.0, -1.0, DEPTH),
        ndc(0.0, 0.0, -0.25),
    ]);
    colors.extend([[1.0, 1.0, 1.0, 0.5]; 3]);
    ids.extend([8194, 8195, 8196]);
    frame(
        MeshData::from_points(v, ids)
            .unwrap()
            .with_colors(colors)
            .unwrap(),
        Material {
            unlit: true,
            blend: true,
            ..Default::default()
        },
    )
}

fn masked_boundary() -> Frame {
    let v = vec![
        pixel(4, 4, DEPTH),
        pixel(4, 4, DEPTH),
        pixel(4, 4, DEPTH),
        ndc(-1.0, 1.0, 0.0),
        ndc(1.0, 0.0, DEPTH),
        ndc(0.0, -1.0, DEPTH),
        ndc(2.0, 0.0, DEPTH),
        ndc(0.0, 0.0, 1.0),
        ndc(0.0, 0.0, -0.25),
    ];
    let colors = vec![
        [1.0, 0.0, 0.0, 0.25],
        [0.0, 1.0, 0.0, 0.5],
        [1.0, 0.0, 0.0, 1.0],
        [0.0, 0.0, 1.0, 1.0],
        [1.0; 4],
        [1.0; 4],
        [1.0; 4],
        [1.0; 4],
        [1.0; 4],
    ];
    // Low-alpha first is rejected; alpha exactly at cutoff admits green;
    // equal-depth red and repeated green cannot replace its depth.
    frame(
        MeshData::from_points(v, vec![0, 1, 2, 1, 3, 4, 5, 6, 7, 8])
            .unwrap()
            .with_colors(colors)
            .unwrap(),
        Material {
            unlit: true,
            alpha_cutoff: Some(0.5),
            ..Default::default()
        },
    )
}

fn render(f: &Frame, workers: usize) -> (SoftwareFramebuffer, Work) {
    let capture = Capture::start(&f.draws[0]);
    let mut image = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    image.render_with_workers(f, workers).unwrap();
    (image, capture.finish())
}

fn raw(case: &str, workers: usize, image: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R103_RAW_POINT_BANDS_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let depth: Vec<u8> = image.depth().iter().flat_map(|v| v.to_le_bytes()).collect();
        std::fs::write(dir.join(format!("{case}-w{workers}.rgba")), image.rgba8()).unwrap();
        std::fs::write(dir.join(format!("{case}-w{workers}.depth")), depth).unwrap();
    }
}

fn report(case: &str, workers: usize, work: Work) {
    println!(
        "R103_RAW_POINT_WORK case={case} workers={workers} builds={} visits={} attached={} cells={} refs={} total={}",
        work.builds,
        work.visits,
        work.attached,
        work.cells,
        work.references,
        work.builds + work.visits,
    );
}

fn identical(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert_eq!(a.rgba8(), b.rgba8(), "literal RGBA");
    assert_eq!(
        a.depth().iter().map(|x| x.to_bits()).collect::<Vec<_>>(),
        b.depth().iter().map(|x| x.to_bits()).collect::<Vec<_>>(),
        "literal f32 depth bits",
    );
}

fn literal(image: &SoftwareFramebuffer, case: &str) {
    for y in 0..SIZE[1] as usize {
        for x in 0..SIZE[0] as usize {
            let i = y * SIZE[0] as usize + x;
            let (color, depth) = match case {
                "sparse" if x == 1 && ((y % 16 == 1 && y < 497) || y == 509) => (RED, DEPTH),
                "dense-red" if x % 2 == 1 && y % 4 == 1 => (RED, DEPTH),
                "masked-boundary" if x == 4 && y == 4 => ([0, 255, 0, 255], DEPTH),
                "masked-boundary" if x == 0 && y == 0 => ([0, 0, 255, 255], 0.0),
                _ => (BLACK, 1.0),
            };
            assert_eq!(image.pixels()[i], color, "{case} ({x},{y})");
            assert_eq!(
                image.depth()[i].to_bits(),
                depth.to_bits(),
                "{case} depth ({x},{y})"
            );
        }
    }
}

fn blend_literal_controls(image: &SoftwareFramebuffer) {
    assert!(
        image
            .depth()
            .iter()
            .all(|z| z.to_bits() == 1.0_f32.to_bits())
    );
    let mut lit = 0;
    for y in 0..SIZE[1] as usize {
        for x in 0..SIZE[0] as usize {
            let p = image.pixels()[y * SIZE[0] as usize + x];
            if x % 2 == 1 && y % 4 == 1 {
                lit += 1;
                if x == 1 && y == 1 {
                    assert!(
                        p[1] > p[2] && p[2] > p[0] && p[0] > 0,
                        "ordered repeated blend {p:?}"
                    );
                } else {
                    assert!(
                        p[0] > 0 && p[0] < 255 && p[1] == 0 && p[2] == 0,
                        "red half alpha {p:?}"
                    );
                }
                assert_eq!(p[3], 255);
            } else {
                assert_eq!(p, BLACK, "uncovered or clipped ({x},{y})");
            }
        }
    }
    assert_eq!(lit, 8192);
}

const WORKERS: [(usize, usize); 4] = [(1, 1), (2, 8), (8, 32), (17, 64)];

#[test]
fn r103_raw_point_band_index_positive_controls() {
    let _serial = SERIAL
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    for (name, f, n) in [
        ("sparse", sparse(), 32),
        ("masked-boundary", masked_boundary(), 10),
    ] {
        let (oracle, old) = render(&f, 1);
        literal(&oracle, name);
        assert_eq!(old, direct(n, 1));
        raw(name, 1, &oracle);
        report(name, 1, old);
        for (workers, bands) in WORKERS.into_iter().skip(1) {
            let (image, actual) = render(&f, workers);
            identical(&oracle, &image);
            literal(&image, name);
            assert_eq!(actual, direct(n, bands));
            raw(name, workers, &image);
            report(name, workers, actual);
        }
    }
    println!("R103_RAW_POINT_POSITIVE_CONTROLS_PASSED");
}

#[test]
fn r103_raw_point_band_index_required_actual_work() {
    let _serial = SERIAL
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let mut mismatches = Vec::new();
    for (name, f, n, valid) in [
        ("dense-red", dense(false), 8192, 8192),
        ("dense-blend", dense(true), 8198, 8195),
    ] {
        let (oracle, one) = render(&f, 1);
        assert_eq!(one, direct(n, 1));
        if name == "dense-red" {
            literal(&oracle, name)
        } else {
            blend_literal_controls(&oracle)
        }
        raw(name, 1, &oracle);
        report(name, 1, one);
        for (workers, bands) in WORKERS.into_iter().skip(1) {
            let (actual, work) = render(&f, workers);
            identical(&oracle, &actual);
            if name == "dense-red" {
                literal(&actual, name)
            } else {
                blend_literal_controls(&actual)
            }
            raw(name, workers, &actual);
            report(name, workers, work);
            let expected = indexed(n, valid, bands);
            if work != expected {
                mismatches.push((name, workers, work, expected));
            }
        }
    }
    println!("R103_RAW_POINT_REQUIRED_LITERAL_CONTROLS_PASSED");
    assert!(
        mismatches.is_empty(),
        "R103_RAW_POINT_BAND_INDEX_REQUIRED: {mismatches:?}"
    );
    println!("R103_RAW_POINT_DESIRED_WORK_PASSED");
}
