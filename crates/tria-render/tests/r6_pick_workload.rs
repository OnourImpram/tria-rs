//! R6 reproducible native release-mode one-off versus prepared viewport-query workload.
//! Deliberately opt-in; no timing assertion on uncontrolled CI hardware.
use std::{
    hint::black_box,
    sync::Arc,
    time::{Duration, Instant},
};
use tria_camera::PerspectiveCamera;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    Draw, Frame, FramePixelPicker, LineStyle, Material, PickPrimitive, PixelPick, PointStyle,
    SizeUnit,
};
use tria_scene::{Node, Scene};

const SIZE: [u32; 2] = [1024, 768];
const QUERIES: usize = 64;
const BATCHES: usize = 5;

fn add(f: &mut Frame, s: &mut Scene, mesh: Arc<MeshData>, material: Arc<Material>, position: Vec3) {
    let n = s.add_root(Node::new("fixture")).unwrap();
    f.draws
        .push(Draw::new(n, mesh, material, Mat4::from_translation(position)).unwrap());
}
fn camera(eye: Vec3) -> Frame {
    let c = PerspectiveCamera::new(
        eye,
        Vec3::ZERO,
        Vec3::Y,
        1.,
        SIZE[0] as f32 / SIZE[1] as f32,
        0.1,
        100.,
    )
    .unwrap();
    Frame::new_with_camera(
        c.view_matrix().unwrap(),
        c.projection_matrix().unwrap(),
        eye,
    )
}
fn dense() -> Frame {
    let mut f = camera(Vec3::Z * 7.);
    let mut s = Scene::new();
    add(
        &mut f,
        &mut s,
        Arc::new(MeshData::uv_sphere(2.3, 256, 128).unwrap()),
        Arc::new(Material::default()),
        Vec3::ZERO,
    );
    f
}
fn instances() -> Frame {
    let mut f = camera(Vec3::Z * 15.);
    let mut s = Scene::new();
    let mesh = Arc::new(MeshData::uv_sphere(0.7, 32, 16).unwrap());
    let material = Arc::new(Material::default());
    for y in 0..8 {
        for x in 0..8 {
            add(
                &mut f,
                &mut s,
                mesh.clone(),
                material.clone(),
                Vec3::new((x as f32 - 3.5) * 1.6, (y as f32 - 3.5) * 1.6, 0.),
            );
        }
    }
    f
}
fn mixed() -> Frame {
    let mut f = instances();
    let mut s = Scene::new();
    let v = |x, y, z| Vertex {
        position: Vec3::new(x, y, z),
        normal: Vec3::Z,
        uv: [x, y],
    };
    let stroke =
        Arc::new(MeshData::from_lines(vec![v(-5., 0., 0.), v(5., 0., 0.)], vec![0, 1]).unwrap());
    let lm = Arc::new(Material {
        line: Some(LineStyle {
            width: 5.,
            dash: 0.3,
            gap: 0.2,
            ..Default::default()
        }),
        ..Default::default()
    });
    let dot = Arc::new(MeshData::from_points(vec![v(0., 0., 0.)], vec![0]).unwrap());
    let pm = Arc::new(Material {
        point: Some(PointStyle {
            size: [24., 16.],
            units: SizeUnit::Pixels,
            rotation: 0.2,
            ..Default::default()
        }),
        ..Default::default()
    });
    for i in 0..16 {
        let y = (i as f32 - 7.5) * 0.7;
        add(
            &mut f,
            &mut s,
            stroke.clone(),
            lm.clone(),
            Vec3::new(0., y, 1.),
        );
        for j in 0..8 {
            add(
                &mut f,
                &mut s,
                dot.clone(),
                pm.clone(),
                Vec3::new((j as f32 - 3.5) * 1.2, y, 1.),
            );
        }
    }
    f
}
fn points() -> [[u32; 2]; QUERIES] {
    // Distributed over the viewport (including misses) plus fixed center.
    let mut state = 0x6D07_2235_u32;
    let mut next = || {
        state ^= state << 13;
        state ^= state >> 17;
        state ^= state << 5;
        state
    };
    std::array::from_fn(|i| {
        if i == 0 {
            [512, 384]
        } else {
            [
                SIZE[0] / 8 + next() % (SIZE[0] * 3 / 4),
                SIZE[1] / 8 + next() % (SIZE[1] * 3 / 4),
            ]
        }
    })
}
fn mix(hash: &mut u64, k: u64) {
    *hash = (*hash ^ k).wrapping_mul(0x100000001b3);
}
fn query(pts: &[[u32; 2]], pick: impl Fn([u32; 2]) -> Option<PixelPick>) -> (usize, u64) {
    let mut hits = 0;
    let mut hash = 0xcbf29ce484222325u64;
    for &p in pts {
        let result = pick(black_box(p));
        if let Some(h) = black_box(result) {
            hits += 1;
            mix(&mut hash, (h.draw + 1) as u64);
            let (kind, id) = match h.primitive {
                PickPrimitive::Triangle(i) => (0, i),
                PickPrimitive::FlatTriangle(i) => (1, i),
            };
            mix(&mut hash, kind);
            mix(&mut hash, id as u64);
            for x in [
                h.depth,
                h.position.x,
                h.position.y,
                h.position.z,
                h.uv[0],
                h.uv[1],
            ] {
                mix(&mut hash, u64::from(x.to_bits()));
            }
        } else {
            mix(&mut hash, 0);
        }
    }
    (hits, hash)
}
fn summarize(name: &str, f: Frame) {
    let pts = points();
    let input_tris: usize = f
        .draws
        .iter()
        .filter(|d| d.mesh.topology() == tria_geometry::Topology::TriangleList)
        .map(|d| d.mesh.indices().len() / 3)
        .sum();
    let vertices: usize = f.draws.iter().map(|d| d.mesh.vertices().len()).sum();
    let one_off = |p| black_box(&f).pick_pixel(p, SIZE).unwrap();
    let prepared_query =
        |picker: &FramePixelPicker<'_>| query(&pts, |p| black_box(picker).pick_pixel(p).unwrap());
    let oracle = query(&pts, one_off);
    let warm = black_box(&f).pixel_picker(SIZE).unwrap();
    assert_eq!(prepared_query(&warm), oracle);
    for &p in &pts {
        assert_eq!(warm.pick_pixel(p).unwrap(), one_off(p));
    }
    let stats = (
        warm.triangle_count(),
        warm.index_reference_count(),
        warm.fallback_triangle_count(),
    );
    assert!(stats.1 <= 16 * stats.0);
    drop(warm);
    let mut batches = Vec::new();
    let mut each = Vec::new();
    let mut builds = Vec::new();
    let mut prepared_batches = Vec::new();
    let mut prepared_each = Vec::new();
    for _ in 0..BATCHES {
        let start = Instant::now();
        let actual = query(&pts, one_off);
        batches.push(start.elapsed());
        assert_eq!(actual, oracle);
        for &p in &pts {
            let start = Instant::now();
            black_box(black_box(&f).pick_pixel(black_box(p), SIZE).unwrap());
            each.push(start.elapsed());
        }
        let start = Instant::now();
        let picker = black_box(&f).pixel_picker(SIZE).unwrap();
        builds.push(start.elapsed());
        assert_eq!(prepared_query(&picker), oracle);
        prepared_batches.push(start.elapsed());
        for &p in &pts {
            let start = Instant::now();
            black_box(black_box(&picker).pick_pixel(black_box(p)).unwrap());
            prepared_each.push(start.elapsed());
        }
    }
    batches.sort();
    each.sort();
    builds.sort();
    prepared_batches.sort();
    prepared_each.sort();
    let ms = |t: Duration| t.as_secs_f64() * 1000.;
    println!(
        "{name}: draws={} instanced_vertices={} input_triangles={} hits={}/{} digest={:016x} 64-query median={:.3}ms range={:.3}..{:.3}ms query median={:.3}ms p95={:.3}ms",
        f.draws.len(),
        vertices,
        input_tris,
        oracle.0,
        QUERIES,
        oracle.1,
        ms(batches[BATCHES / 2]),
        ms(batches[0]),
        ms(batches[BATCHES - 1]),
        ms(each[each.len() / 2]),
        ms(each[each.len() * 95 / 100])
    );
    println!(
        "{name} prepared: clipped_triangles={} index_refs={} fallback={} build median={:.3}ms build+64 median={:.3}ms range={:.3}..{:.3}ms query median={:.6}ms p95={:.6}ms speedup={:.2}x",
        stats.0,
        stats.1,
        stats.2,
        ms(builds[BATCHES / 2]),
        ms(prepared_batches[BATCHES / 2]),
        ms(prepared_batches[0]),
        ms(prepared_batches[BATCHES - 1]),
        ms(prepared_each[prepared_each.len() / 2]),
        ms(prepared_each[prepared_each.len() * 95 / 100]),
        ms(batches[BATCHES / 2]) / ms(prepared_batches[BATCHES / 2])
    );
}
#[test]
#[ignore = "explicit non-CI timing probe"]
fn viewport_picking_workload() {
    summarize("dense", dense());
    summarize("instances", instances());
    summarize("mixed", mixed());
}
