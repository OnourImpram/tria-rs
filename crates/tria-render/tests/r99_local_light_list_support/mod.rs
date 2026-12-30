//! Frozen authored workload, shared by independent old and desired targets.
#![allow(dead_code)]
use super::render_api::{
    CsmSettings, Draw, Frame, FrameError, LightShadow, LineStyle, Material, NodeShadows,
    PointLight, PointStyle, ShadingModel, SizeUnit, SkinPalette, SoftwareFramebuffer, SpotLight,
    ToneMapMode,
};
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget, Ray, Topology, Vertex};
use tria_math::{Mat4, Vec3};
use tria_scene::{Node, Scene};

pub const CASES: [&str; 31] = [
    "sparse",
    "distributed",
    "clip-fan",
    "all-far",
    "dense",
    "few",
    "cap",
    "small",
    "occluded",
    "budget",
    "unlit",
    "no-lights",
    "point-order-a",
    "point-order-b",
    "spot-order-a",
    "spot-order-b",
    "mixed-order",
    "rounding-margin",
    "unusual",
    "mask",
    "blend",
    "transmission",
    "posed",
    "shadow",
    "jitter",
    "threshold",
    "styled",
    "skinned",
    "outline",
    "clip-rotated",
    "physical",
];
pub const ERRORS: [&str; 3] = ["early-transform", "late-transform", "invalid-camera"];
pub const TRACE_CASES: [&str; 22] = [
    "sparse",
    "distributed",
    "clip-fan",
    "all-far",
    "dense",
    "few",
    "cap",
    "small",
    "occluded",
    "budget",
    "rounding-margin",
    "unlit",
    "no-lights",
    "threshold",
    "clip-rotated",
    "point-order-a",
    "point-order-b",
    "spot-order-a",
    "spot-order-b",
    "mixed-order",
    "unusual",
    "physical",
];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const SENTINEL: [u8; 4] = [37, 19, 71, 43];
const BAD_DEPTH: u32 = 0x7fc0_2345;
pub type Counts = [u64; 3]; // actual old point slots, spot slots, prepared-spot distances
pub type ListCounts = [u64; 2]; // actual classification slots, committed restricted lists
pub fn dimensions(case: &str) -> (u32, u32) {
    match case {
        "distributed" => (128, 64),
        "clip-fan" | "clip-rotated" => (96, 96),
        "rounding-margin" => (100, 100),
        "point-order-a" | "point-order-b" | "spot-order-a" | "spot-order-b" | "mixed-order" => {
            (65, 49)
        }
        "budget" => (32, 32),
        _ => (64, 48),
    }
}
fn camera(view: Mat4, projection: Mat4, eye: Vec3) -> Frame {
    let mut f = Frame::new_with_camera(view, projection, eye);
    f.clear = [0., 0., 0., 1.];
    f.ambient = [0.; 3];
    f.sun.color = [0.; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.environment = None;
    f.csm = None;
    f.layer_mask = 1;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = 0.;
    f
}
fn ortho(x: f32, y: f32) -> Frame {
    let eye = Vec3::Z * 4.;
    camera(
        Mat4::from_translation(-eye),
        Mat4::orthographic_rh_zo(-x, x, -y, y, 2., 6.).unwrap(),
        eye,
    )
}
fn x_ortho(eye: f32) -> Frame {
    camera(
        Mat4::from_cols([
            0., 0., 1., 0., 0., 1., 0., 0., -1., 0., 0., 0., 0., 0., -eye, 1.,
        ]),
        Mat4::orthographic_rh_zo(-1., 1., -1., 1., 2., 6.).unwrap(),
        Vec3::X * eye,
    )
}
fn vertex(position: Vec3, normal: Vec3) -> Vertex {
    Vertex {
        position,
        normal,
        uv: [0.; 2],
    }
}
fn mesh(points: &[[f32; 3]], indices: Vec<u32>, normal: Vec3) -> Arc<MeshData> {
    Arc::new(
        MeshData::from_vertices(
            points
                .iter()
                .map(|&p| vertex(Vec3::from_array(p), normal))
                .collect(),
            indices,
        )
        .unwrap(),
    )
}
fn quad() -> Arc<MeshData> {
    mesh(
        &[[-1., -1., 0.], [1., -1., 0.], [1., 1., 0.], [-1., 1., 0.]],
        vec![0, 1, 2, 0, 2, 3],
        Vec3::Z,
    )
}
fn mat() -> Arc<Material> {
    Arc::new(Material {
        base_color: [0.5, 0.5, 0.5, 1.],
        roughness: 1.,
        specular: 0.,
        ..Default::default()
    })
}
fn add(f: &mut Frame, s: &mut Scene, m: &Arc<MeshData>, material: &Arc<Material>, model: Mat4) {
    f.draws.push(
        Draw::new(
            s.add_root(Node::new("R99 original draw")).unwrap(),
            m.clone(),
            material.clone(),
            model,
        )
        .unwrap()
        .with_shadows(NodeShadows {
            cast: false,
            receive: false,
        }),
    );
}
fn point(position: Vec3, range: f32, color: [f32; 3], intensity: f32) -> PointLight {
    PointLight {
        position,
        range,
        color,
        intensity,
    }
}
fn spot(p: PointLight) -> SpotLight {
    SpotLight {
        position: p.position,
        range: p.range,
        color: p.color,
        intensity: p.intensity,
        direction: -Vec3::Z,
        inner_angle: 0.45,
        outer_angle: 1.2,
    }
}
fn far(i: usize) -> PointLight {
    point(
        Vec3::new(8. + i as f32 / 8., 0., 0.5),
        0.7,
        [0.5, 0.75, 1.],
        1.,
    )
}
fn local(i: usize) -> PointLight {
    let x = if i & 1 == 0 { -0.125 } else { 0.125 };
    let y = if i & 2 == 0 { -0.125 } else { 0.125 };
    let mut p = point(Vec3::new(x, y, 0.25), 0.7, [0.75, 0.5, 0.25], 3.);
    p.color[i % 3] = 1.;
    p
}
fn compact_lights(f: &mut Frame, mode: &str) {
    let count = if mode == "few" {
        4
    } else if mode == "cap" {
        257
    } else {
        64
    };
    let spots = if mode == "cap" { 0 } else { count };
    let slot = |i: usize| {
        if mode == "all-far" {
            far(i)
        } else if mode == "dense" || mode == "few" || matches!(i, 3 | 17 | 29 | 57) {
            local(i)
        } else {
            far(i)
        }
    };
    f.lights.points = (0..count).map(slot).collect();
    f.lights.spots = (0..spots).map(|i| spot(slot(i))).collect();
}
fn tile(i: usize) -> Vec3 {
    Vec3::new((i % 4) as f32 * 2. - 3., (i / 4) as f32 - 1.5, 0.)
}
fn distributed() -> Frame {
    let mut f = ortho(4., 2.);
    f.ambient = [0.015625; 3];
    let mut s = Scene::new();
    let q = quad();
    let m = mat();
    for i in 0..16 {
        add(
            &mut f,
            &mut s,
            &q,
            &m,
            Mat4::from_translation(tile(i)) * Mat4::from_scale(Vec3::new(1., 0.5, 1.)),
        );
    }
    // Interleaved original light order; each world tile needs its own list.
    for k in 0..4 {
        for i in 0..16 {
            let t = tile((i * 5 + k * 3) % 16);
            let offset = Vec3::new(
                if k & 1 == 0 { -0.0625 } else { 0.0625 },
                if k & 2 == 0 { -0.0625 } else { 0.0625 },
                0.125,
            );
            let mut c = [0.375, 0.625, 0.875];
            c[k % 3] = 1.;
            let p = point(t + offset, 0.375, c, 2.);
            f.lights.points.push(p);
            f.lights.spots.push(spot(p));
        }
    }
    assert!(f.draws.iter().all(|d| Arc::ptr_eq(&d.mesh, &q)));
    f
}
fn clip_fan() -> Frame {
    let eye = Vec3::Z * 4.;
    // Exact focal1, near1/far5, unequal positive W before left-plane clip.
    let proj = Mat4::from_cols([
        1., 0., 0., 0., 0., 1., 0., 0., 0., 0., -1.25, -1., 0., 0., -1.25, 0.,
    ]);
    let mut f = camera(Mat4::from_translation(-eye), proj, eye);
    f.ambient = [0.015625; 3];
    let mut s = Scene::new();
    let q = mesh(
        &[[-1.625, -1., 1.5], [0.375, -1., 1.5], [-0.625, 2., -0.5]],
        vec![0, 1, 2],
        Vec3::Z,
    );
    add(
        &mut f,
        &mut s,
        &q,
        &mat(),
        Mat4::from_translation(Vec3::new(0.25, -0.5, 0.5))
            * Mat4::from_scale(Vec3::new(2., 0.5, 1.)),
    );
    for i in 0..16 {
        let p = match i {
            2 => point(Vec3::new(0., -0.5, 3.), 2., [1., 0.5, 0.25], 2.),
            7 => point(Vec3::new(-1., 0.5, 0.5), 0.625, [0.25, 1., 0.5], 4.),
            11 => point(Vec3::new(-3.25, -0.625, 2.), 0.75, [0.25, 0.5, 1.], 2.),
            _ => far(i),
        };
        f.lights.points.push(p);
        f.lights.spots.push(spot(p));
    }
    f
}
fn rotate_fan() -> Frame {
    let old = clip_fan();
    // Proper quarter-turn across all authored geometry, camera and lights.
    let rot = Mat4::from_cols([
        0., 0., -1., 0., 0., 1., 0., 0., 1., 0., 0., 0., 0., 0., 0., 1.,
    ]);
    let inv = rot.inverse().unwrap();
    let mut f = camera(
        old.view * inv,
        old.projection,
        rot.transform_point(old.eye).unwrap(),
    );
    f.ambient = old.ambient;
    let mut s = Scene::new();
    add(
        &mut f,
        &mut s,
        &old.draws[0].mesh,
        &old.draws[0].material,
        rot * old.draws[0].model,
    );
    for mut p in old.lights.points {
        p.position = rot.transform_point(p.position).unwrap();
        f.lights.points.push(p);
    }
    for mut p in old.lights.spots {
        p.position = rot.transform_point(p.position).unwrap();
        p.direction = -Vec3::X;
        f.lights.spots.push(p);
    }
    f
}
fn order_frame(case: &str) -> Frame {
    let mut f = ortho(1., 1.);
    let mut material = (*mat()).clone();
    material.base_color = [0.5, 0., 0., 1.];
    let mut s = Scene::new();
    add(&mut f, &mut s, &quad(), &Arc::new(material), Mat4::IDENTITY);
    let large = 268_435_456.;
    let rec = |c| point(Vec3::Z * 0.5, 1., [c, 0., 0.], 1.);
    let b = case.ends_with("-b");
    let is_spot = case.starts_with("spot");
    for i in 0..32 {
        let p = match i {
            3 => rec(large),
            13 => rec(if b { -large } else { 1. }),
            27 => rec(if b { 1. } else { -large }),
            _ => far(i),
        };
        if is_spot {
            f.lights.spots.push(spot(p));
        } else if case == "mixed-order" && i == 27 {
            f.lights.points.push(far(i));
            f.lights.spots.push(spot(p));
        } else {
            f.lights.points.push(p);
        }
    }
    f
}
fn rounding_margin() -> Frame {
    let mut f = x_ortho(5.);
    let q = mesh(
        &[[1., 1., 1.], [1., -1., 1.], [1., 1., -1.]],
        vec![0, 1, 2],
        Vec3::X,
    );
    let mut s = Scene::new();
    add(&mut f, &mut s, &q, &mat(), Mat4::IDENTITY);
    for i in 0..32 {
        f.lights.points.push(if i == 17 {
            point(
                Vec3::new(2., f32::from_bits(0x3f59_999b), f32::from_bits(0xbe42_8f5d)),
                f32::from_bits(0x3f7f_ffff),
                [1., 0., 0.],
                17_592_186_044_416.,
            )
        } else {
            point(Vec3::new(8. + i as f32 / 8., 0., 0.), 0.7, [1.; 3], 1.)
        });
    }
    f
}
fn threshold() -> Frame {
    let mut f = x_ortho(4.);
    f.ambient = [0.0625; 3];
    // x=0 and M=1 for the three boundary slots. Positive proper front.
    let q = mesh(
        &[[0., -1., 1.], [0., -1., -1.], [0., 1., -1.], [0., 1., 1.]],
        vec![0, 1, 2, 0, 2, 3],
        Vec3::X,
    );
    let mut s = Scene::new();
    add(&mut f, &mut s, &q, &mat(), Mat4::IDENTITY);
    for i in 0..16 {
        f.lights.points.push(match i {
            3 => point(Vec3::X, f32::from_bits(0x3f7f_fbff), [1.; 3], 1.),
            9 => point(Vec3::X, f32::from_bits(0x3f7f_fc00), [1.; 3], 1.),
            12 => point(Vec3::X, f32::from_bits(0x3f7f_fc01), [1.; 3], 1.),
            _ => far(i),
        });
    }
    f
}
fn budget() -> Frame {
    let mut f = ortho(1., 1.);
    f.ambient = [0.0625; 3];
    // Snap A(0,0), B(16,16), C(16,14), bbox16x16 and 24 pixel
    // centers. Every original occurrence is closer; 257th exhausts 65536.
    let q = mesh(
        &[[-1., 1., 0.], [0., 0., 0.], [0., 0.125, 0.]],
        vec![0, 1, 2],
        Vec3::Z,
    );
    let m = mat();
    let mut s = Scene::new();
    for i in 0..257 {
        add(
            &mut f,
            &mut s,
            &q,
            &m,
            Mat4::from_translation(Vec3::Z * (-1. + i as f32 / 256.)),
        );
    }
    f.lights.points = (0..256).map(far).collect();
    f
}
fn unusual(f: &mut Frame) {
    for (i, range) in [
        0.,
        -0.,
        -1.,
        f32::NAN,
        f32::INFINITY,
        f32::from_bits(1),
        f32::MIN_POSITIVE,
        131_072.,
    ]
    .into_iter()
    .enumerate()
    {
        let p = point(Vec3::new(8. + i as f32, 0., 0.5), range, [1.; 3], 1.);
        f.lights.points[i] = p;
        f.lights.spots[i] = spot(p);
    }
    f.lights.points[10].position.x = f32::NAN;
    f.lights.points[11].position = Vec3::new(f32::MAX, f32::MAX, 0.5);
    f.lights.points[12].intensity = f32::INFINITY;
    f.lights.spots[10].position.x = f32::NAN;
    f.lights.spots[11].position.x = 131_072.;
    f.lights.spots[12].intensity = f32::INFINITY;
    f.lights.spots[13] = SpotLight {
        direction: Vec3::ZERO,
        inner_angle: 0.25,
        outer_angle: 1.2,
        ..spot(point(Vec3::new(0., 0.5, 0.5), 2., [0.3, 1., 0.4], 3.))
    };
    f.lights.spots[14].direction = Vec3::new(f32::NAN, 0., 0.);
    f.lights.spots[15].outer_angle = f32::INFINITY;
}
fn shifted(q: &MeshData) -> MeshData {
    MeshData::from_vertices(
        q.vertices()
            .iter()
            .map(|v| vertex(v.position + Vec3::X * 4., v.normal))
            .collect(),
        q.indices().to_vec(),
    )
    .unwrap()
}
fn compact(case: &str) -> Frame {
    let mut f = ortho(1., 1.);
    let mut s = Scene::new();
    let q = quad();
    let mut m = (*mat()).clone();
    f.ambient = [0.03125; 3];
    compact_lights(&mut f, case);
    let mut model = Mat4::IDENTITY;
    match case {
        "small" => model = Mat4::from_scale(Vec3::new(0.125, 0.125, 1.)),
        "outline" => model = Mat4::from_scale(Vec3::new(0.5, 0.5, 1.)),
        "unlit" => m.shading_model = ShadingModel::Unlit,
        "physical" => m.shading_model = ShadingModel::Physical,
        "no-lights" => {
            f.lights.points.clear();
            f.lights.spots.clear();
        }
        "all-far" => m.emissive = [0.0625, 0.03125, 0.015625],
        "mask" => m.alpha_cutoff = Some(0.5),
        "blend" => {
            m.blend = true;
            m.base_color[3] = 0.5;
        }
        "transmission" => m.transmission = 0.25,
        "unusual" => unusual(&mut f),
        _ => {}
    }
    let m = Arc::new(m);
    if case == "posed" {
        let mut posed = shifted(&q);
        posed
            .set_morph_targets(vec![MorphTarget {
                position_deltas: vec![[-4., 0., 0.]; 4],
                ..Default::default()
            }])
            .unwrap();
        add(&mut f, &mut s, &Arc::new(posed), &m, model);
        f.draws[0].morph_weights = vec![1.];
    } else if case == "skinned" {
        let skin = shifted(&q)
            .with_skinning(vec![[0; 4]; 4], vec![[1., 0., 0., 0.]; 4])
            .unwrap();
        f.skin_palettes
            .push(SkinPalette::new(vec![Mat4::from_translation(
                Vec3::X * -4.,
            )]));
        add(&mut f, &mut s, &Arc::new(skin), &m, model);
        f.draws[0].skin_index = Some(0);
    } else if case == "styled" {
        let line = Arc::new(Material {
            line: Some(LineStyle {
                width: 8.,
                ..Default::default()
            }),
            ..(*m).clone()
        });
        let dots = Arc::new(Material {
            point: Some(PointStyle {
                size: [8.; 2],
                units: SizeUnit::Pixels,
                ..Default::default()
            }),
            ..(*m).clone()
        });
        let lm = Arc::new(
            MeshData::from_vertices_with_topology(
                vec![
                    vertex(Vec3::new(-0.5, -0.5, 0.), Vec3::Z),
                    vertex(Vec3::new(-0.5, 0.5, 0.), Vec3::Z),
                ],
                vec![0, 1],
                Topology::LineList,
            )
            .unwrap(),
        );
        let pm = Arc::new(
            MeshData::from_vertices_with_topology(
                vec![vertex(Vec3::new(0.5, 0., 0.), Vec3::Z)],
                vec![0],
                Topology::PointList,
            )
            .unwrap(),
        );
        add(&mut f, &mut s, &lm, &line, model);
        add(&mut f, &mut s, &pm, &dots, model);
    } else {
        add(&mut f, &mut s, &q, &m, model);
    }
    if case == "outline" {
        f.draws[0].selected = true;
        f.post_process.outline_width = 2.;
    }
    if case == "occluded" {
        add(
            &mut f,
            &mut s,
            &q,
            &m,
            Mat4::from_translation(Vec3::Z * -1.),
        );
    }
    if case == "sparse" {
        add(&mut f, &mut s, &q, &m, Mat4::from_translation(Vec3::Z));
        f.draws[1].layer_mask = 0;
    }
    if case == "shadow" {
        f.csm = Some(CsmSettings {
            resolution: 16,
            cascade_count: 1,
            max_distance: 6.,
            ..Default::default()
        });
        f.lights.point_shadows.push(LightShadow {
            light: 17,
            ..Default::default()
        });
        f.lights.spot_shadows.push(LightShadow {
            light: 29,
            ..Default::default()
        });
        f.draws[0].shadows.receive = true;
        add(
            &mut f,
            &mut s,
            &q,
            &m,
            Mat4::from_translation(Vec3::Z * 0.125) * Mat4::from_scale(Vec3::new(0.125, 0.125, 1.)),
        );
        f.draws[1].shadows.cast = true;
    }
    if case == "jitter" {
        f.apply_subpixel_jitter([1. / 128., 0.]).unwrap();
    }
    f
}
pub fn chart(case: &str) -> Frame {
    let f = match case {
        "distributed" => distributed(),
        "clip-fan" => clip_fan(),
        "clip-rotated" => rotate_fan(),
        "rounding-margin" => rounding_margin(),
        "budget" => budget(),
        "threshold" => threshold(),
        "point-order-a" | "point-order-b" | "spot-order-a" | "spot-order-b" | "mixed-order" => {
            order_frame(case)
        }
        _ => compact(case),
    };
    f.validate().unwrap();
    f
}
pub fn old_counts(case: &str) -> Counts {
    match case {
        "distributed" => [524288; 3],
        "clip-fan" | "clip-rotated" => [20736; 3],
        "sparse" | "all-far" | "dense" | "occluded" | "physical" => [196608; 3],
        "few" => [12288; 3],
        "cap" => [789504, 0, 0],
        "small" => [3072; 3],
        "budget" => [1_579_008, 0, 0],
        "rounding-margin" => [158400, 0, 0],
        "threshold" => [49152, 0, 0],
        "unlit" | "no-lights" => [0; 3],
        "point-order-a" | "point-order-b" => [101920, 0, 0],
        "spot-order-a" | "spot-order-b" => [0, 101920, 101920],
        "mixed-order" => [101920, 3185, 3185],
        "unusual" => [196608, 196608, 165888],
        _ => unreachable!("unknown trace {case}"),
    }
}
pub fn corrected_counts(case: &str) -> (Counts, ListCounts) {
    match case {
        "sparse" | "occluded" | "physical" => ([12288; 3], [256, 2]),
        "distributed" => ([32768; 3], [4096, 32]),
        "clip-fan" | "clip-rotated" => ([3456; 3], [64, 2]),
        "all-far" => ([0; 3], [256, 2]),
        "dense" => (old_counts(case), [256, 0]),
        "few" | "cap" | "small" | "unlit" | "no-lights" => (old_counts(case), [0, 0]),
        "budget" => ([6144, 0, 0], [65536, 256]),
        "rounding-margin" => ([4950, 0, 0], [32, 1]),
        "threshold" => ([6144, 0, 0], [32, 2]),
        "point-order-a" | "point-order-b" => ([9555, 0, 0], [64, 2]),
        "spot-order-a" | "spot-order-b" => ([0, 9555, 9555], [64, 2]),
        "mixed-order" => ([6370, 3185, 3185], [66, 2]),
        "unusual" => ([43008, 52224, 21504], [256, 2]),
        _ => unreachable!("unknown trace {case}"),
    }
}
pub fn target(case: &str) -> SoftwareFramebuffer {
    let (w, h) = dimensions(case);
    SoftwareFramebuffer::new(w, h).unwrap()
}
pub fn sentinel(case: &str) -> SoftwareFramebuffer {
    let mut t = target(case);
    t.clear(SENTINEL, f32::from_bits(BAD_DEPTH));
    t
}
pub fn exact(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert_eq!(a.pixels(), b.pixels());
    assert!(
        a.depth()
            .iter()
            .zip(b.depth())
            .all(|(a, b)| a.to_bits() == b.to_bits())
    );
}
pub fn record(label: &str, workers: usize, t: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R99_LOCAL_LIGHT_LIST_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let z: Vec<u8> = t.depth().iter().flat_map(|z| z.to_le_bytes()).collect();
        std::fs::write(dir.join(format!("{label}-w{workers}.depth")), z).unwrap();
        std::fs::write(dir.join(format!("{label}-w{workers}.rgba")), t.rgba8()).unwrap();
    }
}
pub fn check(case: &str, t: &SoftwareFramebuffer) {
    let (w, h) = dimensions(case);
    let size = (w * h) as usize;
    assert_eq!(t.pixels().len(), size);
    assert_eq!(t.depth().len(), size);
    assert!(
        t.depth()
            .iter()
            .all(|z| z.is_finite() && (0. ..=1.).contains(z))
    );
    let n = match case {
        "clip-fan" | "clip-rotated" => Some(1296),
        "rounding-margin" => Some(4950),
        "budget" => Some(24),
        "small" => Some(48),
        "blend" | "transmission" => Some(0),
        "jitter" | "styled" => None,
        "outline" => Some(768),
        _ => Some(size),
    };
    if let Some(n) = n {
        assert_eq!(
            t.depth()
                .iter()
                .filter(|&&z| (0. ..1.).contains(&z))
                .count(),
            n,
            "{case} coverage"
        );
    }
    if !matches!(
        case,
        "clip-fan" | "clip-rotated" | "shadow" | "blend" | "transmission" | "jitter" | "styled"
    ) {
        assert!(
            t.depth()
                .iter()
                .all(|d| matches!(d.to_bits(), 0x3f00_0000 | 0x3f80_0000)),
            "{case} exact planar depth"
        );
    }
    if !matches!(
        case,
        "point-order-a" | "spot-order-a" | "mixed-order" | "unusual"
    ) {
        assert!(t.pixels().iter().any(|p| *p != BLACK), "{case} nonblank");
    }
    if case == "rounding-margin" {
        assert!(
            t.pixels()[7 * 100 + 59][0] > 40,
            "old represented excursion really lights pixel"
        );
    }
    if matches!(case, "point-order-a" | "spot-order-a" | "mixed-order") {
        assert_eq!(t.pixels()[24 * 65 + 32], BLACK, "{case} cancellation order");
    }
    if matches!(case, "point-order-b" | "spot-order-b") {
        assert!(
            t.pixels()[24 * 65 + 32][0] > 70,
            "{case} smaller summand survives"
        );
    }
}
pub fn light_witness(case: &str, f: &Frame, t: &SoftwareFramebuffer) {
    if !matches!(
        case,
        "sparse" | "distributed" | "clip-fan" | "clip-rotated" | "physical"
    ) {
        return;
    }
    let mut rf = f.clone();
    rf.lights.points.clear();
    rf.lights.spots.clear();
    let mut ambient_only = target(case);
    ambient_only.render_with_workers(&rf, 1).unwrap();
    assert!(
        t.pixels()
            .iter()
            .zip(ambient_only.pixels())
            .any(|(a, b)| a[0] > b[0].saturating_add(8))
    );
    assert!(
        t.depth()
            .iter()
            .zip(ambient_only.depth())
            .all(|(a, b)| a.to_bits() == b.to_bits())
    );
}
pub fn query(case: &str, f: &Frame) {
    if case != "distributed" {
        return;
    }
    let c = tile(9);
    let hit = f
        .pick_filtered(Ray::new(c + Vec3::Z * 4., -Vec3::Z).unwrap(), |i, _| i == 9)
        .unwrap();
    assert_eq!(hit.draw, 9);
    assert_eq!(hit.node, f.draws[9].node);
    assert_eq!(hit.position, c);
    let b = f
        .triangle_world_bounds_filtered(|i, _| i == 9)
        .unwrap()
        .unwrap();
    assert_eq!(b.min(), c - Vec3::new(1., 0.5, 0.));
    assert_eq!(b.max(), c + Vec3::new(1., 0.5, 0.));
}
fn pbits(p: &PointLight) -> [u32; 8] {
    [
        p.position.x,
        p.position.y,
        p.position.z,
        p.color[0],
        p.color[1],
        p.color[2],
        p.range,
        p.intensity,
    ]
    .map(f32::to_bits)
}
fn sbits(p: &SpotLight) -> [u32; 13] {
    [
        p.position.x,
        p.position.y,
        p.position.z,
        p.color[0],
        p.color[1],
        p.color[2],
        p.range,
        p.intensity,
        p.direction.x,
        p.direction.y,
        p.direction.z,
        p.inner_angle,
        p.outer_angle,
    ]
    .map(f32::to_bits)
}
pub fn unchanged(a: &Frame, b: &Frame) {
    assert_eq!(a.view_projection, b.view_projection);
    assert_eq!(a.view, b.view);
    assert_eq!(a.projection, b.projection);
    assert_eq!(a.eye, b.eye);
    assert_eq!(a.jitter_offset, b.jitter_offset);
    assert_eq!(a.draws.len(), b.draws.len());
    for (a, b) in a.draws.iter().zip(&b.draws) {
        assert_eq!(a.node, b.node);
        assert_eq!(a.model, b.model);
        assert_eq!(a.normal, b.normal);
        assert_eq!(a.prev_model, b.prev_model);
        assert_eq!(a.layer_mask, b.layer_mask);
        assert_eq!(a.skin_index, b.skin_index);
        assert_eq!(a.morph_weights, b.morph_weights);
        assert_eq!(a.selected, b.selected);
        assert!(Arc::ptr_eq(&a.material, &b.material));
        assert!(Arc::ptr_eq(&a.mesh, &b.mesh));
    }
    assert_eq!(
        a.lights.points.iter().map(pbits).collect::<Vec<_>>(),
        b.lights.points.iter().map(pbits).collect::<Vec<_>>()
    );
    assert_eq!(
        a.lights.spots.iter().map(sbits).collect::<Vec<_>>(),
        b.lights.spots.iter().map(sbits).collect::<Vec<_>>()
    );
}
pub fn bad_frame(label: &str) -> (Frame, FrameError) {
    let mut f = ortho(1., 1.);
    let mut s = Scene::new();
    let m = Arc::new(Material {
        shading_model: ShadingModel::Unlit,
        base_color: [1., 0., 0., 1.],
        ..Default::default()
    });
    compact_lights(&mut f, "sparse");
    // Original Vertex BATCH partition: 32*4225=135200; old color commits only
    // after all batches. No candidate-list prep may move this error earlier.
    let verts = (0..=64)
        .flat_map(|y| {
            (0..=64).map(move |x| {
                vertex(
                    Vec3::new(x as f32 / 128. - 0.25, y as f32 / 128. - 0.25, 0.),
                    Vec3::Z,
                )
            })
        })
        .collect();
    let mut idx = Vec::with_capacity(64 * 64 * 6);
    for y in 0..64_u32 {
        for x in 0..64_u32 {
            let i = y * 65 + x;
            idx.extend([i, i + 1, i + 66, i, i + 66, i + 65]);
        }
    }
    let q = Arc::new(MeshData::from_vertices(verts, idx).unwrap());
    add(&mut f, &mut s, &q, &m, Mat4::IDENTITY);
    if label == "invalid-camera" {
        f.eye.x = f32::NAN;
        assert_eq!(f.validate(), Err(FrameError::InvalidCamera));
        return (f, FrameError::InvalidCamera);
    }
    let q2 = quad();
    let mut vs = q2.vertices().to_vec();
    vs.push(vertex(Vec3::new(f32::MAX, 0., 0.), Vec3::Z));
    let bad = Arc::new(MeshData::from_vertices(vs, q2.indices().to_vec()).unwrap());
    if label == "late-transform" {
        for _ in 0..31 {
            add(&mut f, &mut s, &q, &m, Mat4::from_translation(Vec3::X * 4.));
        }
        assert_eq!(
            f.draws
                .iter()
                .map(|d| d.mesh.vertices().len())
                .sum::<usize>(),
            135200
        );
    }
    add(
        &mut f,
        &mut s,
        &bad,
        &m,
        Mat4::from_scale(Vec3::new(2., 1., 1.)),
    );
    let n = f.draws.last().unwrap().node;
    if label == "early-transform" {
        f.draws.rotate_right(1);
    }
    f.validate().unwrap();
    (f, FrameError::Transform(n))
}
pub fn check_error(label: &str, t: &SoftwareFramebuffer) {
    for (i, (p, z)) in t.pixels().iter().zip(t.depth()).enumerate() {
        let x = i % 64;
        let y = i / 64;
        let e = if label == "invalid-camera" {
            BAD_DEPTH
        } else if label == "late-transform" && (24..40).contains(&x) && (18..30).contains(&y) {
            0.5_f32.to_bits()
        } else {
            1.0_f32.to_bits()
        };
        assert_eq!(*p, SENTINEL);
        assert_eq!(z.to_bits(), e, "{label} pixel {x},{y}");
    }
}
