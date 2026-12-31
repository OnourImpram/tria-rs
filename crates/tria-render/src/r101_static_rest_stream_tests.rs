//! R101 frozen actual ordinary-color preparation regression.
//! Counts are logical temporary Vec requests / actual tuples and successful
//! ScreenMesh corners, not allocator RSS, elapsed time or inferred admission.
use super::{Corner, ScreenMesh, VERTEX_BATCH};
use crate as render_api;
use crate::{
    ColorSpace, DirectionalLight, Draw, Frame, Material, ShadingModel, SkinPalette,
    SoftwareFramebuffer, Texture,
};
use std::sync::{
    Arc, Mutex,
    atomic::{AtomicBool, Ordering},
};
use tria_geometry::{MeshData, MorphTarget, Vertex};
use tria_math::{Mat4, Vec3};
use tria_scene::{NodeId, Scene};

#[allow(dead_code)]
#[path = "../tests/r98_static_frustum_support/dense.rs"]
mod dense;
#[allow(dead_code)]
#[path = "../tests/r98_static_frustum_support/mod.rs"]
mod historical;

const WORKERS: [usize; 4] = [0, 1, 4, 17];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const RGB: [[u8; 4]; 6] = [
    [255, 0, 0, 255],
    [0, 255, 0, 255],
    [0, 0, 255, 255],
    [255, 255, 0, 255],
    [255, 0, 255, 255],
    [0, 255, 255, 255],
];
const DENSE_VERTS: usize = 257 * 257;
const SHARED_VERTS: usize = 129 * 129;
const TUPLE_BYTES: usize = 40;

// A positive trace uses actual work in the old/new ordinary entry point. The
// observer is disabled for every unrelated test, and keys retain the live
// authored allocation plus node rather than relying on scheduling or NodeId
// alone. Worker preparation can run on any thread.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
struct Work {
    temp_buffers: usize,
    temp_tuples: usize,
    temp_capacity: usize,
    requested_tuples: usize,
    prepared_draws: usize,
    prepared_corners: usize,
    flat_prepared: usize,
}
#[derive(Debug)]
struct Entry {
    node: NodeId,
    mesh: usize,
    work: Work,
}
static TRACE: Mutex<Option<Vec<Entry>>> = Mutex::new(None);
static ACTIVE: AtomicBool = AtomicBool::new(false);

fn mesh_identity(draw: &Draw) -> usize {
    Arc::as_ptr(&draw.mesh) as usize
}
fn with_entry(draw: &Draw, update: impl FnOnce(&mut Work)) {
    if !ACTIVE.load(Ordering::Acquire) {
        return;
    }
    let identity = mesh_identity(draw);
    let mut trace = TRACE.lock().expect("R101 observation mutex");
    if let Some(entries) = trace.as_mut()
        && let Some(entry) = entries
            .iter_mut()
            .find(|entry| entry.node == draw.node && entry.mesh == identity)
    {
        update(&mut entry.work);
    }
}
pub(super) fn temporary(draw: &Draw, len: usize, capacity: usize, request: usize) {
    with_entry(draw, |work| {
        work.temp_buffers += 1;
        work.temp_tuples += len;
        work.temp_capacity += capacity;
        work.requested_tuples += request;
    });
}
pub(super) fn prepared(draw: &Draw, corners: usize, flat: bool) {
    with_entry(draw, |work| {
        work.prepared_draws += 1;
        work.prepared_corners += corners;
        work.flat_prepared += usize::from(flat);
    });
}
struct Capture {
    finished: bool,
}
impl Capture {
    fn start(frame: &Frame) -> Self {
        let entries = frame
            .draws
            .iter()
            .map(|draw| Entry {
                node: draw.node,
                mesh: mesh_identity(draw),
                work: Work::default(),
            })
            .collect();
        {
            let mut trace = TRACE.lock().expect("R101 capture mutex");
            assert!(trace.is_none());
            *trace = Some(entries);
        }
        ACTIVE.store(true, Ordering::Release);
        Self { finished: false }
    }
    fn finish(mut self) -> Vec<Entry> {
        ACTIVE.store(false, Ordering::Release);
        self.finished = true;
        TRACE.lock().expect("R101 capture mutex").take().unwrap()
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

fn target(size: [u32; 2]) -> SoftwareFramebuffer {
    SoftwareFramebuffer::new(size[0], size[1]).unwrap()
}
fn grid(n: u32) -> MeshData {
    // Exact represented fractional interior offsets avoid sample/edge
    // coincidence while keeping an exact axis-aligned outside boundary.
    assert!(n.is_power_of_two());
    let vertices = (0..=n)
        .flat_map(|y| {
            (0..=n).map(move |x| {
                let u = (x as f32 + if x > 0 && x < n { 0.25 } else { 0. }) / n as f32;
                let v = (y as f32 + if y > 0 && y < n { 0.375 } else { 0. }) / n as f32;
                Vertex {
                    position: Vec3::new(u - 0.5, v - 0.5, 0.),
                    normal: Vec3::Z,
                    uv: [u, v],
                }
            })
        })
        .collect::<Vec<_>>();
    let mut indices = Vec::with_capacity((n * n * 6) as usize);
    for y in 0..n {
        for x in 0..n {
            let a = y * (n + 1) + x;
            indices.extend([a, a + 1, a + n + 2, a, a + n + 2, a + n + 1]);
        }
    }
    MeshData::from_vertices(vertices, indices).unwrap()
}
fn quad() -> MeshData {
    MeshData::from_vertices(
        [
            [-0.5, -0.5, 0.],
            [0.5, -0.5, 0.],
            [0.5, 0.5, 0.],
            [-0.5, 0.5, 0.],
        ]
        .into_iter()
        .zip([[0., 0.], [1., 0.], [1., 1.], [0., 1.]])
        .map(|(position, uv)| Vertex {
            position: Vec3::from_array(position),
            normal: Vec3::Z,
            uv,
        })
        .collect(),
        vec![0, 1, 2, 0, 2, 3],
    )
    .unwrap()
}
fn color(index: usize) -> Arc<Material> {
    let [r, g, b, _] = RGB[index % RGB.len()];
    dense::material([
        f32::from(r) / 255.,
        f32::from(g) / 255.,
        f32::from(b) / 255.,
    ])
}
fn model(x: f32, y: f32, sx: f32, sy: f32) -> Mat4 {
    Mat4::from_translation(Vec3::new(x, y, 0.)) * Mat4::from_scale(Vec3::new(sx, sy, 1.))
}

fn dense_frame() -> Frame {
    let mut f = dense::camera(false);
    let mut scene = Scene::new();
    let mesh = Arc::new(grid(256));
    assert_eq!(mesh.vertices().len(), DENSE_VERTS);
    assert_eq!(mesh.triangle_count(), 131072);
    f.draws.push(dense::draw(
        &mut scene,
        &mesh,
        &color(0),
        model(0., 0., 2., 2.),
    ));
    f.validate().unwrap();
    f
}
fn shared_frame() -> Frame {
    let mut f = dense::camera(false);
    let mut scene = Scene::new();
    let mesh = Arc::new(grid(128));
    assert_eq!(mesh.vertices().len(), SHARED_VERTS);
    assert_eq!(mesh.triangle_count(), 32768);
    // Twelve placement/material occurrences sharing one unchanged geometry.
    // The first eight exceed the old 131072-vertex preparation batch cap;
    // the other four execute in a second batch, preserving order.
    for i in 0..12 {
        let x = (i % 4) as f32 * 0.5 - 0.75;
        let y = 0.75 - (i / 4) as f32 * 0.5;
        f.draws.push(dense::draw(
            &mut scene,
            &mesh,
            &color(i),
            model(x, y, 0.5, 0.5),
        ));
    }
    assert!(f.draws.iter().all(|d| Arc::ptr_eq(&d.mesh, &mesh)));
    assert_eq!(8 * SHARED_VERTS, 133128);
    assert!(7 * SHARED_VERTS < VERTEX_BATCH && 8 * SHARED_VERTS > VERTEX_BATCH);
    f.validate().unwrap();
    f
}
fn fallback_frame() -> Frame {
    let mut f = dense::camera(false);
    let mut scene = Scene::new();
    let base = Arc::new(quad().with_tangents(vec![[1., 0., 0., 1.]; 4]).unwrap());
    let morph = Arc::new(
        quad()
            .with_tangents(vec![[1., 0., 0., 1.]; 4])
            .unwrap()
            .with_morph_targets(vec![MorphTarget {
                position_deltas: vec![[0.25, 0., 0.]; 4],
                normal_deltas: vec![[0.25, 0., 0.]; 4],
                tangent_deltas: vec![[0.25, 0.25, 0.]; 4],
                ..Default::default()
            }])
            .unwrap(),
    );
    let skin = Arc::new(
        quad()
            .with_tangents(vec![[1., 0., 0., 1.]; 4])
            .unwrap()
            .with_skinning(vec![[0; 4]; 4], vec![[1., 0., 0., 0.]; 4])
            .unwrap(),
    );
    f.skin_palettes
        .push(SkinPalette::new(vec![Mat4::from_translation(
            Vec3::X * 0.25,
        )]));
    f.skin_palettes.push(SkinPalette::new(Vec::new()));
    for i in 0..6 {
        let x = (i % 3) as f32 * 0.5 - 0.5;
        let y = 0.25 - (i / 3) as f32 * 0.5;
        let mat = color(i);
        let mesh = match i {
            0 | 1 => &morph,
            2 => &base,
            _ => &skin,
        };
        let x = if i == 0 || i == 3 { x - 0.125 } else { x };
        let draw = dense::draw(&mut scene, mesh, &mat, model(x, y, 0.5, 0.5));
        f.draws.push(match i {
            0 => draw.with_morph_weights(vec![1.]),
            1 => draw.with_morph_weights(vec![-0.0]),
            2 => draw.with_morph_weights(vec![0.5]), // weights without a represented target
            3 => draw.with_skin(0),                  // actual palette and paired streams
            4 => draw, // paired streams dormant, not an admitted static source
            5 => draw.with_skin(1), // bound but empty palette
            _ => unreachable!(),
        });
    }
    assert_eq!(f.draws.len(), 6);
    f.validate().unwrap();
    f
}

fn textured_quad(tangents: bool) -> MeshData {
    let mut m = quad()
        .with_uv1(vec![[1., 0.], [0., 0.], [0., 1.], [1., 1.]])
        .unwrap()
        .with_colors(vec![
            [1., 0.5, 0.25, 1.],
            [0.25, 1., 0.5, 0.75],
            [0.5, 0.25, 1., 0.5],
            [0.75, 1., 0.25, 0.25],
        ])
        .unwrap();
    if tangents {
        m.set_tangents(Some(vec![
            [1., 0., -0.0, 1.],
            [1., 0., 0., -1.],
            [0.125, -0.0, 0., -0.0],
            [0., 1., 0., 0.],
        ]))
        .unwrap();
    }
    m
}
fn mixed_frame() -> Frame {
    let mut f = dense::camera(true);
    f.lights.directionals.push(DirectionalLight {
        direction: Vec3::Z,
        color: [1.; 3],
        intensity: core::f32::consts::PI,
    });
    let mut scene = Scene::new();
    let tex = Arc::new(
        Texture::new(
            2,
            2,
            vec![
                255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 255, 255, 255, 255,
            ],
        )
        .unwrap(),
    );
    let normal = Arc::new(
        Texture::new(
            2,
            2,
            vec![
                128, 128, 255, 255, 180, 128, 220, 255, 128, 180, 220, 255, 128, 128, 255, 255,
            ],
        )
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_secondary_uv(true),
    );
    let tangent_mesh = Arc::new(textured_quad(true));
    let no_tangent_mesh = Arc::new(textured_quad(false));
    for i in 0..6 {
        let x = (i % 3) as f32 * 2. - 2.;
        let y = 1. - (i / 3) as f32 * 2.;
        let mut transform = model(x, y, if i == 0 { -1.5 } else { 1.5 }, 1.25);
        if i == 1 {
            transform.elements[4] = 0.25;
        }
        let mat = Arc::new(match i {
            0 => Material {
                shading_model: ShadingModel::Standard,
                normal_texture: Some(normal.clone()),
                texture: Some(tex.clone()),
                double_sided: true,
                ..Default::default()
            },
            1 => Material {
                shading_model: ShadingModel::Physical,
                roughness: 0.4,
                clearcoat: 0.4,
                normal_texture: Some(normal.clone()),
                double_sided: true,
                ..Default::default()
            },
            2 => Material {
                shading_model: ShadingModel::Normal,
                normal_texture: Some(normal.clone()),
                double_sided: true,
                ..Default::default()
            },
            3 => Material {
                shading_model: ShadingModel::Unlit,
                texture: Some(tex.clone()),
                alpha_cutoff: Some(0.5),
                double_sided: true,
                ..Default::default()
            },
            4 => Material {
                shading_model: ShadingModel::Unlit,
                base_color: [0.75, 0.5, 1., 0.5],
                blend: true,
                double_sided: true,
                ..Default::default()
            },
            _ => Material {
                shading_model: ShadingModel::Unlit,
                base_color: [1., 0.5, 0.25, 1.],
                double_sided: true,
                ..Default::default()
            },
        });
        let mesh = if i == 5 {
            &no_tangent_mesh
        } else {
            &tangent_mesh
        };
        f.draws.push(dense::draw(&mut scene, mesh, &mat, transform));
    }
    f.validate().unwrap();
    f
}

fn rectangle_witness(case: &str, image: &SoftwareFramebuffer) {
    let width = image.width() as usize;
    let height = image.height() as usize;
    if case == "mixed" {
        // Actual painted output plus valid depth, not merely a blank image
        // that remains equal. Complete old attachments are compared separately.
        assert!(image.pixels().iter().any(|p| *p != BLACK));
        assert!(image.depth().iter().any(|z| *z > 0.0 && *z < 1.0));
        return;
    }
    for y in 0..height {
        for x in 0..width {
            let pixel = match case {
                "dense" => Some(RGB[0]),
                "shared" if y < 144 => Some(RGB[(y / 48 * 4 + x / 64) % 6]),
                "fallback" if (12..84).contains(&x) && (16..48).contains(&y) => {
                    Some(RGB[(y - 16) / 16 * 3 + (x - 12) / 24])
                }
                _ => None,
            };
            let i = y * width + x;
            assert_eq!(
                image.pixels()[i],
                pixel.unwrap_or(BLACK),
                "{case} ({x},{y}) color"
            );
            let depth = if pixel.is_some() { 0.5_f32 } else { 1.0 };
            assert_eq!(
                image.depth()[i].to_bits(),
                depth.to_bits(),
                "{case} ({x},{y}) depth"
            );
        }
    }
}
fn write_raw(name: &str, bytes: &[u8]) {
    if let Some(dir) = std::env::var_os("TRIA_R101_REST_STREAM_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let path = dir.join(name);
        assert!(!path.exists(), "refusing to overwrite {}", path.display());
        std::fs::write(path, bytes).unwrap();
    }
}
fn record_image(name: &str, workers: usize, image: &SoftwareFramebuffer) {
    if !matches!(workers, 1 | 4) {
        return;
    }
    let depth: Vec<u8> = image.depth().iter().flat_map(|z| z.to_le_bytes()).collect();
    write_raw(&format!("{name}-w{workers}.depth"), &depth);
    write_raw(&format!("{name}-w{workers}.rgba"), image.rgba8());
}
fn corner_words(corner: &Corner) -> Vec<u32> {
    corner
        .clip
        .into_iter()
        .chain(corner.world.to_array())
        .chain(corner.normal.to_array())
        .chain(corner.tangent)
        .chain(corner.uv)
        .chain(corner.secondary_uv)
        .chain(corner.color)
        .map(f32::to_bits)
        .collect()
}
fn mixed_corners(frame: &Frame, size: [u32; 2], workers: usize) {
    if !matches!(workers, 1 | 4) {
        return;
    }
    let size = size.map(|n| n as usize);
    let vp = frame.unjittered_view_projection();
    let mut words = Vec::new();
    for (i, draw) in frame.draws.iter().enumerate() {
        // The last chart explicitly requests the secondary stream although it
        // has no PBR secondary map. Other charts derive it from their material.
        let explicit = i == 5;
        let old = ScreenMesh::new_with_complementary(frame, draw, vp, size, explicit).unwrap();
        let now = ScreenMesh::new_main_with_complementary(frame, draw, vp, size, explicit).unwrap();
        assert_eq!(old.rows, now.rows);
        assert!(!old.flat && !now.flat);
        assert_eq!((old.corners.len(), now.corners.len()), (4, 4));
        assert!(old.band_triangles.is_none() && now.band_triangles.is_none());
        words.extend([
            now.rows.start as u32,
            now.rows.end as u32,
            now.corners.len() as u32,
        ]);
        for (vi, (old_corner, now_corner)) in old.corners.iter().zip(&now.corners).enumerate() {
            let bits = corner_words(now_corner);
            assert_eq!(bits.len(), 22);
            assert_eq!(corner_words(old_corner), bits, "draw {i} vertex {vi}");
            assert_eq!(
                now_corner.uv.map(f32::to_bits),
                draw.mesh.vertices()[vi].uv.map(f32::to_bits)
            );
            let expected_secondary = if explicit || draw.material.uses_secondary_pbr_uv() {
                draw.mesh.secondary_sampling_uv().unwrap()[vi]
            } else {
                draw.mesh.vertices()[vi].uv
            };
            assert_eq!(
                now_corner.secondary_uv.map(f32::to_bits),
                expected_secondary.map(f32::to_bits)
            );
            assert_eq!(
                now_corner.color.map(f32::to_bits),
                draw.mesh.colors().unwrap()[vi].map(f32::to_bits)
            );
            if i == 0 {
                let hand = [-1.0_f32, 1.0, -0.0, 0.0][vi];
                assert_eq!(now_corner.tangent[3].to_bits(), hand.to_bits());
            }
            if i == 5 {
                assert_eq!(now_corner.tangent[3].to_bits(), 0);
            }
            words.extend(bits);
        }
    }
    let raw: Vec<u8> = words.into_iter().flat_map(u32::to_le_bytes).collect();
    assert_eq!(raw.len(), 2184);
    write_raw(&format!("corners-mixed-w{workers}.bits"), &raw);
}
fn fallback_corners(frame: &Frame, size: [u32; 2], workers: usize) {
    if !matches!(workers, 1 | 4) {
        return;
    }
    let size = size.map(|n| n as usize);
    let vp = frame.unjittered_view_projection();
    for (i, draw) in frame.draws.iter().enumerate() {
        let old = ScreenMesh::new_with_complementary(frame, draw, vp, size, false).unwrap();
        let now = ScreenMesh::new_main_with_complementary(frame, draw, vp, size, false).unwrap();
        assert_eq!(old.rows, now.rows);
        assert_eq!((old.corners.len(), now.corners.len()), (4, 4));
        assert!(!old.flat && !now.flat);
        let x = (i % 3) as f32 * 0.5 - 0.5;
        let y = 0.25 - (i / 3) as f32 * 0.5;
        assert_eq!(now.corners[0].world, Vec3::new(x - 0.25, y - 0.25, 0.));
        for (a, b) in old.corners.iter().zip(&now.corners) {
            assert_eq!(corner_words(a), corner_words(b));
            let (norm, tangent) = if i == 0 {
                (Vec3::new(0.5, 0., 1.), [0.625, 0.125, 0., 1.])
            } else {
                (Vec3::Z, [0.5, 0., 0., 1.])
            };
            assert_eq!(b.normal, norm);
            assert_eq!(b.tangent, tangent);
        }
    }
}

#[test]
fn r101_rest_stream_actual_work() {
    assert_eq!(VERTEX_BATCH, 131072);
    assert_eq!(std::mem::size_of::<(Vec3, Vec3, [f32; 4])>(), TUPLE_BYTES);
    let expect_old = std::env::var_os("TRIA_R101_REST_STREAM_EXPECT_OLD").is_some_and(|v| v == "1");
    let mut wrong = Vec::new();
    for (name, f, size, draws, per_draw, retain_temp) in [
        ("dense", dense_frame(), [128, 128], 1, DENSE_VERTS, false),
        (
            "shared",
            shared_frame(),
            [256, 192],
            12,
            SHARED_VERTS,
            false,
        ),
        ("fallback", fallback_frame(), [96, 64], 6, 4, true),
        ("mixed", mixed_frame(), [128, 128], 6, 4, false),
    ] {
        assert_eq!(f.draws.len(), draws);
        let original = f.clone();
        let mut oracle = None;
        for workers in WORKERS {
            let mut image = target(size);
            let capture = Capture::start(&f);
            image.render_with_workers(&f, workers).unwrap();
            let entries = capture.finish();
            assert_eq!(entries.len(), draws);
            let mut buffers = 0;
            let mut tuples = 0;
            let mut capacity = 0;
            let mut requests = 0;
            let mut prepared_draws = 0;
            let mut corners = 0;
            for entry in entries {
                let work = entry.work;
                assert_eq!(work.prepared_draws, 1, "{name} draw {:?}", entry.node);
                assert_eq!(
                    work.prepared_corners, per_draw,
                    "{name} draw {:?}",
                    entry.node
                );
                assert_eq!(work.flat_prepared, 0);
                assert!(work.temp_capacity >= work.temp_tuples);
                assert_eq!(work.temp_tuples, work.requested_tuples);
                if expect_old || retain_temp {
                    assert_eq!((work.temp_buffers, work.temp_tuples), (1, per_draw));
                } else if work.temp_buffers != 0 || work.temp_tuples != 0 || work.temp_capacity != 0
                {
                    wrong.push((name, workers, work));
                }
                buffers += work.temp_buffers;
                tuples += work.temp_tuples;
                capacity += work.temp_capacity;
                requests += work.requested_tuples;
                prepared_draws += work.prepared_draws;
                corners += work.prepared_corners;
            }
            assert_eq!((prepared_draws, corners), (draws, draws * per_draw));
            assert_eq!(requests, tuples);
            rectangle_witness(name, &image);
            if let Some(ref expected) = oracle {
                historical::exact(expected, &image);
            } else {
                oracle = Some(image.clone());
            }
            historical::unchanged(&f, &original);
            record_image(name, workers, &image);
            if name == "mixed" {
                mixed_corners(&f, size, workers);
            } else if name == "fallback" {
                fallback_corners(&f, size, workers);
            }
            println!(
                "R101_REST_WORK case={name} workers={workers} actual_vecs={buffers} actual_tuples={tuples} actual_capacity={capacity} requested_tuples={requests} logical_requested_bytes={} prepared_draws={prepared_draws} prepared_corners={corners}",
                requests * TUPLE_BYTES
            );
        }
    }
    assert!(
        wrong.is_empty(),
        "R101_REST_STREAM_REQUIRED: main static preparation retained actual full temporary deformation tuples: {wrong:?}"
    );
    println!("R101_REST_WORK_COMPLETE old_expected={expect_old}");
}

#[test]
fn r101_rest_stream_historical_positive_controls() {
    let cases = historical::CASES
        .into_iter()
        .filter(|case| !matches!(*case, "ortho-six" | "persp-six"));
    let mut count = 0;
    for name in cases {
        let frame = historical::chart(name);
        let original = frame.clone();
        historical::inventory(name, &frame);
        let mut oracle = historical::target();
        oracle.render_with_workers(&frame, 1).unwrap();
        historical::check(name, &oracle);
        record_image(&format!("history-{name}"), 1, &oracle);
        for workers in [0, 4, 17] {
            let mut image = historical::target();
            image.render_with_workers(&frame, workers).unwrap();
            historical::check(name, &image);
            historical::exact(&oracle, &image);
            historical::unchanged(&frame, &original);
            record_image(&format!("history-{name}"), workers, &image);
        }
        println!("R101_REST_HISTORY case={name} worker_bits_exact=true analytic=true");
        count += 1;
    }
    assert_eq!(count, 11);
}
#[test]
fn r101_rest_stream_error_controls() {
    for name in historical::ERRORS {
        let (frame, expected) = historical::bad_frame(name);
        let mut oracle = historical::sentinel();
        assert_eq!(oracle.render_with_workers(&frame, 1), Err(expected.clone()));
        historical::check_error(name, &oracle);
        record_image(&format!("error-{name}"), 1, &oracle);
        for workers in [0, 4, 17] {
            let mut image = historical::sentinel();
            assert_eq!(
                image.render_with_workers(&frame, workers),
                Err(expected.clone())
            );
            historical::check_error(name, &image);
            historical::exact(&oracle, &image);
            record_image(&format!("error-{name}"), workers, &image);
        }
        println!("R101_REST_ERROR case={name} error_and_partial_attachments_exact=true");
    }
}
