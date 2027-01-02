//! Logical temporary storage for the native one-off raw point picker; no timing or RSS claim.
use crate::{Draw, Frame, FrameError, Material, RawPointPixelPick};
use std::cell::RefCell;
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget, Vertex};
use tria_math::{Mat4, Vec3};
use tria_scene::{Node, NodeId, Scene};

const SIZE: [u32; 2] = [128, 256];
const N: usize = 32768;
const FULL: usize = 88;
const COMPACT: usize = 28;
const TUPLE: usize = 40;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
struct Work {
    tuple_buffers: usize,
    tuples: usize,
    tuple_capacity: usize,
    projection_buffers: usize,
    projected: usize,
    projection_capacity: usize,
    projection_stride: usize,
}

struct Entry {
    node: NodeId,
    mesh: usize,
    work: Work,
}

thread_local! {
    static TRACE: RefCell<Option<Entry>> = const { RefCell::new(None) };
}

fn record(draw: &Draw, update: impl FnOnce(&mut Work)) {
    TRACE.with(|trace| {
        if let Some(entry) = trace.borrow_mut().as_mut()
            && entry.node == draw.node
            && entry.mesh == Arc::as_ptr(&draw.mesh) as usize
        {
            update(&mut entry.work);
        }
    });
}

pub(super) fn temporary(draw: &Draw, len: usize, capacity: usize) {
    record(draw, |w| {
        w.tuple_buffers += 1;
        w.tuples += len;
        w.tuple_capacity += capacity;
    });
}

pub(super) fn projection(draw: &Draw, len: usize, capacity: usize, stride: usize) {
    record(draw, |w| {
        w.projection_buffers += 1;
        w.projected += len;
        w.projection_capacity += capacity;
        w.projection_stride += stride;
    });
}

struct Capture;
impl Capture {
    fn start(draw: &Draw) -> Self {
        TRACE.with(|t| {
            assert!(t.borrow().is_none());
            *t.borrow_mut() = Some(Entry {
                node: draw.node,
                mesh: Arc::as_ptr(&draw.mesh) as usize,
                work: Work::default(),
            });
        });
        Self
    }

    fn finish(self) -> Work {
        TRACE.with(|t| t.borrow_mut().take().unwrap().work)
    }
}
impl Drop for Capture {
    fn drop(&mut self) {
        TRACE.with(|t| {
            let _ = t.borrow_mut().take();
        });
    }
}

fn vertex(x: f32, y: f32, z: f32, uv: [f32; 2]) -> Vertex {
    Vertex {
        position: Vec3::new(x, y, z),
        normal: Vec3::Z,
        uv,
    }
}

fn pixel(x: u32, y: u32, z: f32, uv: [f32; 2]) -> Vertex {
    vertex(
        2.0 * (x as f32 + 0.5) / SIZE[0] as f32 - 1.0,
        1.0 - 2.0 * (y as f32 + 0.5) / SIZE[1] as f32,
        z,
        uv,
    )
}

fn draw(mesh: MeshData, model: Mat4) -> Draw {
    let node = Scene::new()
        .add_root(Node::new("R114 native point query"))
        .unwrap();
    Draw::new(node, Arc::new(mesh), Arc::new(Material::default()), model).unwrap()
}

fn frame(draw: Draw) -> Frame {
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z);
    f.draws.push(draw);
    f.validate().unwrap();
    f
}

fn dense() -> Frame {
    let mut vertices: Vec<_> = (0..SIZE[1])
        .flat_map(|y| (0..SIZE[0]).map(move |x| pixel(x, y, 0.5, [0.5, 0.25])))
        .collect();
    assert_eq!(vertices.len(), N);
    vertices.extend([
        pixel(0, 0, 0.5, [-0.0, 1.0]),
        pixel(1, 0, 0.25, [1.0, 0.0]),
        vertex(1.0, 0.0, 0.25, [0.0, 0.0]),
        vertex(0.0, -1.0, 0.25, [0.0, 0.0]),
        pixel(2, 0, 1.0, [0.0, 0.0]),
        pixel(2, 0, -0.25, [0.0, 0.0]),
        pixel(3, 0, 0.0, [0.0, 0.0]), // unused, would otherwise win at this pixel
    ]);
    let mut indices: Vec<u32> = (0..N as u32).collect();
    indices.insert(0, N as u32);
    indices.extend((N as u32)..(N as u32 + 6));
    frame(draw(
        MeshData::from_points(vertices, indices).unwrap(),
        Mat4::IDENTITY,
    ))
}

fn hit(f: &Frame, p: [u32; 2], case: &str, expected: Option<(usize, u32, Vertex)>) -> Work {
    let capture = Capture::start(&f.draws[0]);
    let value = f.pick_raw_point_pixel(p, SIZE).unwrap();
    let w = capture.finish();
    let bits = |v: Vec3| [v.x.to_bits(), v.y.to_bits(), v.z.to_bits()];
    let expected = expected.map(|(occurrence, vertex, v)| RawPointPixelPick {
        node: f.draws[0].node,
        draw: 0,
        occurrence,
        vertex,
        position: v.position,
        depth: v.position.z,
        uv: v.uv,
    });
    match (value, expected) {
        (Some(a), Some(b)) => {
            assert_eq!(a.node, b.node);
            assert_eq!(
                (a.draw, a.occurrence, a.vertex),
                (b.draw, b.occurrence, b.vertex)
            );
            assert_eq!(bits(a.position), bits(b.position));
            assert_eq!(a.depth.to_bits(), b.depth.to_bits());
            assert_eq!(a.uv.map(f32::to_bits), b.uv.map(f32::to_bits));
            let [x, y, z] = bits(a.position);
            let [u, v] = a.uv.map(f32::to_bits);
            println!(
                "R114_PICK_HIT case={case} draw={} occurrence={} vertex={} world={x:08x},{y:08x},{z:08x} depth={:08x} uv={u:08x},{v:08x}",
                a.draw,
                a.occurrence,
                a.vertex,
                a.depth.to_bits()
            );
        }
        (None, None) => println!("R114_PICK_MISS case={case}"),
        _ => panic!("R114 unexpected hit or miss: {case}"),
    }
    println!(
        "R114_PICK_WORK case={case} tuple_buffers={} tuples={} tuple_capacity={} projection_buffers={} projected={} projection_capacity={} projection_stride={}",
        w.tuple_buffers,
        w.tuples,
        w.tuple_capacity,
        w.projection_buffers,
        w.projected,
        w.projection_capacity,
        w.projection_stride
    );
    w
}

fn legacy(w: Work, n: usize) {
    assert_eq!(
        w,
        Work {
            tuple_buffers: 1,
            tuples: n,
            tuple_capacity: n,
            projection_buffers: 1,
            projected: n,
            projection_capacity: n,
            projection_stride: FULL
        }
    );
}

#[test]
fn r114_raw_point_picker_legacy_and_validation_controls() {
    // Current represented layouts on each native profile.
    assert_eq!(std::mem::size_of::<(Vec3, Vec3, [f32; 4])>(), TUPLE);
    assert_eq!(std::mem::size_of::<super::Corner>(), FULL);
    assert_eq!(std::mem::size_of::<(Vec3, [f32; 4])>(), COMPACT);
    let base = pixel(2, 3, 0.5, [-0.0, 1.0]);
    let dormant = frame(
        draw(
            MeshData::from_points(vec![base], vec![0]).unwrap(),
            Mat4::IDENTITY,
        )
        .with_morph_weights(vec![-0.0]),
    );
    legacy(hit(&dormant, [2, 3], "dormant-hit", Some((0, 0, base))), 1);
    legacy(hit(&dormant, [3, 3], "dormant-miss", None), 1);
    let mesh = MeshData::from_points(vec![base], vec![0])
        .unwrap()
        .with_morph_targets(vec![MorphTarget {
            position_deltas: vec![[2.0 / SIZE[0] as f32, 0.0, 0.0]],
            ..Default::default()
        }])
        .unwrap();
    let posed = frame(draw(mesh, Mat4::IDENTITY).with_morph_weights(vec![1.0]));
    legacy(
        hit(
            &posed,
            [3, 3],
            "posed-hit",
            Some((0, 0, pixel(3, 3, 0.5, [-0.0, 1.0]))),
        ),
        1,
    );
    legacy(hit(&posed, [2, 3], "posed-miss", None), 1);
    let mut tied = dormant.clone();
    tied.draws.push(draw(
        MeshData::from_points(vec![pixel(2, 3, 0.5, [0.0, 0.0])], vec![0]).unwrap(),
        Mat4::IDENTITY,
    ));
    legacy(hit(&tied, [2, 3], "draw-tie", Some((0, 0, base))), 1);
    let mut styled = draw(
        MeshData::from_points(vec![base], vec![0]).unwrap(),
        Mat4::IDENTITY,
    );
    styled.material = Arc::new(Material {
        point: Some(crate::PointStyle::default()),
        ..Default::default()
    });
    assert_eq!(hit(&frame(styled), [2, 3], "styled", None), Work::default());
    let hidden = frame(
        draw(
            MeshData::from_points(vec![base], vec![0]).unwrap(),
            Mat4::IDENTITY,
        )
        .with_layer_mask(0),
    );
    assert_eq!(hit(&hidden, [2, 3], "hidden", None), Work::default());
    assert_eq!(
        hit(&dormant, [SIZE[0], 3], "outside", None),
        Work::default()
    );
    assert!(matches!(
        dormant.pick_raw_point_pixel([0, 0], [0, 1]),
        Err(FrameError::Size)
    ));
    println!("R114_PICK_CONTROL invalid_size=Size");
    // The unused vertex is finite authored input but its world transform overflows.
    // The legacy query checks every source vertex, not only indexed occurrences.
    let invalid = frame(draw(
        MeshData::from_points(
            vec![
                vertex(0.0, 0.0, 0.5, [0.0, 0.0]),
                vertex(f32::MAX, 0.0, 0.5, [0.0, 0.0]),
            ],
            vec![0],
        )
        .unwrap(),
        Mat4::from_scale(Vec3::new(2.0, 1.0, 1.0)),
    ));
    assert!(
        matches!(invalid.pick_raw_point_pixel([64,128],SIZE),Err(FrameError::Transform(node)) if node==invalid.draws[0].node)
    );
    println!("R114_PICK_CONTROL unindexed_transform=Transform");
}

#[test]
fn r114_static_raw_point_picker_uses_compact_projection() {
    let f = dense();
    let works = [
        hit(
            &f,
            [0, 0],
            "tie",
            Some((0, N as u32, pixel(0, 0, 0.5, [-0.0, 1.0]))),
        ),
        hit(
            &f,
            [1, 0],
            "nearest",
            Some((N + 2, N as u32 + 1, pixel(1, 0, 0.25, [1.0, 0.0]))),
        ),
        hit(
            &f,
            [2, 0],
            "clip",
            Some((3, 2, pixel(2, 0, 0.5, [0.5, 0.25]))),
        ),
        hit(
            &f,
            [3, 0],
            "unused",
            Some((4, 3, pixel(3, 0, 0.5, [0.5, 0.25]))),
        ),
        hit(
            &f,
            [127, 255],
            "edge",
            Some((N, N as u32 - 1, pixel(127, 255, 0.5, [0.5, 0.25]))),
        ),
    ];
    // Assert all literal hit fields before the intentional allocation red.
    println!("R114_PICK_COMPLETE cases=5 vertices={}", N + 7);
    assert!(
        works.iter().all(|w| *w
            == (Work {
                tuple_buffers: 0,
                tuples: 0,
                tuple_capacity: 0,
                projection_buffers: 1,
                projected: N + 7,
                projection_capacity: N + 7,
                projection_stride: COMPACT
            })),
        "R114_PICK_TARGET: dense static raw point query requested redundant storage"
    );
}
