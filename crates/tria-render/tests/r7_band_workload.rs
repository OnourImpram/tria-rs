//! R7 CPU raster-band baseline; opt-in timing, no timing assertions.
use std::{
    hint::black_box,
    sync::Arc,
    time::{Duration, Instant},
};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, SoftwareFramebuffer};
use tria_scene::{Node, Scene};
const SIZE: [u32; 2] = [512, 512];
const SAMPLES: usize = 5;
fn grid(n: u32, extent: f32, z_slope: f32) -> MeshData {
    let vertices = (0..=n)
        .flat_map(|j| {
            (0..=n).map(move |i| {
                let x = (i as f32 / n as f32 * 2. - 1.) * extent;
                let y = (j as f32 / n as f32 * 2. - 1.) * extent;
                Vertex {
                    position: Vec3::new(x, y, 0.5 + z_slope * x),
                    normal: Vec3::Z,
                    uv: [i as f32 / n as f32, j as f32 / n as f32],
                }
            })
        })
        .collect();
    let indices = (0..n)
        .flat_map(|j| {
            (0..n).flat_map(move |i| {
                let a = j * (n + 1) + i;
                [a, a + 1, a + n + 2, a, a + n + 2, a + n + 1]
            })
        })
        .collect();
    MeshData::from_vertices(vertices, indices).unwrap()
}
fn create_mesh(f: &mut Frame, s: &mut Scene, mesh: Arc<MeshData>, m: Arc<Material>, model: Mat4) {
    f.draws
        .push(Draw::new(s.add_root(Node::new("surface")).unwrap(), mesh, m, model).unwrap());
}
fn base() -> (Frame, Scene, Arc<Material>) {
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.);
    f.clear = [0.02, 0.04, 0.08, 1.];
    (
        f,
        Scene::new(),
        Arc::new(Material {
            unlit: true,
            base_color: [0.25, 0.64, 0.85, 1.],
            ..Default::default()
        }),
    )
}
fn dense() -> Frame {
    let (mut f, mut s, m) = base();
    create_mesh(
        &mut f,
        &mut s,
        Arc::new(grid(256, 1., 0.)),
        m,
        Mat4::IDENTITY,
    );
    f
}
fn clipped() -> Frame {
    let (mut f, mut s, m) = base();
    // Frustum cuts all four sides, and both Z clipping planes.
    create_mesh(
        &mut f,
        &mut s,
        Arc::new(grid(256, 1.4, 0.75)),
        m,
        Mat4::IDENTITY,
    );
    f
}
fn sparse() -> Frame {
    let (mut f, mut s, m) = base();
    let mesh = Arc::new(grid(8, 0.095, 0.));
    for y in 0..8 {
        for x in 0..8 {
            let at = Vec3::new((x as f32 - 3.5) * 0.25, (y as f32 - 3.5) * 0.25, 0.);
            create_mesh(
                &mut f,
                &mut s,
                mesh.clone(),
                m.clone(),
                Mat4::from_translation(at),
            );
        }
    }
    f
}
fn light_quad() -> Frame {
    let (mut f, mut s, m) = base();
    create_mesh(&mut f, &mut s, Arc::new(grid(1, 1., 0.)), m, Mat4::IDENTITY);
    f
}
fn hash(image: &SoftwareFramebuffer) -> (usize, u64, u64) {
    let mut a = 0xcbf29ce484222325u64;
    let mut b = a;
    for &x in image.rgba8() {
        a = (a ^ u64::from(x)).wrapping_mul(0x100000001b3);
    }
    let mut coverage = 0;
    for &d in image.depth() {
        coverage += usize::from(d < 1.);
        b = (b ^ u64::from(d.to_bits())).wrapping_mul(0x100000001b3);
    }
    (coverage, a, b)
}
// Exact candidate-scan count derived from the R6 ScreenMesh::rows and
// bands::band_rows predicates, for these static triangle-only affine fixtures.
// It counts input triangle visits before per-triangle clipping/snap attempts;
// it is not a profiler estimate or a hardware counter.
fn baseline_visits(f: &Frame, workers: usize) -> usize {
    let h = SIZE[1] as usize;
    let step = if workers <= 1 {
        h
    } else {
        h.div_ceil(workers * 4).max(8)
    };
    f.draws
        .iter()
        .map(|d| {
            let mut lo = f32::INFINITY;
            let mut hi = f32::NEG_INFINITY;
            for v in d.mesh.vertices() {
                let w = d.model.transform_point(v.position).unwrap();
                let y = f.unjittered_view_projection().transform_point(w).unwrap().y;
                lo = lo.min(y);
                hi = hi.max(y);
            }
            let row = |y: f32| (0.5 - y * 0.5) * h as f32;
            let start = (row(hi) - 2.).max(0.) as usize;
            let end = (row(lo) + 2.).max(0.) as usize;
            let count = (0..h)
                .step_by(step)
                .filter(|&top| start < (top + step).min(h) && end > top)
                .count();
            count * d.mesh.triangle_count()
        })
        .sum()
}
fn measure(name: &str, f: Frame) {
    let tris: usize = f.draws.iter().map(|d| d.mesh.triangle_count()).sum();
    let mut image = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    image.render_with_workers(&f, 1).unwrap();
    let expected = hash(&image);
    println!(
        "{name}: draws={} triangles={tris} coverage={} rgba={:016x} depth={:016x}",
        f.draws.len(),
        expected.0,
        expected.1,
        expected.2
    );
    let ms = |v: Duration| v.as_secs_f64() * 1e3;
    let only_workers = std::env::var("TRIA_R7_WORKERS")
        .ok()
        .and_then(|s| s.parse().ok());
    for workers in [1, 2, 4, 8] {
        if only_workers.is_some_and(|n: usize| n != workers) {
            continue;
        }
        let mut msamples = Vec::new();
        image.render_with_workers(&f, workers).unwrap();
        assert_eq!(hash(&image), expected);
        // Rotate workers between workloads in repeat invocations; each
        // worker count has five samples after its own warm-up.
        for _ in 0..SAMPLES {
            let t = Instant::now();
            image.render_with_workers(black_box(&f), workers).unwrap();
            msamples.push(t.elapsed());
            black_box(image.pixels());
            assert_eq!(hash(&image), expected);
        }
        let raw: Vec<_> = msamples.iter().map(|&x| ms(x)).collect();
        msamples.sort();
        println!(
            "{name} workers={workers} baseline_triangle_visits={} median={:.3}ms range={:.3}..{:.3}ms raw={raw:?}",
            baseline_visits(&f, workers),
            ms(msamples[SAMPLES / 2]),
            ms(msamples[0]),
            ms(msamples[SAMPLES - 1])
        );
    }
}
#[test]
#[ignore = "explicit native release timing probe"]
fn band_raster_workload() {
    let filter = std::env::var("TRIA_R7_WORKLOAD").ok();
    type Workload = (&'static str, fn() -> Frame);
    let cases: [Workload; 4] = [
        ("dense", dense),
        ("clipped", clipped),
        ("sparse", sparse),
        ("light_quad", light_quad),
    ];
    for (name, fixture) in cases {
        if filter.as_ref().is_none_or(|f| f == name) {
            measure(name, fixture());
        }
    }
}
