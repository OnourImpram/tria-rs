//! Shared test-only analytic empty-depth SSAO witness.
use std::{collections::BTreeMap, path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Fog, Frame, Material, NodeShadows, PostProcessConfig, ToneMapMode};
use tria_scene::{Node, Scene};

pub const SIZE: usize = 128;
pub const BLACK: [u8; 4] = [0, 0, 0, 255];
pub const WHITE: [u8; 4] = [255; 4];
pub const RADIUS: f32 = 3.0;
pub const BIAS: f32 = 0.02;
pub const INTENSITY: f32 = 2.0;
pub const ROI: usize = 6 * 96;
pub const MIN_OLD_DARK: usize = 384;
pub const MIN_POSITIVE_DARK: usize = 400;
pub type Images = BTreeMap<&'static str, Vec<u8>>;

#[derive(Clone, Copy)]
pub struct Case {
    pub name: &'static str,
    pub far: f32,
    pub slope: f32,
    pub blocker: bool,
    pub enabled: bool,
    pub intensity: f32,
}

const fn row(
    name: &'static str,
    far: f32,
    slope: f32,
    blocker: bool,
    enabled: bool,
    intensity: f32,
) -> Case {
    Case {
        name,
        far,
        slope,
        blocker,
        enabled,
        intensity,
    }
}

pub const CASES: [Case; 12] = [
    row("near-off", 10.0, 4.0, false, false, INTENSITY),
    row("near-empty", 10.0, 4.0, false, true, INTENSITY),
    row("near-repeat", 10.0, 4.0, false, true, INTENSITY),
    row("near-zero", 10.0, 4.0, false, true, 0.0),
    row("far-off", 20.0, 4.0, false, false, INTENSITY),
    row("far-empty", 20.0, 4.0, false, true, INTENSITY),
    row("parallel-off", 10.0, 0.0, false, false, INTENSITY),
    row("parallel-empty", 10.0, 0.0, false, true, INTENSITY),
    row("blocker-off", 10.0, 4.0, true, false, INTENSITY),
    row("blocker-active", 10.0, 4.0, true, true, INTENSITY),
    row("blocker-repeat", 10.0, 4.0, true, true, INTENSITY),
    row("blocker-zero", 10.0, 4.0, true, true, 0.0),
];

// Pixel centers are independent of product projection code. The plate is
// x=[-1.5,0], y beyond the viewport, z=-9-4x; the optional real blocker
// covers x=[.125,1.5], z=-8.4. Edges project to integer pixel corners.
pub fn world_x(pixel: usize) -> f64 {
    (pixel as f64 + 0.5) / 32.0 - 2.0
}

pub fn expected_mask(x: usize, blocker: bool) -> [u8; 4] {
    if (16..64).contains(&x) || (blocker && (68..112).contains(&x)) {
        WHITE
    } else {
        BLACK
    }
}

fn point(x: usize, y: usize, far: f64, blocker: bool) -> ([f64; 3], bool) {
    let u = world_x(x);
    let v = -world_x(y);
    if (16..64).contains(&x) {
        ([u, v, -9.0 - 4.0 * u], true)
    } else if blocker && (68..112).contains(&x) {
        ([u, v, -8.4], true)
    } else {
        ([u, v, -far], false)
    }
}

fn displacement(p: [f64; 3], q: [f64; 3]) -> [f64; 3] {
    std::array::from_fn(|i| q[i] - p[i])
}

fn contribution(delta: [f64; 3]) -> (f64, f64, f64) {
    let vv = delta.iter().map(|v| v * v).sum::<f64>();
    let normal_dot = (4.0 * delta[0] + delta[2]) / 17.0_f64.sqrt();
    let near = (1.0 - vv / (3.0 * 3.0)).max(0.0);
    let sum = near * near * (normal_dot - 0.02).max(0.0) / (vv + 1.0e-6).sqrt();
    (normal_dot, vv.sqrt(), sum)
}

// Independent rational projection plus f64 trigonometric sample witness.
// At half pixel (30,32), tap1 is safely away from rounding boundaries;
// source center(61,65), empty depth sample(90,62). The old formula
// mistakes far10 clear depth for a point above the extended tangent plane.
pub fn analytic_oracle() {
    let (hx, hy) = (30.0_f64, 32.0_f64);
    let angle = (52.982918 * (0.06711056 * hx + 0.00583715 * hy).fract()).fract()
        * std::f64::consts::TAU
        + 2.3999632;
    let radius_px = (1.5_f64 / 16.0).sqrt() * 96.0;
    let qx = (61.0 + (angle.cos() * radius_px).round()) as usize;
    let qy = (65.0 + (angle.sin() * radius_px).round()) as usize;
    assert_eq!((qx, qy), (90, 62));
    let (p, occupied) = point(61, 65, 10.0, false);
    let (near_q, near_occupied) = point(qx, qy, 10.0, false);
    let (far_q, far_occupied) = point(qx, qy, 20.0, false);
    let (real_q, real_occupied) = point(qx, qy, 10.0, true);
    assert!(occupied && !near_occupied && !far_occupied && real_occupied);
    assert_eq!(p, [-0.078125, -0.046875, -8.6875]);
    assert_eq!(near_q, [0.828125, 0.046875, -10.0]);
    let (nd, range, false_sum) = contribution(displacement(p, near_q));
    let (_, far_range, far_sum) = contribution(displacement(p, far_q));
    let (_, _, real_sum) = contribution(displacement(p, real_q));
    assert!(
        nd > 0.55
            && range < 1.7
            && false_sum > 0.17
            && far_range > 11.0
            && far_sum == 0.0
            && real_sum > false_sum
    );
    println!(
        "R64_SSAO_ANALYTIC at=61,65 tap=90,62 near_dot={nd:.8} near_range={range:.8} pseudo={false_sum:.8} far_range={far_range:.8} far_sum={far_sum:.8} real_sum={real_sum:.8} occupied=false real=true roi={ROI}"
    );
}

fn mesh(left: f32, right: f32, base_z: f32, slope: f32) -> Arc<MeshData> {
    let n = Vec3::new(slope, 0.0, 1.0).try_normalize().unwrap();
    let vertices = [(left, -2.25), (right, -2.25), (right, 2.25), (left, 2.25)]
        .into_iter()
        .map(|(x, y)| Vertex {
            position: Vec3::new(x, y, base_z - slope * x),
            normal: n,
            uv: [0.0; 2],
        })
        .collect();
    Arc::new(MeshData::from_vertices(vertices, vec![0, 1, 2, 0, 2, 3]).unwrap())
}

pub fn build_frame(c: Case) -> Frame {
    let proj = Mat4::orthographic_rh_zo(-2.0, 2.0, -2.0, 2.0, 0.1, c.far).unwrap();
    let mut f = Frame::new_with_camera(Mat4::IDENTITY, proj, Vec3::ZERO);
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.ambient = [0.0; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.lights.fog = Fog::None;
    f.environment = None;
    f.csm = None;
    f.post_process = PostProcessConfig {
        tone_map: ToneMapMode::Linear,
        ssao_enabled: c.enabled,
        ssao_radius: RADIUS,
        ssao_bias: BIAS,
        ssao_intensity: c.intensity,
        ..Default::default()
    };
    let mut scene = Scene::new();
    let material = Arc::new(Material {
        base_color: [1.0; 4],
        unlit: true,
        double_sided: true,
        ..Default::default()
    });
    let mut add = |name: &str, m: Arc<MeshData>| {
        let id = scene.add_root(Node::new(name)).unwrap();
        let mut draw = Draw::new(id, m, material.clone(), Mat4::IDENTITY).unwrap();
        draw.shadows = NodeShadows {
            cast: false,
            receive: false,
        };
        f.draws.push(draw);
    };
    add("tilted receiver", mesh(-1.5, 0.0, -9.0, c.slope));
    if c.blocker {
        add("genuine separate occluder", mesh(0.125, 1.5, -8.4, 0.0));
    }
    f.validate().unwrap();
    f
}

pub fn put_raw(mode: &str, name: &str, ext: &str, data: &[u8]) {
    if let Some(folder) = std::env::var_os("TRIA_R64_SSAO_RAW") {
        let p = PathBuf::from(folder).join(format!("{mode}-{name}.{ext}"));
        assert!(!p.exists(), "fresh raw capture path required");
        std::fs::write(p, data).unwrap();
    }
}

pub fn validate_image(data: &[u8], blocker: bool, off: bool) {
    assert_eq!(data.len(), SIZE * SIZE * 4);
    for (i, p) in data.as_chunks::<4>().0.iter().enumerate() {
        let wanted = expected_mask(i % SIZE, blocker);
        assert_eq!(p[3], 255);
        assert_eq!(p[0], p[1]);
        assert_eq!(p[0], p[2]);
        if off || wanted == BLACK {
            assert_eq!(
                *p, wanted,
                "independent exact clear/disabled projected geometry mask"
            );
        }
    }
}

// ROI is well inside the receiver, four or more physical pixels away
// from the silhouette and away from viewport top/bottom. The same mask
// is used for all backends; no tolerance on corrected full images.
pub fn metric(image: &[u8], threshold: u8) -> (usize, u8) {
    let mut count = 0;
    let mut maximum = 0;
    for y in 16..112 {
        for x in 56..62 {
            let i = (y * SIZE + x) * 4;
            assert_eq!(expected_mask(x, false), WHITE);
            let delta = 255 - image[i];
            count += usize::from(delta >= threshold);
            maximum = maximum.max(delta);
        }
    }
    (count, maximum)
}

pub fn assess(mode: &str, images: &Images) -> usize {
    assert_eq!(images.len(), CASES.len());
    let get = |n| images.get(n).unwrap().as_slice();
    let cold = get("near-off");
    for n in [
        "near-zero",
        "far-off",
        "far-empty",
        "parallel-off",
        "parallel-empty",
    ] {
        assert_eq!(
            get(n),
            cold,
            "exact whole isolated receiver negative control {n}"
        );
    }
    assert_eq!(get("near-empty"), get("near-repeat"), "exact target repeat");
    assert_eq!(
        get("blocker-off"),
        get("blocker-zero"),
        "exact actual blocker zero intensity"
    );
    assert_eq!(
        get("blocker-active"),
        get("blocker-repeat"),
        "exact actual positive blocker repeat"
    );
    let (positive, positive_max) = metric(get("blocker-active"), 8);
    assert!(
        positive >= MIN_POSITIVE_DARK
            && positive_max >= 16
            && get("blocker-active") != get("blocker-off"),
        "nonvacuous actual valid occluder; cannot bypass SSAO"
    );
    let (dark, max_dark) = metric(get("near-empty"), 3);
    let corrected = get("near-empty") == cold;
    let old = dark >= MIN_OLD_DARK && max_dark >= 8 && get("near-empty") != cold;
    assert_ne!(
        old, corrected,
        "inconclusive actual isolated empty-depth target"
    );
    println!(
        "R64_SSAO_SCOPE mode={mode} rows=12 old={old} complete_cold_exact={corrected} dark_roi={dark} max_dark={max_dark} positive_roi={positive} positive_max={positive_max} controls_exact=true"
    );
    usize::from(old)
}
