//! Ordinary native raw-point projection: temporary tuple requests, not time or RSS.
use crate::{Draw, Frame, Material, SoftwareFramebuffer};
use std::sync::{
    Arc, Mutex,
    atomic::{AtomicBool, Ordering},
};
use tria_geometry::{MeshData, MorphTarget, Vertex};
use tria_math::{Mat4, Vec3};
use tria_scene::{Node, NodeId, Scene};

const SIZE: [u32; 2] = [128, 256];
const N: usize = 32768;
const WORKERS: [usize; 3] = [1, 4, 16];

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
struct Work {
    buffers: usize,
    tuples: usize,
    capacity: usize,
    prepared: usize,
    corners: usize,
    flat: usize,
}

struct Entry {
    node: NodeId,
    mesh: usize,
    work: Work,
}

static SERIAL: Mutex<()> = Mutex::new(());
static ACTIVE: AtomicBool = AtomicBool::new(false);
static TRACE: Mutex<Option<Entry>> = Mutex::new(None);

fn update(draw: &Draw, f: impl FnOnce(&mut Work)) {
    if !ACTIVE.load(Ordering::Acquire) {
        return;
    }
    let mut trace = TRACE.lock().unwrap();
    if let Some(entry) = trace.as_mut()
        && entry.node == draw.node
        && entry.mesh == Arc::as_ptr(&draw.mesh) as usize
    {
        f(&mut entry.work);
    }
}

pub(super) fn temporary(draw: &Draw, tuples: usize, capacity: usize) {
    update(draw, |w| {
        w.buffers += 1;
        w.tuples += tuples;
        w.capacity += capacity;
    });
}

pub(super) fn prepared(draw: &Draw, corners: usize, flat: bool) {
    update(draw, |w| {
        w.prepared += 1;
        w.corners += corners;
        w.flat += usize::from(flat);
    });
}

struct Capture;

impl Capture {
    fn start(draw: &Draw) -> Self {
        let mut trace = TRACE.lock().unwrap();
        assert!(trace.is_none());
        *trace = Some(Entry {
            node: draw.node,
            mesh: Arc::as_ptr(&draw.mesh) as usize,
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

fn vertex(x: f32, y: f32, z: f32) -> Vertex {
    Vertex {
        position: Vec3::new(x, y, z),
        normal: Vec3::Z,
        uv: [-0.0, 1.0],
    }
}

fn pixel(x: u32, y: u32, z: f32) -> Vertex {
    vertex(
        2.0 * (x as f32 + 0.5) / SIZE[0] as f32 - 1.0,
        1.0 - 2.0 * (y as f32 + 0.5) / SIZE[1] as f32,
        z,
    )
}

fn frame(case: &str) -> Frame {
    let dense = case == "dense";
    let mut points: Vec<_> = if dense {
        (0..SIZE[1])
            .flat_map(|y| (0..SIZE[0]).map(move |x| pixel(x, y, 0.5)))
            .collect()
    } else {
        vec![pixel(2, 3, 0.5)]
    };
    let mut colors = vec![[1.0, 0.0, 0.0, 1.0]; points.len()];
    let mut indices: Vec<u32> = (0..points.len() as u32).collect();
    if dense {
        assert_eq!(points.len(), N);
        // Equal-depth order, inclusive alpha equality, right/bottom raster
        // edges, far and near clipping; one unused finite source vertex.
        points.extend([
            pixel(0, 0, 0.5),
            vertex(1.0, 0.0, 0.5),
            vertex(0.0, -1.0, 0.5),
            pixel(1, 0, 1.0),
            pixel(1, 0, -0.25),
            pixel(2, 0, 0.0),
        ]);
        colors.extend([
            [0.0, 1.0, 0.0, 0.5],
            [0.0, 0.0, 1.0, 1.0],
            [0.0, 0.0, 1.0, 1.0],
            [0.0, 0.0, 1.0, 1.0],
            [0.0, 0.0, 1.0, 1.0],
            [0.0, 0.0, 1.0, 1.0],
        ]);
        indices.insert(0, N as u32);
        indices.extend((N as u32)..(N as u32 + 5));
    }
    let mut mesh = MeshData::from_points(points, indices)
        .unwrap()
        .with_colors(colors)
        .unwrap();
    if case == "posed" {
        mesh = mesh
            .with_morph_targets(vec![MorphTarget {
                position_deltas: vec![[2.0 / SIZE[0] as f32, 0.0, 0.0]],
                ..Default::default()
            }])
            .unwrap();
    }
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    let node = Scene::new()
        .add_root(Node::new("R110 raw rest stream"))
        .unwrap();
    let mut draw = Draw::new(
        node,
        Arc::new(mesh),
        Arc::new(Material {
            unlit: true,
            alpha_cutoff: Some(0.5),
            ..Default::default()
        }),
        Mat4::IDENTITY,
    )
    .unwrap();
    if case == "dormant" {
        // Preserve the historically excluded dormant morph stream.
        draw = draw.with_morph_weights(vec![-0.0]);
    } else if case == "posed" {
        draw = draw.with_morph_weights(vec![1.0]);
    }
    frame.draws.push(draw);
    frame.validate().unwrap();
    frame
}

fn raw(case: &str, workers: usize, suffix: &str, bytes: &[u8]) {
    if let Some(dir) = std::env::var_os("TRIA_R110_RAW_POINT_REST_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let p = dir.join(format!("{case}-w{workers}.{suffix}"));
        assert!(!p.exists());
        std::fs::write(p, bytes).unwrap();
    }
}

fn actual(case: &str, workers: usize) -> Work {
    let f = frame(case);
    let capture = Capture::start(&f.draws[0]);
    let mut image = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    image.render_with_workers(&f, workers).unwrap();
    let work = capture.finish();
    let dense = case == "dense";
    for y in 0..SIZE[1] {
        for x in 0..SIZE[0] {
            let (color, depth) = if dense && x == 0 && y == 0 {
                ([0, 255, 0, 255], 0.5_f32)
            } else if dense || (x, y) == (if case == "posed" { 3 } else { 2 }, 3) {
                ([255, 0, 0, 255], 0.5_f32)
            } else {
                ([0, 0, 0, 255], 1.0_f32)
            };
            let i = (y * SIZE[0] + x) as usize;
            assert_eq!(image.pixels()[i], color, "{case} {x},{y} color");
            assert_eq!(
                image.depth()[i].to_bits(),
                depth.to_bits(),
                "{case} {x},{y} depth"
            );
        }
    }
    raw(case, workers, "rgba", image.rgba8());
    let depth: Vec<u8> = image.depth().iter().flat_map(|z| z.to_le_bytes()).collect();
    raw(case, workers, "depth", &depth);
    println!(
        "R110_RAW_POINT_REST case={case} workers={workers} buffers={} tuples={} capacity={} prepared={} corners={} flat={}",
        work.buffers, work.tuples, work.capacity, work.prepared, work.corners, work.flat,
    );
    assert_eq!(work.prepared, 1);
    assert_eq!(work.flat, 0);
    assert_eq!(work.corners, if dense { N + 6 } else { 1 });
    work
}

#[test]
fn healthy_dormant_and_posed_raw_points_retain_legacy_path() {
    let _serial = SERIAL.lock().unwrap();
    for case in ["dormant", "posed"] {
        for workers in WORKERS {
            let work = actual(case, workers);
            assert_eq!(work.buffers, 1);
            assert_eq!(work.tuples, 1);
            assert!(work.capacity >= 1);
        }
    }
}

#[test]
fn dense_raw_points_do_not_allocate_deformation_tuples() {
    let serial = SERIAL.lock().unwrap();
    let works = WORKERS.map(|workers| actual("dense", workers));
    drop(serial);
    // Collect all physical output and actual work before target red.
    println!("R110_RAW_POINT_REST_COMPLETE cases=3");
    assert!(
        works
            .iter()
            .all(|w| w.buffers == 0 && w.tuples == 0 && w.capacity == 0),
        "R110_RAW_POINT_REST_TARGET: dense ordinary raw points requested redundant deformation storage"
    );
}
