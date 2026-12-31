//! R102 frozen ordinary row-band source-primitive visit proof.
//! Observed work is actual source visits, not clipped fan triangles, spare
//! memory, GPU work or elapsed time. All observations are cfg(test)-only.
use super::{BandIndexBudget, BandTriangleIndex, ScreenMesh};
use crate::{Draw, Frame, Material, SoftwareFramebuffer, Texture};
use std::sync::{
    Arc, Mutex,
    atomic::{AtomicBool, Ordering},
};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_scene::{Node, NodeId, Scene};

const SIZE: [u32; 2] = [128, 512];
const RED: [u8; 4] = [255, 0, 0, 255];
const DEPTH: f32 = 0.5;

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
struct Work {
    builds: usize,
    visits: usize,
    attached: usize,
    cells: usize,
    references: usize,
    fallback: usize,
}

fn direct(triangles: usize, bands: usize) -> Work {
    Work {
        visits: triangles * bands,
        ..Work::default()
    }
}

fn indexed(builds: usize, visits: usize, cells: usize, references: usize, fallback: usize) -> Work {
    Work {
        builds,
        visits,
        attached: 1,
        cells,
        references,
        fallback,
    }
}

// The live pointer plus node binds observation to this fixture draw even
// when unrelated ordinary unit tests render concurrently on other threads.
// No captures overlap between the two R102 tests during an ordinary suite.
struct Entry {
    mesh: usize,
    node: NodeId,
    work: Work,
}
static SERIAL: Mutex<()> = Mutex::new(());
static TRACE: Mutex<Option<Entry>> = Mutex::new(None);
static ACTIVE: AtomicBool = AtomicBool::new(false);

fn mesh_identity(draw: &Draw) -> usize {
    Arc::as_ptr(&draw.mesh) as usize
}

fn with_entry(draw: &Draw, update: impl FnOnce(&mut Work)) {
    if !ACTIVE.load(Ordering::Acquire) {
        return;
    }
    let mut trace = TRACE.lock().expect("R102 observer mutex");
    if let Some(entry) = trace.as_mut()
        && entry.mesh == mesh_identity(draw)
        && entry.node == draw.node
    {
        update(&mut entry.work);
    }
}

pub(super) fn build_visit(draw: &Draw) {
    with_entry(draw, |work| work.builds += 1);
}

pub(super) fn raster_visit(draw: &Draw) {
    with_entry(draw, |work| work.visits += 1);
}

pub(super) fn attached(draw: &Draw, index: &BandTriangleIndex) {
    with_entry(draw, |work| {
        work.attached += 1;
        work.cells += index.cells.len();
        work.references += index.reference_count;
        work.fallback += index.fallback.len();
    });
}

struct Capture {
    finished: bool,
}

impl Capture {
    fn start(draw: &Draw) -> Self {
        let mut trace = TRACE.lock().expect("R102 capture mutex");
        assert!(trace.is_none());
        *trace = Some(Entry {
            mesh: mesh_identity(draw),
            node: draw.node,
            work: Work::default(),
        });
        drop(trace);
        ACTIVE.store(true, Ordering::Release);
        Self { finished: false }
    }

    fn finish(mut self) -> Work {
        ACTIVE.store(false, Ordering::Release);
        self.finished = true;
        TRACE
            .lock()
            .expect("R102 capture mutex")
            .take()
            .unwrap()
            .work
    }
}

impl Drop for Capture {
    fn drop(&mut self) {
        if !self.finished {
            ACTIVE.store(false, Ordering::Release);
            if let Ok(mut trace) = TRACE.lock() {
                *trace = None;
            }
        }
    }
}

fn grid(n: u32, extent: f32, z: impl Fn(f32) -> f32) -> (Vec<Vertex>, Vec<u32>) {
    let mut vertices = Vec::new();
    let mut indices = Vec::new();
    for y in 0..=n {
        for x in 0..=n {
            let u = x as f32 / n as f32;
            let v = y as f32 / n as f32;
            let px = (2.0 * u - 1.0) * extent;
            let py = (2.0 * v - 1.0) * extent;
            vertices.push(Vertex {
                position: Vec3::new(px, py, z(px)),
                normal: Vec3::Z,
                uv: [u, v],
            });
        }
    }
    for y in 0..n {
        for x in 0..n {
            let a = y * (n + 1) + x;
            indices.extend([a, a + 1, a + n + 2, a, a + n + 2, a + n + 1]);
        }
    }
    (vertices, indices)
}

fn black_frame() -> Frame {
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z);
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f
}

fn red_material() -> Material {
    Material {
        unlit: true,
        base_color: [1.0, 0.0, 0.0, 1.0],
        ..Default::default()
    }
}

fn put(f: &mut Frame, mesh: MeshData, material: Material, selected: bool) {
    let node = Scene::new().add_root(Node::new("R102-band-proof")).unwrap();
    f.draws.push(
        Draw::new(node, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY)
            .unwrap()
            .with_selected(selected),
    );
    f.validate().unwrap();
}

fn red_grid(n: u32) -> Frame {
    let (v, i) = grid(n, 1.0, |_| DEPTH);
    let mut f = black_frame();
    put(
        &mut f,
        MeshData::from_vertices(v, i).unwrap(),
        red_material(),
        false,
    );
    f
}

fn full_span() -> Frame {
    let vertices = [(-5.0, -4.0), (5.0, -4.0), (0.0, 5.0)]
        .map(|(x, y)| Vertex {
            position: Vec3::new(x, y, DEPTH),
            normal: Vec3::Z,
            uv: [x, y],
        })
        .to_vec();
    let ids = (0..512).flat_map(|_| [0, 1, 2]).collect();
    let mut f = black_frame();
    let mut material = red_material();
    material.double_sided = true;
    put(
        &mut f,
        MeshData::from_vertices(vertices, ids).unwrap(),
        material,
        false,
    );
    f
}

fn blended() -> Frame {
    let (mut vertices, mut indices) = grid(16, 1.0, |_| DEPTH);
    let mut colors = vec![[0.05, 0.8, 0.15, 1.0]; vertices.len()];
    // Interleave three giant translucent primitives with the grid. Moving
    // fallback IDs to the end instead of the original ordinal alters paint.
    for (i, color) in [[1., 0., 0., 1.], [0., 0., 1., 1.], [1., 1., 0., 1.]]
        .into_iter()
        .enumerate()
    {
        let a = vertices.len() as u32;
        for (x, y) in [(-5., -4.), (5., -4.), (0., 5.)] {
            vertices.push(Vertex {
                position: Vec3::new(x, y, DEPTH),
                normal: Vec3::Z,
                uv: [x, y],
            });
            colors.push(color);
        }
        let at = (indices.len() / 3) * (i + 1) / 4 * 3;
        indices.splice(at..at, [a, a + 1, a + 2]);
    }
    let mesh = MeshData::from_vertices(vertices, indices)
        .unwrap()
        .with_colors(colors)
        .unwrap();
    let mut f = black_frame();
    put(
        &mut f,
        mesh,
        Material {
            unlit: true,
            blend: true,
            double_sided: true,
            base_color: [1., 1., 1., 0.35],
            ..Default::default()
        },
        false,
    );
    f
}

fn masked_selected(size: [u32; 2]) -> Frame {
    let eye = Vec3::Z * 2.0;
    let camera = tria_camera::PerspectiveCamera::new(
        eye,
        Vec3::ZERO,
        Vec3::Y,
        1.0,
        size[0] as f32 / size[1] as f32,
        0.1,
        8.0,
    )
    .unwrap();
    let mut f = Frame::new_with_camera(
        camera.view_matrix().unwrap(),
        camera.projection_matrix().unwrap(),
        eye,
    );
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.post_process.outline_width = 3.0;
    // Cross both the near and eye planes with genuine varying clip W.
    let (v, i) = grid(16, 1.2, |x| 1.9 + x * 0.5);
    let texture = Texture::new(
        2,
        2,
        vec![
            255, 0, 0, 255, 0, 255, 0, 0, 0, 0, 255, 255, 255, 255, 255, 255,
        ],
    )
    .unwrap();
    put(
        &mut f,
        MeshData::from_vertices(v, i).unwrap(),
        Material {
            unlit: true,
            double_sided: true,
            texture: Some(Arc::new(texture)),
            alpha_cutoff: Some(0.5),
            ..Default::default()
        },
        true,
    );
    f
}

fn render(f: &Frame, size: [u32; 2], workers: usize) -> SoftwareFramebuffer {
    let mut target = SoftwareFramebuffer::new(size[0], size[1]).unwrap();
    target.render_with_workers(f, workers).unwrap();
    target
}

fn render_observed(f: &Frame, size: [u32; 2], workers: usize) -> (SoftwareFramebuffer, Work) {
    // The one selected-mask control is deliberately rendered separately
    // without observation, because it also visits a selection pass.
    assert_eq!(f.draws.len(), 1);
    let capture = Capture::start(&f.draws[0]);
    let target = render(f, size, workers);
    (target, capture.finish())
}

fn raw(name: &str, workers: usize, image: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R102_MEDIUM_BANDS_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let depth: Vec<u8> = image.depth().iter().flat_map(|z| z.to_le_bytes()).collect();
        std::fs::write(dir.join(format!("{name}-w{workers}.rgba")), image.rgba8()).unwrap();
        std::fs::write(dir.join(format!("{name}-w{workers}.depth")), depth).unwrap();
    }
}

fn print_work(case: &str, workers: usize, work: Work) {
    println!(
        "R102_MEDIUM_WORK case={case} workers={workers} builds={} visits={} attached={} cells={} refs={} fallback={} total={}",
        work.builds,
        work.visits,
        work.attached,
        work.cells,
        work.references,
        work.fallback,
        work.builds + work.visits,
    );
}

fn assert_red(image: &SoftwareFramebuffer) {
    assert!(image.pixels().iter().all(|p| *p == RED));
    assert!(image.depth().iter().all(|z| z.to_bits() == DEPTH.to_bits()));
}

fn same(oracle: &SoftwareFramebuffer, actual: &SoftwareFramebuffer, name: &str) {
    assert_eq!(oracle.rgba8(), actual.rgba8(), "{name}: RGBA");
    assert_eq!(
        oracle.depth().len(),
        actual.depth().len(),
        "{name}: depth length"
    );
    assert!(
        oracle
            .depth()
            .iter()
            .zip(actual.depth())
            .all(|(a, b)| a.to_bits() == b.to_bits()),
        "{name}: depth words"
    );
}

fn prepare_denied(f: &Frame, name: &str, refs: usize, cells: usize) -> Work {
    let draw = &f.draws[0];
    let size = SIZE.map(|v| v as usize);
    let mut mesh = ScreenMesh::new(f, draw, f.unjittered_view_projection(), size).unwrap();
    let mut budget = BandIndexBudget {
        references: refs,
        cells,
    };
    let capture = Capture::start(draw);
    mesh.prepare_band_triangles(draw, size, 8, &mut budget);
    let work = capture.finish();
    assert!(mesh.band_triangles.is_none(), "{name}: denied index");
    assert_eq!(budget.references, refs, "{name}: reference budget");
    assert_eq!(budget.cells, cells, "{name}: cell budget");
    assert_eq!(work.attached, 0, "{name}: no actual index attachment");
    assert_eq!(work.visits, 0, "{name}: constructor not rasterized");
    print_work(name, 8, work);
    work
}

#[test]
fn r102_medium_band_index_positive_controls() {
    // Recover a poisoned serialization lock after another test's intentional
    // OLD desired failure, so the positive oracle still executes.
    let _serial = SERIAL
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let f = red_grid(16);
    assert_eq!(f.draws[0].mesh.triangle_count(), 512);
    let (oracle, first) = render_observed(&f, SIZE, 1);
    assert_red(&oracle);
    assert_eq!(first, direct(512, 1));
    for workers in [0, 2] {
        let (image, work) = render_observed(&f, SIZE, workers);
        print_work("control-grid", workers, work);
        assert_eq!(work, direct(512, if workers == 0 { 1 } else { 8 }));
        same(&oracle, &image, "one/two-worker unchanged");
        raw("control-grid", workers, &image);
    }
    print_work("control-grid", 1, first);
    raw("control-grid", 1, &oracle);

    let f = red_grid(4);
    assert_eq!(f.draws[0].mesh.triangle_count(), 32);
    let (image, work) = render_observed(&f, SIZE, 8);
    print_work("low-count", 8, work);
    assert_eq!(work, direct(32, 32));
    assert_red(&image);
    raw("low-count", 8, &image);

    // Existing >=1024 source-triangle route must remain admitted, with
    // exactly the same actual index cardinality and source visit work.
    let f = red_grid(32);
    let size = [64, 256];
    assert_eq!(f.draws[0].mesh.triangle_count(), 2048);
    let (oracle, first) = render_observed(&f, size, 1);
    let (image, work) = render_observed(&f, size, 8);
    print_work("legacy-dense", 1, first);
    print_work("legacy-dense", 8, work);
    assert_eq!(first, direct(2048, 1));
    assert_eq!(work, indexed(2048, 2048, 32, 2048, 0));
    assert_red(&oracle);
    same(&oracle, &image, "existing dense admission");
    raw("legacy-dense", 1, &oracle);
    raw("legacy-dense", 8, &image);

    // A visible full-span medium mesh fails the existing work criterion.
    // It may now attempt preparation, but never consumes accepted budget.
    let f = full_span();
    assert_eq!(f.draws[0].mesh.triangle_count(), 512);
    let budget = BandIndexBudget::new();
    let deny = prepare_denied(&f, "fullspan-deny", budget.references, budget.cells);
    assert!(matches!(deny.builds, 0 | 512));
    let f = red_grid(16);
    let cells = prepare_denied(&f, "zero-cell-deny", budget.references, 0);
    assert_eq!(cells, Work::default());
    let refs = prepare_denied(&f, "zero-ref-deny", 0, budget.cells);
    assert!(matches!(refs.builds, 0 | 1));

    // Corrected medium index must merge every fallback primitive in the
    // original authored paint order. Capture actual old/new visits and
    // verify exact compositing output against the single-band oracle.
    let f = blended();
    assert_eq!(f.draws[0].mesh.triangle_count(), 515);
    let (oracle, first) = render_observed(&f, SIZE, 1);
    assert_eq!(first, direct(515, 1));
    assert!(
        oracle
            .depth()
            .iter()
            .all(|z| z.to_bits() == 1.0_f32.to_bits())
    );
    assert!(oracle.pixels().iter().any(|p| *p != [0, 0, 0, 255]));
    assert!(
        oracle.pixels().windows(2).any(|p| p[0] != p[1]),
        "interleaved blend fixture must expose ordering"
    );
    print_work("blend-order", 1, first);
    raw("blend-order", 1, &oracle);
    for (workers, bands, refs) in [(8, 32, 1024), (17, 64, 2048)] {
        let (image, work) = render_observed(&f, SIZE, workers);
        print_work("blend-order", workers, work);
        let old = direct(515, bands);
        let desired = indexed(515, refs + 3 * bands, bands, refs + 3, 3);
        assert!(work == old || work == desired, "{work:?}");
        same(&oracle, &image, "interleaved fallback paint order");
        raw("blend-order", workers, &image);
    }

    // Odd target, perspective near/eye clipping, texture alpha mask, and
    // selection outline. The actual auxiliary pass has no observer so its
    // repeated work is never attributed to the ordinary-color visit gate.
    let size = [127, 513];
    let f = masked_selected(size);
    assert_eq!(f.draws[0].mesh.triangle_count(), 512);
    let oracle = render(&f, size, 1);
    assert!(oracle.depth().iter().any(|z| *z < 1.0));
    assert!(
        oracle
            .depth()
            .iter()
            .any(|z| z.to_bits() == 1.0_f32.to_bits())
    );
    raw("clipped-mask-selected", 1, &oracle);
    for workers in [8, 17] {
        let image = render(&f, size, workers);
        same(&oracle, &image, "clipped mask and selection");
        raw("clipped-mask-selected", workers, &image);
    }
    println!("R102_MEDIUM_POSITIVE_CONTROLS_PASSED");
}

#[test]
fn r102_medium_band_index_required_actual_work() {
    let _serial = SERIAL
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    // One full-size 512-source-triangle grid, plus the 128-source
    // secondary admission lower boundary. Record every actual result
    // before the single named desired gate reports old failures.
    let mut failures = Vec::new();
    for (name, n, triangles, workers_cases) in [
        (
            "required-grid",
            16,
            512,
            &[(4, 16, 512), (8, 32, 1024), (17, 64, 2048)][..],
        ),
        ("required-min", 8, 128, &[(17, 64, 1024)][..]),
    ] {
        let f = red_grid(n);
        assert_eq!(f.draws[0].mesh.triangle_count(), triangles);
        let (oracle, first) = render_observed(&f, SIZE, 1);
        assert_eq!(first, direct(triangles, 1));
        assert_red(&oracle);
        print_work(name, 1, first);
        raw(name, 1, &oracle);
        if n == 8 {
            // Active 32 bands but insufficient total work; must not
            // attempt the secondary medium index.
            let (image, work) = render_observed(&f, SIZE, 8);
            print_work(name, 8, work);
            assert_eq!(work, direct(triangles, 32));
            same(&oracle, &image, "below secondary work threshold");
            raw(name, 8, &image);
        }
        for &(workers, bands, refs) in workers_cases {
            let (image, work) = render_observed(&f, SIZE, workers);
            print_work(name, workers, work);
            same(&oracle, &image, name);
            raw(name, workers, &image);
            let old = direct(triangles, bands);
            let desired = indexed(triangles, refs, bands, refs, 0);
            assert!(work == old || work == desired, "{work:?}");
            if work != desired {
                failures.push(format!("{name}/w{workers}: {work:?}"));
            }
        }
    }
    assert!(
        failures.is_empty(),
        "R102_MEDIUM_BAND_INDEX_REQUIRED: {}",
        failures.join("; ")
    );
    println!("R102_MEDIUM_DESIRED_WORK_PASSED");
}
