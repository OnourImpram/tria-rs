//! Literal independent environment yaw charts. Old references are authored
//! panorama column permutations, first-order SH coefficients and a rotated
//! rigid camera/model, never a rotation option of the renderer under test.
use std::f32::consts::{FRAC_PI_2, FRAC_PI_4, PI};
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    DirectionalLight, Draw, EnvironmentBackground, EnvironmentBackgroundStatus,
    EnvironmentLighting, EnvironmentMap, Frame, IblData, Material, NativeRenderProfile,
    NodeShadows, PixelPick, SoftwareFramebuffer, ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: [u32; 2] = [32, 32];
const LEFT: [usize; 4] = [4, 8, 12, 24];
const RIGHT: [usize; 4] = [20, 8, 28, 24];
const BADGE: [usize; 4] = [13, 12, 19, 20];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const MAGENTA: [u8; 4] = [255, 0, 255, 255];
const BG: [[f64; 3]; 8] = [
    [1., 0., 0.],
    [0., 1., 0.],
    [0., 1., 0.],
    [0., 0., 1.],
    [0., 0., 1.],
    [1., 1., 0.],
    [1., 1., 0.],
    [1., 0., 0.],
];
const LIGHT: [[f32; 3]; 8] = [
    [0., 0., 1.],
    [1., 0., 0.],
    [1., 0., 0.],
    [0., 1., 0.],
    [0., 1., 0.],
    [1., 0., 1.],
    [1., 0., 1.],
    [0., 0., 1.],
];
const LATITUDE: [f64; 4] = [0.25, 1., 0.5, 0.75];
const L0: f64 = 0.375;
const LX: [f64; 3] = [-0.125, 0.25, 0.125];
const LZ: [f64; 3] = [0.25, -0.125, 0.];

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Angle {
    Zero,
    NegZero,
    Plus45,
    Minus45,
    Plus90,
    Minus90,
    Plus180,
    Minus180,
}
impl Angle {
    pub fn radians(self) -> f32 {
        match self {
            Self::Zero => 0.,
            Self::NegZero => -0.,
            Self::Plus45 => FRAC_PI_4,
            Self::Minus45 => -FRAC_PI_4,
            Self::Plus90 => FRAC_PI_2,
            Self::Minus90 => -FRAC_PI_2,
            Self::Plus180 => PI,
            Self::Minus180 => -PI,
        }
    }
    fn columns(self) -> i32 {
        let columns = match self {
            Self::Zero | Self::NegZero => 0,
            Self::Plus45 => 1,
            Self::Minus45 => -1,
            Self::Plus90 => 2,
            Self::Minus90 => -2,
            Self::Plus180 => 4,
            Self::Minus180 => -4,
        };
        assert!(
            (f64::from(self.radians()) - f64::from(columns) * std::f64::consts::FRAC_PI_4).abs()
                < 2e-7
        );
        columns
    }
    // Independent authored references use discrete exact matrices and
    // 45-degree mathematical constants, not any product rotation function.
    fn axes(self) -> [f64; 2] {
        let q = std::f64::consts::FRAC_1_SQRT_2;
        match self {
            Self::Zero | Self::NegZero => [1., 0.],
            Self::Plus45 => [q, q],
            Self::Minus45 => [q, -q],
            Self::Plus90 => [0., 1.],
            Self::Minus90 => [0., -1.],
            Self::Plus180 | Self::Minus180 => [-1., 0.],
        }
    }
}

#[derive(Clone, Copy)]
pub struct Chart {
    pub name: &'static str,
    pub background: Option<Angle>,
    pub lighting: Option<Angle>,
}
const fn chart(name: &'static str, background: Option<Angle>, lighting: Option<Angle>) -> Chart {
    Chart {
        name,
        background,
        lighting,
    }
}
use Angle as A;
pub const CHARTS: [Chart; 21] = [
    chart("empty", None, None),
    chart("bg-zero", Some(A::Zero), None),
    chart("bg-negzero", Some(A::NegZero), None),
    chart("bg-plus45", Some(A::Plus45), None),
    chart("bg-minus45", Some(A::Minus45), None),
    chart("bg-plus90", Some(A::Plus90), None),
    chart("bg-minus90", Some(A::Minus90), None),
    chart("bg-plus180", Some(A::Plus180), None),
    chart("bg-minus180", Some(A::Minus180), None),
    chart("light-zero", None, Some(A::Zero)),
    chart("light-negzero", None, Some(A::NegZero)),
    chart("light-plus45", None, Some(A::Plus45)),
    chart("light-minus45", None, Some(A::Minus45)),
    chart("light-plus90", None, Some(A::Plus90)),
    chart("light-minus90", None, Some(A::Minus90)),
    chart("light-plus180", None, Some(A::Plus180)),
    chart("light-minus180", None, Some(A::Minus180)),
    chart("both-same", Some(A::Plus90), Some(A::Plus90)),
    chart("both-opposite", Some(A::Plus90), Some(A::Minus90)),
    chart("both-oblique", Some(A::Plus45), Some(A::Minus45)),
    chart("both-reverse", Some(A::Minus90), Some(A::Plus90)),
];
pub const MIRRORS: [(&str, Angle); 5] = [
    ("mirror-zero", A::Zero),
    ("mirror-plus90", A::Plus90),
    ("mirror-minus90", A::Minus90),
    ("mirror-plus180", A::Plus180),
    ("mirror-minus180", A::Minus180),
];
pub const SKIES: [(&str, Angle, bool, f32); 3] = [
    ("sky-no-ibl", A::Plus90, false, 0.5),
    ("sky-offaxis", A::Minus90, true, 0.5),
    ("sky-zero-intensity", A::Plus45, false, 0.),
];

pub fn background(angle: Angle) -> EnvironmentMap {
    // Old authoring route: rotate the literal discrete equirectangular data.
    // The new route receives only the unshifted original allocation.
    let shift = angle.columns();
    let mut data = Vec::with_capacity(8 * 4 * 3);
    for gain in LATITUDE {
        for x in 0..8 {
            data.extend(BG[(x + shift).rem_euclid(8) as usize].map(|c| (c * gain) as f32));
        }
    }
    EnvironmentMap::EquirectangularHdr {
        width: 8,
        height: 4,
        data: data.into(),
    }
}

pub fn lighting_map() -> EnvironmentMap {
    // Different palette and latitude profile from the visible panorama.
    // The same immutable backing is used by old and desired IBL charts.
    let mut data = Vec::new();
    for _ in 0..4 {
        for color in LIGHT {
            data.extend(color);
        }
    }
    EnvironmentMap::EquirectangularHdr {
        width: 8,
        height: 4,
        data: data.into(),
    }
}

pub fn source_revision(map: &EnvironmentMap) -> u64 {
    match map {
        EnvironmentMap::EquirectangularHdr { data, .. } => data.revision(),
        _ => panic!("literal HDR source"),
    }
}

fn ibl(map: &EnvironmentMap, angle: Angle) -> IblData {
    // Author an old SH chart directly. Constant and x/z first-order
    // coefficients define irradiance .375 + LX*x + LZ*z. For an old control
    // equivalent to inverse yaw, independently rotate the coefficients
    // (not lookup directions); all other bands are mathematically zero.
    let [c, s] = angle.axes();
    let mut coefficients = [[0.; 3]; 9];
    coefficients[0] = [(L0 / 0.282_095) as f32; 3];
    coefficients[2] = std::array::from_fn(|i| ((LZ[i] * c - LX[i] * s) / 0.488_603) as f32);
    coefficients[3] = std::array::from_fn(|i| ((LX[i] * c + LZ[i] * s) / 0.488_603) as f32);
    IblData {
        map: map.clone(),
        intensity: 1.,
        sh9: EnvironmentLighting {
            sh_coefficients: coefficients,
            intensity: 1.,
        },
    }
}

fn perspective(off_axis: bool) -> Mat4 {
    // Exact dyadic conventional RH perspective: focal 4, near 1, far 3.
    // The [-Z] plane at z=-2 has represented normalized depth .75.
    let mut p = Mat4::from_cols([
        4., 0., 0., 0., 0., 4., 0., 0., 0., 0., -1.5, -1., 0., 0., -1.5, 0.,
    ]);
    if off_axis {
        p.elements[8] = 0.25;
        p.elements[9] = -0.25;
    }
    p
}

fn configure(frame: &mut Frame) {
    frame.clear = [0., 0., 0., 1.];
    frame.ambient = [0.; 3];
    frame.sun.color = [0.; 3];
    frame.lights.sun = None;
    frame.lights.hemisphere = None;
    frame.lights.environment = None;
    frame.csm = None;
    frame.layer_mask = 1;
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.post_process.outline_width = 0.;
}

pub fn sky_frame(off_axis: bool) -> Frame {
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, perspective(off_axis), Vec3::ZERO);
    configure(&mut frame);
    frame
}

fn push(
    frame: &mut Frame,
    rect: [usize; 4],
    normal: Vec3,
    material: Material,
    model: Mat4,
    layer: u32,
) {
    let [l, t, r, b] = rect;
    // Both projections are 0.5 world-units per represented NDC unit
    // at z=-2 (orthographic width 1, exact dyadic perspective W=2).
    let mesh = MeshData::from_vertices(
        [(l, b), (r, b), (r, t), (l, t)]
            .map(|(x, y)| Vertex {
                position: Vec3::new(x as f32 / 32. - 0.5, 0.5 - y as f32 / 32., -2.),
                normal,
                uv: [0.; 2],
            })
            .to_vec(),
        vec![0, 1, 2, 0, 2, 3],
    )
    .unwrap();
    let node = Scene::new()
        .add_root(Node::new("R81 static environment chart"))
        .unwrap();
    frame.draws.push(
        Draw::new(node, Arc::new(mesh), Arc::new(material), model)
            .unwrap()
            .with_layer_mask(layer)
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            }),
    );
}

fn badge() -> Material {
    Material {
        unlit: true,
        base_color: [1., 0., 1., 1.],
        ..Default::default()
    }
}

pub fn diffuse_frame(map: &EnvironmentMap, angle: Angle) -> Frame {
    let mut frame = sky_frame(false);
    frame.environment = Some(ibl(map, angle));
    // A nonrotated direct blue fill stays in world space while the
    // environment's lookup directions are reoriented: n.z * .125.
    frame.lights.directionals.push(DirectionalLight {
        direction: Vec3::Z,
        color: [0., 0., PI / 8.],
        intensity: 1.,
    });
    let diffuse = Material {
        specular: 0.,
        metallic: 0.,
        ..Default::default()
    };
    push(
        &mut frame,
        LEFT,
        Vec3::Z,
        diffuse.clone(),
        Mat4::IDENTITY,
        1,
    );
    push(
        &mut frame,
        RIGHT,
        Vec3::new(0.6, 0., 0.8),
        diffuse,
        Mat4::IDENTITY,
        1,
    );
    push(&mut frame, BADGE, Vec3::Z, badge(), Mat4::IDENTITY, 1);
    push(
        &mut frame,
        [0, 0, 32, 32],
        Vec3::Z,
        badge(),
        Mat4::IDENTITY,
        2,
    );
    frame
}

pub fn mirror_frame(map: &EnvironmentMap, camera_and_geometry: Angle) -> Frame {
    let [c, s] = camera_and_geometry.axes().map(|v| v as f32);
    assert!(c == 0. || s == 0., "cardinal old camera reference");
    // Old reference: rotate ordinary scene and camera by inverse
    // environment yaw, using represented signed permutations.
    let model = Mat4::from_cols([c, 0., s, 0., 0., 1., 0., 0., -s, 0., c, 0., 0., 0., 0., 1.]);
    let view = Mat4::from_cols([c, 0., -s, 0., 0., 1., 0., 0., s, 0., c, 0., 0., 0., 0., 1.]);
    let orthographic = Mat4::orthographic_rh_zo(-0.5, 0.5, -0.5, 0.5, 1., 3.).unwrap();
    let mut frame = Frame::new_with_camera(view, orthographic, Vec3::ZERO);
    configure(&mut frame);
    frame.environment = Some(ibl(map, A::Zero));
    for (rect, roughness) in [(LEFT, 0.045), (RIGHT, 0.65)] {
        push(
            &mut frame,
            rect,
            Vec3::Z,
            Material {
                metallic: 1.,
                roughness,
                ..Default::default()
            },
            model,
            1,
        );
    }
    push(&mut frame, BADGE, Vec3::Z, badge(), model, 1);
    frame
}

pub fn legacy_render(
    frame: &Frame,
    map: Option<&EnvironmentMap>,
    intensity: f32,
    workers: usize,
) -> SoftwareFramebuffer {
    let mut target = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    if let Some(source) = map {
        let result = target
            .render_with_profile(
                frame,
                NativeRenderProfile {
                    environment_background: Some(EnvironmentBackground { source, intensity }),
                    ..Default::default()
                },
                workers,
            )
            .unwrap();
        assert_eq!(
            result.environment_background,
            Some(EnvironmentBackgroundStatus::Applied { source_texels: 32 })
        );
        assert_eq!(result.screen_refraction, None);
    } else {
        target.render_with_workers(frame, workers).unwrap();
    }
    target
}

fn inside([l, t, r, b]: [usize; 4], x: usize, y: usize) -> bool {
    (l..r).contains(&x) && (t..b).contains(&y)
}

fn srgb(rgb: [f64; 3]) -> [u8; 4] {
    let mut out = [255; 4];
    for (dst, x) in out.iter_mut().zip(rgb) {
        let x = x.clamp(0., 1.);
        let y = if x <= 0.003_130_8 {
            12.92 * x
        } else {
            1.055 * x.powf(1. / 2.4) - 0.055
        };
        *dst = (255. * y).round() as u8;
    }
    out
}

fn sky_pixel(angle: Option<Angle>, intensity: f32, off_axis: bool, x: usize, y: usize) -> [u8; 4] {
    let Some(angle) = angle else { return BLACK };
    // Independent analytic ray with exact focal and signed shift; yaw adds
    // an integer longitude sample column. No EnvironmentMap::sample call.
    let sx = if off_axis { 0.25 } else { 0. };
    let sy = if off_axis { -0.25 } else { 0. };
    let vx = ((x as f64 + 0.5) / 16. - 1. + sx) / 4.;
    let vy = (1. - (y as f64 + 0.5) / 16. + sy) / 4.;
    let u = (-1_f64).atan2(vx).rem_euclid(std::f64::consts::TAU) / std::f64::consts::TAU * 8. - 0.5
        + f64::from(angle.columns());
    let v = (vy / (vx * vx + vy * vy + 1.).sqrt()).acos() / std::f64::consts::PI * 4. - 0.5;
    let left = u.floor();
    let top = v.floor();
    let a = u - left;
    let b = v - top;
    let x0 = (left as i32).rem_euclid(8) as usize;
    let x1 = (x0 + 1) % 8;
    let y0 = (top as i32).clamp(0, 3) as usize;
    let y1 = (top as i32 + 1).clamp(0, 3) as usize;
    let gain = LATITUDE[y0] * (1. - b) + LATITUDE[y1] * b;
    srgb(std::array::from_fn(|i| {
        (BG[x0][i] * (1. - a) + BG[x1][i] * a) * gain * f64::from(intensity)
    }))
}

fn diffuse_pixel(angle: Option<Angle>, [nx, nz]: [f64; 2]) -> [u8; 4] {
    let [c, s] = angle.unwrap_or(A::Zero).axes();
    let (x, z) = (c * nx - s * nz, s * nx + c * nz);
    let mut rgb = std::array::from_fn(|i| L0 + LX[i] * x + LZ[i] * z);
    rgb[2] += nz * 0.125; // fixed direct Lambert fill, never environment yaw
    srgb(rgb)
}

pub fn check_chart(target: &SoftwareFramebuffer, case: Chart) {
    for y in 0..32 {
        for x in 0..32 {
            let (want, depth): ([u8; 4], f32) = if inside(LEFT, x, y) {
                (diffuse_pixel(case.lighting, [0., 1.]), 0.75)
            } else if inside(RIGHT, x, y) {
                (diffuse_pixel(case.lighting, [0.6, 0.8]), 0.75)
            } else if inside(BADGE, x, y) {
                (MAGENTA, 0.75)
            } else {
                (sky_pixel(case.background, 0.5, false, x, y), 1.)
            };
            let i = y * 32 + x;
            assert_eq!(target.pixels()[i], want, "{} RGBA ({x},{y})", case.name);
            assert_eq!(
                target.depth()[i].to_bits(),
                depth.to_bits(),
                "{} D32 ({x},{y})",
                case.name
            );
        }
    }
}

pub fn check_sky(target: &SoftwareFramebuffer, angle: Angle, off_axis: bool, intensity: f32) {
    for y in 0..32 {
        for x in 0..32 {
            let i = y * 32 + x;
            assert_eq!(
                target.pixels()[i],
                sky_pixel(Some(angle), intensity, off_axis, x, y)
            );
            assert_eq!(target.depth()[i].to_bits(), 1_f32.to_bits());
        }
    }
}

pub fn check_mirror(target: &SoftwareFramebuffer, angle: Angle) {
    // Outside both reflective panels and the badge every pixel is literal.
    // Sharp lobe follows the authored palette; exact rough/sharp image
    // comparison is the ordinary rotated old scene, not the new yaw API.
    for y in 0..32 {
        for x in 0..32 {
            let p = target.pixels()[y * 32 + x];
            let panel = inside(LEFT, x, y) || inside(RIGHT, x, y);
            let badge = inside(BADGE, x, y);
            let depth: f32 = if panel || badge { 0.5 } else { 1. };
            assert_eq!(target.depth()[y * 32 + x].to_bits(), depth.to_bits());
            assert_eq!(p[3], 255);
            if inside(LEFT, x, y) {
                let [r, g, b, _] = p;
                assert!(match angle {
                    A::Zero | A::NegZero => r > g.saturating_add(16) && r > b.saturating_add(16),
                    A::Plus90 => g > r.saturating_add(16) && g > b.saturating_add(16),
                    A::Minus90 => b > r.saturating_add(16) && b > g.saturating_add(16),
                    A::Plus180 | A::Minus180 =>
                        r > g.saturating_add(16) && b > g.saturating_add(16),
                    _ => unreachable!("cardinal chart"),
                });
            } else if panel {
                assert_ne!(p, BLACK, "rough reflection retains nonzero light");
            } else if badge {
                assert_eq!(p, MAGENTA);
            } else {
                assert_eq!(p, BLACK);
            }
        }
    }
}

pub fn picks(frame: &Frame) -> [Option<PixelPick>; 4] {
    let prepared = frame.pixel_picker(SIZE).unwrap();
    let probes = [[6, 10], [22, 10], [14, 14], [1, 1]];
    std::array::from_fn(|i| {
        let p = frame.pick_pixel(probes[i], SIZE).unwrap();
        assert_eq!(p, prepared.pick_pixel(probes[i]).unwrap());
        assert_eq!(p.map(|v| v.draw), (i < 3).then_some(i));
        p
    })
}

pub fn exact(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert_eq!(a.pixels(), b.pixels());
    assert!(
        a.depth()
            .iter()
            .zip(b.depth())
            .all(|(x, y)| x.to_bits() == y.to_bits())
    );
}

pub fn record(role: &str, name: &str, worker: usize, f: &SoftwareFramebuffer) {
    assert_eq!(f.pixels().len(), 1024);
    assert_eq!(f.depth().len(), 1024);
    if let Some(dir) = std::env::var_os("TRIA_R81_ENV_YAW_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let stem = format!("{role}-{name}-w{worker}");
        for suffix in ["rgba", "depth"] {
            assert!(!dir.join(format!("{stem}.{suffix}")).exists());
        }
        let depth: Vec<u8> = f
            .depth()
            .iter()
            .flat_map(|d| d.to_bits().to_le_bytes())
            .collect();
        std::fs::write(dir.join(format!("{stem}.rgba")), f.rgba8()).unwrap();
        std::fs::write(dir.join(format!("{stem}.depth")), depth).unwrap();
    }
    println!("R81_ENV_YAW_IMAGE role={role} case={name} workers={worker} rgba=4096 depth=4096");
}
