//! R107 frozen actual raw, unstyled LineList primitive work witness.
//! Separate from R106's DDA sample count. Observes actual primitive clipping
//! and the frame HDR immediately before postprocessing, test-only.
use crate::{Draw, Frame, Material, SoftwareFramebuffer, ToneMapMode};
use std::sync::{
    Arc, Mutex,
    atomic::{AtomicBool, Ordering},
};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_scene::{Node, NodeId, Scene};

const WIDTH: usize = 128;
const HEIGHT: usize = 512;
const WORKERS: [(usize, usize); 4] = [(1, 1), (2, 8), (8, 32), (17, 64)];
const BLACK: [f32; 4] = [0., 0., 0., 1.];
const WHITE: [f32; 4] = [1.; 4];
const RED_HALF: [f32; 4] = [1., 0., 0., 0.5];
const GREEN_HALF: [f32; 4] = [0., 1., 0., 0.5];
const BLUE_HALF: [f32; 4] = [0., 0., 1., 0.5];

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
struct Work {
    builds: usize,
    visits: usize,
    attached: usize,
    cells: usize,
    refs: usize,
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
        refs: valid,
    }
}

struct Entry {
    frame: usize,
    mesh: usize,
    node: NodeId,
    work: Work,
    hdr: Option<Vec<[f32; 4]>>,
}
static SERIAL: Mutex<()> = Mutex::new(());
static TRACE: Mutex<Option<Entry>> = Mutex::new(None);
static ACTIVE: AtomicBool = AtomicBool::new(false);

fn update(draw: &Draw, f: impl FnOnce(&mut Work)) {
    if !ACTIVE.load(Ordering::Acquire) {
        return;
    }
    let mut trace = TRACE.lock().unwrap();
    if let Some(e) = trace.as_mut()
        && e.mesh == Arc::as_ptr(&draw.mesh) as usize
        && e.node == draw.node
    {
        f(&mut e.work);
    }
}

pub(super) fn raster_visit(draw: &Draw) {
    update(draw, |w| w.visits += 1);
}

// Frozen future observation interface. OLD does not call these.
#[allow(dead_code)]
pub(super) fn build_visit(draw: &Draw) {
    update(draw, |w| w.builds += 1);
}

#[allow(dead_code)]
pub(super) fn attached(draw: &Draw, cells: usize, refs: usize) {
    update(draw, |w| {
        w.attached += 1;
        w.cells += cells;
        w.refs += refs;
    });
}

pub(super) fn hdr(frame: &Frame, pixels: &[[f32; 4]]) {
    if !ACTIVE.load(Ordering::Acquire) {
        return;
    }
    let mut trace = TRACE.lock().unwrap();
    if let Some(e) = trace.as_mut()
        && e.frame == frame as *const Frame as usize
    {
        assert!(e.hdr.is_none());
        e.hdr = Some(pixels.to_vec());
    }
}

struct Capture;
impl Capture {
    fn start(frame: &Frame) -> Self {
        let draw = &frame.draws[0];
        let mut trace = TRACE.lock().unwrap();
        assert!(trace.is_none());
        *trace = Some(Entry {
            frame: frame as *const Frame as usize,
            mesh: Arc::as_ptr(&draw.mesh) as usize,
            node: draw.node,
            work: Work::default(),
            hdr: None,
        });
        drop(trace);
        ACTIVE.store(true, Ordering::Release);
        Self
    }

    fn finish(self) -> (Work, Vec<[f32; 4]>) {
        ACTIVE.store(false, Ordering::Release);
        let mut trace = TRACE.lock().unwrap();
        let e = trace.take().unwrap();
        drop(trace);
        (e.work, e.hdr.expect("actual pre-post HDR"))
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

#[derive(Default)]
struct Lines {
    vertices: Vec<Vertex>,
    colors: Vec<[f32; 4]>,
    ids: Vec<u32>,
}
impl Lines {
    fn push(&mut self, a: [f32; 3], b: [f32; 3], color: [f32; 4]) -> [u32; 2] {
        let i = self.vertices.len() as u32;
        for [x, y, z] in [a, b] {
            self.vertices.push(Vertex {
                position: Vec3::new(x / 64. - 1., 1. - y / 256., z),
                normal: Vec3::Z,
                uv: [0.; 2],
            });
            self.colors.push(color);
        }
        self.ids.extend([i, i + 1]);
        [i, i + 1]
    }

    fn frame(self, material: Material) -> Frame {
        let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z);
        f.clear = BLACK;
        f.post_process.tone_map = ToneMapMode::Linear;
        let mesh = MeshData::from_lines(self.vertices, self.ids)
            .unwrap()
            .with_colors(self.colors)
            .unwrap();
        let node = Scene::new()
            .add_root(Node::new("R107 raw line primitive"))
            .unwrap();
        f.draws
            .push(Draw::new(node, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY).unwrap());
        f.validate().unwrap();
        f
    }
}

fn plain() -> Material {
    Material {
        unlit: true,
        base_color: WHITE,
        ..Default::default()
    }
}

fn sparse() -> Frame {
    let mut l = Lines::default();
    for i in 0..32 {
        let y = if i == 31 { 509. } else { (1 + 16 * i) as f32 };
        l.push([1., y, 0.5], [2., y, 0.5], WHITE);
    }
    l.frame(plain())
}

fn mask() -> Frame {
    let mut l = Lines::default();
    let a = [4., 4., 0.5];
    let b = [5., 4., 0.5];
    l.push(a, b, [1., 0., 0., 0.25]);
    let g = l.push(a, b, GREEN_HALF);
    l.push(a, b, [1., 0., 0., 1.]);
    l.ids.extend(g);
    l.push([16., 440., -0.5], [80., 440., 0.5], WHITE);
    l.push([32., 128., 0.25], [96., 192., 0.25], WHITE);
    l.push([1., 509., 1.], [2., 509., 1.], WHITE);
    l.push([1., 512., 0.5], [2., 512., 0.5], WHITE);
    l.push([130., 0., 0.5], [131., 0., 0.5], WHITE);
    l.frame(Material {
        alpha_cutoff: Some(0.5),
        ..plain()
    })
}

fn dense(blend: bool) -> Frame {
    let mut l = Lines::default();
    for y in 0..128 {
        for x in 0..64 {
            let x = (2 * x) as f32;
            let y = (1 + 4 * y) as f32;
            l.push(
                [x, y, 0.5],
                [x + 1., y, 0.5],
                if blend { RED_HALF } else { WHITE },
            );
        }
    }
    if !blend {
        return l.frame(plain());
    }
    let a = [0., 1., 0.5];
    let b = [1., 1., 0.5];
    let g = l.push(a, b, GREEN_HALF);
    l.push(a, b, BLUE_HALF);
    l.ids.extend(g); // exact duplicate occurrence, not just duplicate vertices
    l.push([130., 0., 0.5], [131., 0., 0.5], WHITE);
    l.push([1., 512., 0.5], [2., 512., 0.5], WHITE);
    l.push([1., 4., -0.5], [2., 4., -0.5], WHITE);
    l.frame(Material {
        blend: true,
        ..plain()
    })
}

fn gold(case: &str) -> (Vec<[f32; 4]>, Vec<f32>) {
    let mut hdr = vec![BLACK; WIDTH * HEIGHT];
    let mut depth = vec![1.; WIDTH * HEIGHT];
    let mut pixel = |x, y, c, z| {
        let i = y * WIDTH + x;
        hdr[i] = c;
        depth[i] = z;
    };
    match case {
        "sparse" => {
            for i in 0..32 {
                let y = if i == 31 { 509 } else { 1 + 16 * i };
                for x in 1..=2 {
                    pixel(x, y, WHITE, 0.5);
                }
            }
        }
        "mask" => {
            for x in 4..=5 {
                pixel(x, 4, [0., 1., 0., 1.], 0.5);
            }
            for s in 0..=32 {
                pixel(48 + s, 440, WHITE, s as f32 / 64.);
            }
            for s in 0..=64 {
                pixel(32 + s, 128 + s, WHITE, 0.25);
            }
        }
        "dense-opaque" | "dense-blend" => {
            let blend = case == "dense-blend";
            for y in (1..512).step_by(4) {
                for x in 0..128 {
                    let c = if !blend {
                        WHITE
                    } else if y == 1 && x < 2 {
                        [0.0625, 0.625, 0.25, 1.]
                    } else {
                        [0.5, 0., 0., 1.]
                    };
                    pixel(x, y, c, if blend { 1. } else { 0.5 });
                }
            }
        }
        _ => panic!("unknown case"),
    }
    (hdr, depth)
}

fn check(case: &str, frame: &Frame, workers: usize, bands: usize) -> Work {
    let mut image = SoftwareFramebuffer::new(WIDTH as u32, HEIGHT as u32).unwrap();
    let capture = Capture::start(frame);
    image.render_with_workers(frame, workers).unwrap();
    let (work, hdr) = capture.finish();
    let (gh, gd) = gold(case);
    let bits = |h: &[[f32; 4]]| h.iter().flatten().map(|v| v.to_bits()).collect::<Vec<_>>();
    assert_eq!(bits(&hdr), bits(&gh), "pure literal HDR {case} w{workers}");
    assert!(
        image
            .depth()
            .iter()
            .zip(&gd)
            .all(|(a, b)| a.to_bits() == b.to_bits()),
        "pure literal depth {case} w{workers}"
    );
    // Independent constant expected sRGB bytes from the standard transfer,
    // not an invocation of the renderer's encoding table.
    for (p, h) in image.pixels().iter().zip(&gh) {
        let color = h.map(|v| match v {
            0. => 0,
            0.0625 => 71,
            0.25 => 137,
            0.5 => 188,
            0.625 => 207,
            1. => 255,
            _ => panic!("unexpected oracle channel"),
        });
        assert_eq!(*p, color, "literal RGBA {case} w{workers}");
    }
    if let Some(dir) = std::env::var_os("R107_RAW_LINE_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        for (ext, bytes) in [
            (
                "hdr",
                bits(&hdr)
                    .iter()
                    .flat_map(|v| v.to_le_bytes())
                    .collect::<Vec<_>>(),
            ),
            (
                "depth",
                image
                    .depth()
                    .iter()
                    .flat_map(|v| v.to_le_bytes())
                    .collect::<Vec<_>>(),
            ),
            ("rgba", image.rgba8().to_vec()),
        ] {
            std::fs::write(dir.join(format!("{case}-w{workers}.{ext}")), bytes).unwrap();
        }
    }
    println!(
        "R107_RAW_LINE_WORK case={case} workers={workers} bands={bands} builds={} visits={} attached={} cells={} refs={} total={}",
        work.builds,
        work.visits,
        work.attached,
        work.cells,
        work.refs,
        work.builds + work.visits
    );
    work
}

#[test]
fn sparse_healthy_direct() {
    let _s = SERIAL
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let frame = sparse();
    for (w, b) in WORKERS {
        assert_eq!(check("sparse", &frame, w, b), direct(32, b));
    }
    println!("R107_RAW_LINE_SPARSE_OK");
}

#[test]
fn mask_clip_depth_healthy_direct() {
    let _s = SERIAL
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let frame = mask();
    for (w, b) in WORKERS {
        assert_eq!(check("mask", &frame, w, b), direct(9, b));
    }
    println!("R107_RAW_LINE_MASK_OK");
}

#[test]
fn dense_requires_bounded_occurrence_routing() {
    let _s = SERIAL
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let mut mismatches = Vec::new();
    for (case, frame, n, valid) in [
        ("dense-opaque", dense(false), 8192, 8192),
        ("dense-blend", dense(true), 8198, 8195),
    ] {
        assert_eq!(check(case, &frame, 1, 1), direct(n, 1));
        for (w, b) in WORKERS.into_iter().skip(1) {
            let actual = check(case, &frame, w, b);
            let expected = indexed(n, valid, b);
            if actual != expected {
                mismatches.push((case, w, actual, expected));
            }
        }
    }
    println!("R107_RAW_LINE_ALL_LITERAL_OK");
    assert!(
        mismatches.is_empty(),
        "R107_RAW_LINE_INTENDED_WORK_ONLY {mismatches:?}"
    );
    println!("R107_RAW_LINE_DESIRED_WORK_OK");
}
