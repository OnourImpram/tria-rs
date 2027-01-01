//! Directional CSM static-caster tuple requests; logical work, not timing or RSS.
use super::CpuCsm;
use crate::{CsmSettings, Draw, Frame, Material, SoftwareFramebuffer};
use std::sync::{
    Arc, Mutex,
    atomic::{AtomicBool, Ordering},
};
use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_scene::{Node, NodeId, Scene};

const N: usize = 32768;
const SIZE: u32 = 128;
const WORKERS: [usize; 3] = [1, 4, 16];

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
struct Work {
    buffers: usize,
    tuples: usize,
    capacity: usize,
    prepared: usize,
    positions: usize,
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
pub(super) fn prepared(draw: &Draw, positions: usize) {
    update(draw, |w| {
        w.prepared += 1;
        w.positions += positions;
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
        TRACE.lock().unwrap().take().unwrap().work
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

// One physical plane plus a dense indexed degenerate tail. This deliberately
// exercises every authored vertex position while guaranteeing the compact
// plane is an exact independent image/map control, not another dense render.
fn caster_mesh(dense: bool, pose: &str) -> MeshData {
    let plane = MeshData::plane(0.34, 0.34).unwrap();
    let mut vertices = plane.vertices().to_vec();
    let mut indices = plane.indices().to_vec();
    if dense {
        while vertices.len() < N {
            let index = vertices.len() as u32;
            vertices.push(vertices[vertices.len() % 4]);
            indices.extend([index; 3]);
        }
    }
    if pose == "translated" {
        for vertex in &mut vertices {
            vertex.position += Vec3::X * 0.75;
        }
    }
    let count = vertices.len();
    let mut mesh = MeshData::from_vertices(vertices, indices)
        .unwrap()
        .with_colors(vec![[1.0, 1.0, 1.0, 0.5]; count])
        .unwrap();
    if pose == "active" {
        mesh = mesh
            .with_morph_targets(vec![MorphTarget {
                position_deltas: vec![[0.75, 0.0, 0.0]; count],
                ..Default::default()
            }])
            .unwrap();
    }
    mesh
}
fn draw(mesh: MeshData, material: Material, z: f32) -> Draw {
    Draw::new(
        Scene::new()
            .add_root(Node::new("R111 CSM rest stream"))
            .unwrap(),
        Arc::new(mesh),
        Arc::new(material),
        Mat4::from_translation(Vec3::Z * z),
    )
    .unwrap()
}
fn frame(dense: bool, pose: &str, perspective: bool, shadow_only: bool) -> Frame {
    // Exact established directional receiver/caster scene in r24, with fixed
    // receiver bounds. Perspective has a genuine separate camera and 2 splits.
    let mut f = if perspective {
        Frame::new_with_camera(
            Mat4::IDENTITY,
            Mat4::perspective_rh_zo(1.0, 1.0, 0.5, 8.0).unwrap(),
            Vec3::ZERO,
        )
    } else {
        Frame::new(Mat4::IDENTITY, -Vec3::Z * 3.0)
    };
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.sun.direction = Vec3::new(1.0, 0.0, if perspective { 1.0 } else { -1.0 })
        .try_normalize()
        .unwrap();
    f.sun.color = [5.0; 3];
    f.ambient = [0.06; 3];
    f.csm = Some(CsmSettings {
        resolution: 256,
        cascade_count: if perspective { 2 } else { 1 },
        max_distance: 8.0,
        ..Default::default()
    });
    f.draws.push(draw(
        MeshData::plane(2.0, 2.0).unwrap(),
        Material::default(),
        if perspective { -3.0 } else { 0.75 },
    ));
    let mut caster = draw(
        caster_mesh(dense, pose),
        Material {
            unlit: true,
            alpha_cutoff: Some(0.5),
            double_sided: true,
            ..Default::default()
        },
        if perspective { -2.5 } else { 0.25 },
    );
    if pose == "dormant" {
        caster = caster.with_morph_weights(vec![-0.0]);
    }
    if pose == "active" {
        caster = caster.with_morph_weights(vec![1.0]);
    }
    if shadow_only {
        f.shadow_casters.push(caster);
    } else {
        f.draws.push(caster);
    }
    f.validate().unwrap();
    f
}
fn target(f: &Frame, shadow_only: bool) -> &Draw {
    if shadow_only {
        &f.shadow_casters[0]
    } else {
        &f.draws[1]
    }
}
fn bytes(values: &[f32]) -> Vec<u8> {
    values.iter().flat_map(|v| v.to_le_bytes()).collect()
}
struct Output {
    maps: Vec<u8>,
    rgba: Vec<u8>,
    depth: Vec<u8>,
}
fn render(f: &Frame, workers: usize, shadow_only: bool) -> (Output, Work) {
    let capture = Capture::start(target(f, shadow_only));
    let map = CpuCsm::build(f, f.csm.unwrap(), f.sun.direction, workers);
    let work = capture.finish();
    assert_eq!(map.cascades.len(), f.csm.unwrap().cascade_count);
    assert!(
        map.cascades
            .iter()
            .any(|c| c.depth.iter().any(|&d| d < 1.0))
    );
    assert!(
        map.cascades
            .iter()
            .all(|c| c.depth.iter().all(|d| (0.0..=1.0).contains(d)))
    );
    let maps = map.cascades.iter().flat_map(|c| bytes(&c.depth)).collect();
    let mut im = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    im.render_with_workers(f, workers).unwrap();
    assert!(im.depth().iter().any(|&z| z < 1.0));
    (
        Output {
            maps,
            rgba: im.rgba8().to_vec(),
            depth: bytes(im.depth()),
        },
        work,
    )
}
fn equal(a: &Output, b: &Output) {
    assert_eq!(a.maps, b.maps, "all actual directional cascade depth words");
    assert_eq!(a.rgba, b.rgba, "all actual output RGBA bytes");
    assert_eq!(a.depth, b.depth, "all actual image depth words");
}
fn raw(case: &str, workers: usize, out: &Output) {
    if let Some(dir) = std::env::var_os("TRIA_R111_CSM_REST_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        for (suffix, bytes) in [
            ("maps", &out.maps),
            ("rgba", &out.rgba),
            ("depth", &out.depth),
        ] {
            let path = dir.join(format!("{case}-w{workers}.{suffix}"));
            assert!(!path.exists());
            std::fs::write(path, bytes).unwrap();
        }
    }
}
fn row(case: &str, workers: usize, work: Work, count: usize) {
    assert_eq!(work.prepared, 1);
    assert_eq!(work.positions, count);
    println!(
        "R111_CSM_REST case={case} workers={workers} buffers={} tuples={} capacity={} prepared={} positions={}",
        work.buffers, work.tuples, work.capacity, work.prepared, work.positions
    );
}
fn legacy(work: Work, count: usize) {
    assert_eq!(work.buffers, 1);
    assert_eq!(work.tuples, count);
    assert_eq!(work.capacity, count);
}
#[test]
fn dense_directional_rest_casters_do_not_allocate_deformation_tuples() {
    let serial = SERIAL.lock().unwrap();
    let mut works = Vec::new();
    for (mode, perspective, shadow_only) in [
        ("ortho-main", false, false),
        ("ortho-shadow", false, true),
        ("perspective-main", true, false),
        ("perspective-shadow", true, true),
    ] {
        let compact = frame(false, "rest", perspective, shadow_only);
        let dense = frame(true, "rest", perspective, shadow_only);
        for workers in WORKERS {
            let (expected, _) = render(&compact, workers, shadow_only);
            let (actual, work) = render(&dense, workers, shadow_only);
            equal(&actual, &expected);
            if !perspective {
                // Independent known r24 directional receiver pixels.
                let red = |x: usize, y: usize| actual.rgba[(y * SIZE as usize + x) * 4];
                assert!(red(96, 64) > red(32, 64).saturating_add(30));
            }
            raw(&format!("{mode}-compact"), workers, &expected);
            raw(&format!("{mode}-dense"), workers, &actual);
            row(mode, workers, work, N);
            works.push(work);
        }
    }
    println!("R111_CSM_REST_COMPLETE targets=12");
    drop(serial);
    assert!(
        works
            .iter()
            .all(|w| w.buffers == 0 && w.tuples == 0 && w.capacity == 0),
        "R111_CSM_REST_TARGET: certified directional static caster requested redundant full deformation tuples"
    );
}
#[test]
fn directional_dormant_and_active_casters_preserve_legacy_and_shadow_controls() {
    let _serial = SERIAL.lock().unwrap();
    for workers in WORKERS {
        let (rest, _) = render(&frame(false, "rest", false, true), workers, true);
        let (dormant, work) = render(&frame(false, "dormant", false, true), workers, true);
        equal(&rest, &dormant);
        row("dormant", workers, work, 4);
        legacy(work, 4);
        raw("healthy-rest", workers, &rest);
        raw("dormant", workers, &dormant);
        let (active, work) = render(&frame(false, "active", false, true), workers, true);
        let (translated, _) = render(&frame(false, "translated", false, true), workers, true);
        equal(&active, &translated);
        assert_ne!(active.maps, rest.maps);
        assert_ne!(active.rgba, rest.rgba);
        assert_eq!(active.depth, rest.depth);
        row("active", workers, work, 4);
        legacy(work, 4);
        raw("active", workers, &active);
        raw("translated", workers, &translated);
    }
}

#[test]
fn directional_excluded_casters_do_not_request_positions_or_tuples() {
    let _serial = SERIAL.lock().unwrap();
    for workers in WORKERS {
        let mut reference = frame(false, "rest", false, true);
        reference.shadow_casters[0].shadows.cast = false;
        let (expected, work) = render(&reference, workers, true);
        assert_eq!(work, Work::default());
        raw("excluded-noncasting", workers, &expected);
        for case in ["blend", "fully-masked", "empty", "line"] {
            let mut f = frame(false, "rest", false, true);
            let target = &mut f.shadow_casters[0];
            match case {
                "blend" => {
                    let mut m = (*target.material).clone();
                    m.alpha_cutoff = None;
                    m.blend = true;
                    target.material = Arc::new(m);
                }
                "fully-masked" => {
                    let mut m = (*target.material).clone();
                    m.alpha_cutoff = Some(1.25);
                    target.material = Arc::new(m);
                }
                "empty" => {
                    target.mesh = Arc::new(
                        MeshData::from_vertices(target.mesh.vertices().to_vec(), vec![]).unwrap(),
                    );
                }
                "line" => {
                    target.mesh = Arc::new(
                        MeshData::from_lines(target.mesh.vertices().to_vec(), vec![0, 1]).unwrap(),
                    );
                }
                _ => unreachable!(),
            }
            f.validate().unwrap();
            let (actual, work) = render(&f, workers, true);
            equal(&actual, &expected);
            assert_eq!(work, Work::default());
            raw(&format!("excluded-{case}"), workers, &actual);
        }
        println!("R111_CSM_EXCLUDED workers={workers} cases=5 buffers=0 tuples=0 positions=0");
    }
}
