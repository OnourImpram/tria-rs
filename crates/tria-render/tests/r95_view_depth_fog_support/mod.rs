//! Independent view-depth fog and complete framebuffer references.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    DirectionalLight, Draw, Fog, Frame, Material, NodeShadows, ShadingModel, SoftwareFramebuffer,
    ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: [u32; 2] = [64, 64];
pub const INDEX: usize = 1;
pub const CASES: [&str; 32] = [
    "smooth-below",
    "smooth-near",
    "smooth-quarter",
    "smooth-mid",
    "smooth-three-quarter",
    "smooth-far",
    "smooth-above",
    "exp2-near",
    "exp2-mid",
    "exp2-far",
    "exp2-saturated",
    "zero-density",
    "negative-zero-density",
    "replace-near",
    "radial-linear",
    "radial-exp",
    "radial-exp2",
    "legacy-unlit",
    "ortho-equal-depth",
    "perspective-equal-depth",
    "perspective-slope",
    "ortho-slope",
    "rotated-camera",
    "scaled-model",
    "two-bindings",
    "hidden",
    "cap",
    "vertex-color",
    "hdr",
    "lit-standard",
    "lit-ggx",
    "unbound-legacy",
];
const A: [f32; 3] = [0.125, 0.5, 0.25];
const F: [f32; 3] = [0.75, 0.25, 0.5];
const G: [f32; 3] = [0.203125, 0.140625, 0.890625];

#[derive(Clone, Copy)]
pub enum Profile {
    Smoothstep {
        color: [f32; 3],
        near: f32,
        far: f32,
    },
    Exp2 {
        color: [f32; 3],
        density: f32,
    },
}
pub fn smooth() -> Profile {
    Profile::Smoothstep {
        color: F,
        near: 2.,
        far: 6.,
    }
}
fn profile(case: &str) -> Profile {
    match case {
        "exp2-near" | "exp2-mid" | "exp2-far" | "radial-exp2" => Profile::Exp2 {
            color: F,
            density: 0.25,
        },
        "exp2-saturated" => Profile::Exp2 {
            color: F,
            density: 16.,
        },
        "zero-density" => Profile::Exp2 {
            color: F,
            density: 0.,
        },
        "negative-zero-density" => Profile::Exp2 {
            color: F,
            density: -0.,
        },
        _ => smooth(),
    }
}
fn perspective(case: &str) -> bool {
    matches!(case, "perspective-equal-depth" | "perspective-slope")
}
fn slope(case: &str, side: usize) -> bool {
    side == 0 && matches!(case, "perspective-slope" | "ortho-slope")
}
pub fn has_baked(case: &str) -> bool {
    !matches!(case, "perspective-slope" | "ortho-slope")
}
fn depth_ends(case: &str, side: usize) -> [f32; 2] {
    if slope(case, side) {
        return [2., 6.];
    }
    let d = match case {
        "smooth-below" | "exp2-near" | "replace-near" => 1.5,
        "smooth-near" => 2.,
        "smooth-quarter" | "exp2-mid" => 3.,
        "smooth-three-quarter" => 5.,
        "smooth-far" => 6.,
        "smooth-above" | "exp2-far" => 7.,
        _ => 4.,
    };
    [d; 2]
}
fn global(case: &str) -> Fog {
    match case {
        "radial-exp" => Fog::Exp {
            color: G,
            density: 0.125,
        },
        "radial-exp2" => Fog::Exp2 {
            color: G,
            density: 0.125,
        },
        "zero-density"
        | "negative-zero-density"
        | "replace-near"
        | "radial-linear"
        | "legacy-unlit"
        | "ortho-equal-depth"
        | "perspective-equal-depth"
        | "unbound-legacy" => Fog::Linear {
            color: G,
            near: 0.,
            far: 8.,
        },
        _ => Fog::None,
    }
}
fn standard(case: &str, side: usize) -> bool {
    matches!(
        case,
        "zero-density"
            | "negative-zero-density"
            | "replace-near"
            | "radial-linear"
            | "radial-exp"
            | "radial-exp2"
            | "ortho-equal-depth"
            | "perspective-equal-depth"
            | "rotated-camera"
            | "hdr"
            | "lit-standard"
            | "lit-ggx"
    ) || (case == "unbound-legacy" && side == 0)
}
fn material(case: &str, side: usize) -> Material {
    if standard(case, side) {
        let mut m = Material {
            base_color: [0., 0., 0., 1.],
            emissive: if case == "hdr" { [2., 0.5, 0.25] } else { A },
            specular: 0.,
            ..Default::default()
        };
        if matches!(case, "lit-standard" | "lit-ggx") {
            m.base_color = [0.25, 0.5, 0.125, 1.];
            m.emissive = [0.0625, 0.125, 0.25];
            if case == "lit-ggx" {
                m.specular = 1.;
                m.roughness = 0.5;
            }
        }
        return m;
    }
    Material {
        base_color: if case == "vertex-color" {
            [0.25, 0.5, 0.5, 1.]
        } else {
            [A[0], A[1], A[2], 1.]
        },
        unlit: case == "legacy-unlit",
        shading_model: if case == "legacy-unlit" {
            ShadingModel::Standard
        } else {
            ShadingModel::Unlit
        },
        ..Default::default()
    }
}
fn orientation(case: &str) -> Mat4 {
    if case == "rotated-camera" {
        // Camera world transform: right +Z, up +Y, back -X; positive determinant.
        Mat4::from_cols([
            0., 0., 1., 0., 0., 1., 0., 0., -1., 0., 0., 0., 2., 1., 3., 1.,
        ])
    } else if case == "scaled-model" {
        Mat4::from_scale(Vec3::new(2., 0.5, 1.))
    } else {
        Mat4::IDENTITY
    }
}
fn mesh(case: &str, side: usize) -> MeshData {
    let (x0, x1) = if side == 0 {
        (-0.875, -0.625)
    } else {
        (0., 0.25)
    };
    let [d0, d1] = depth_ends(case, side);
    let vertices = [
        (x0, -0.125, d0),
        (x1, -0.125, d1),
        (x1, 0.125, d1),
        (x0, 0.125, d0),
    ]
    .map(|(x, y, d)| {
        let span = if perspective(case) { d } else { 4. };
        let (sx, sy) = if case == "scaled-model" {
            (0.5, 2.)
        } else {
            (1., 1.)
        };
        Vertex {
            position: Vec3::new(x * span * sx, y * span * sy, -d),
            normal: Vec3::Z,
            uv: [0.5; 2],
        }
    });
    let mut m = MeshData::from_vertices(vertices.to_vec(), vec![0, 1, 2, 0, 2, 3]).unwrap();
    if case == "vertex-color" {
        m.set_colors(Some(vec![[0.5, 1., 0.5, 1.]; 4])).unwrap();
    }
    m
}
fn base_frame(case: &str) -> Frame {
    let projection = if perspective(case) {
        let mut p = Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1., 1., 9.).unwrap();
        p.elements[0] = 1.;
        p.elements[5] = 1.;
        p
    } else {
        Mat4::orthographic_rh_zo(-4., 4., -4., 4., 1., 9.).unwrap()
    };
    let (view, eye) = if case == "rotated-camera" {
        (orientation(case).inverse().unwrap(), Vec3::new(2., 1., 3.))
    } else {
        (Mat4::IDENTITY, Vec3::ZERO)
    };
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
    f.lights.fog = global(case);
    if matches!(case, "lit-standard" | "lit-ggx") {
        f.lights.directionals.push(DirectionalLight {
            direction: Vec3::Z,
            color: [0.5, 0.25, 0.125],
            intensity: 1.,
        });
    }
    f
}
fn push(
    scene: &mut Scene,
    f: &mut Frame,
    mesh: Arc<MeshData>,
    material: Arc<Material>,
    model: Mat4,
    layer: u32,
) {
    let d = Draw::new(
        scene.add_root(Node::new("R95 view-depth fog")).unwrap(),
        mesh,
        material,
        model,
    )
    .unwrap()
    .with_layer_mask(layer)
    .with_shadows(NodeShadows {
        cast: false,
        receive: false,
    });
    f.draws.push(d);
}
pub struct Chart {
    pub frame: Frame,
    pub requests: Vec<(usize, Profile)>,
}
pub fn chart(case: &str) -> Chart {
    let mut f = base_frame(case);
    let mut scene = Scene::new();
    let left = Arc::new(mesh(case, 0));
    let right = Arc::new(mesh(case, 1));
    let mat = Arc::new(material(case, 0));
    let other = if case == "unbound-legacy" {
        Arc::new(material(case, 1))
    } else {
        mat.clone()
    };
    let model = orientation(case);
    push(&mut scene, &mut f, left.clone(), mat.clone(), model, 0);
    push(&mut scene, &mut f, left, mat, model, 1);
    push(&mut scene, &mut f, right, other, model, 1);
    let p = profile(case);
    let mut requests = match case {
        "hidden" => vec![(0, p)],
        "two-bindings" => vec![
            (
                2,
                Profile::Exp2 {
                    color: G,
                    density: 0.25,
                },
            ),
            (INDEX, p),
        ],
        "ortho-equal-depth" | "perspective-equal-depth" => vec![(2, p), (INDEX, p)],
        _ => vec![(INDEX, p)],
    };
    if case == "cap" {
        requests.push((0, p));
        for _ in 0..254 {
            requests.push((f.draws.len(), p));
            f.draws.push(f.draws[0].clone());
        }
    }
    f.validate().unwrap();
    Chart { frame: f, requests }
}
fn selected(requests: &[(usize, Profile)], side: usize) -> Option<Profile> {
    requests
        .iter()
        .find(|(i, _)| *i == side + 1)
        .map(|(_, p)| *p)
}
fn depth(case: &str, side: usize, x: usize) -> f64 {
    let [a, b] = depth_ends(case, side).map(f64::from);
    let s = (x as f64 + 0.5 - 4.) / 8.;
    if a == b {
        a
    } else if perspective(case) {
        1. / ((1. - s) / a + s / b)
    } else {
        a + (b - a) * s
    }
}
fn oetf(x: f64) -> f64 {
    if x <= 0.0031308 {
        x * 12.92
    } else {
        1.055 * x.powf(1. / 2.4) - 0.055
    }
}
fn eotf(x: f64) -> f64 {
    if x <= 0.04045 {
        x / 12.92
    } else {
        ((x + 0.055) / 1.055).powf(2.4)
    }
}
fn surface(case: &str) -> [f64; 3] {
    if case == "hdr" {
        [2., 0.5, 0.25]
    } else if matches!(case, "lit-standard" | "lit-ggx") {
        let base = [0.25, 0.5, 0.125];
        let light = [0.5, 0.25, 0.125];
        let em = [0.0625, 0.125, 0.25];
        // At N=L=V, roughness .5 has D=16/pi, G=1, F0=.04.
        // Ordinary Standard diffuse retains its Fresnel reduction.
        let f0 = if case == "lit-ggx" { 0.04 } else { 0. };
        std::array::from_fn(|i| {
            em[i] + light[i] * ((1. - f0) * base[i] + 4. * f0) / core::f64::consts::PI
        })
    } else {
        A.map(f64::from)
    }
}
// Independently evaluate upstream output-space RGB fog. The old Tria radial
// route is a separate linear-radiance model (not a failed implementation).
fn encoded(case: &str, side: usize, x: usize, y: usize, p: Option<Profile>) -> [f64; 3] {
    let rgb = surface(case);
    let d = depth(case, side, x);
    if let Some(p) = p {
        let (c, f) = match p {
            Profile::Smoothstep { color, near, far } => {
                let t = ((d - f64::from(near)) / f64::from(far - near)).clamp(0., 1.);
                (color, t * t * (3. - 2. * t))
            }
            Profile::Exp2 { color, density } => {
                (color, -(-(f64::from(density) * d).powi(2)).exp_m1())
            }
        };
        return std::array::from_fn(|i| oetf(rgb[i]) * (1. - f) + oetf(f64::from(c[i])) * f);
    }
    if !standard(case, side) {
        return rgb.map(oetf);
    }
    let span = if perspective(case) { d } else { 4. };
    let rx = ((x as f64 + 0.5) / 32. - 1.) * span;
    let ry = (1. - (y as f64 + 0.5) / 32.) * span;
    let radial = (d * d + rx * rx + ry * ry).sqrt();
    let (c, f) = match global(case) {
        Fog::None => return rgb.map(oetf),
        Fog::Linear { color, near, far } => (
            color,
            ((radial - f64::from(near)) / f64::from(far - near)).clamp(0., 1.),
        ),
        Fog::Exp { color, density } => (color, 1. - (-radial * f64::from(density)).exp()),
        Fog::Exp2 { color, density } => {
            (color, 1. - (-(radial * f64::from(density)).powi(2)).exp())
        }
    };
    std::array::from_fn(|i| oetf(rgb[i] * (1. - f) + f64::from(c[i]) * f))
}
fn code(v: f64) -> u8 {
    (v.clamp(0., 1.) * 255.).round() as u8
}
pub fn baked(case: &str, c: &Chart) -> Frame {
    assert!(has_baked(case));
    let mut f = c.frame.clone();
    for (side, draw) in f.draws.iter_mut().skip(1).take(2).enumerate() {
        if let Some(p) = selected(&c.requests, side) {
            let rgb = encoded(case, side, if side == 0 { 8 } else { 36 }, 32, Some(p))
                .map(|v| eotf(v.clamp(0., 1.)) as f32);
            Arc::make_mut(&mut draw.mesh).set_colors(None).unwrap();
            draw.material = Arc::new(Material {
                base_color: [rgb[0], rgb[1], rgb[2], 1.],
                unlit: true,
                shading_model: ShadingModel::Unlit,
                ..Default::default()
            });
        }
    }
    f
}
pub fn ordinary(f: &Frame, w: usize) -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    t.render_with_workers(f, w).unwrap();
    t
}
pub fn exact(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert_eq!(a.pixels(), b.pixels());
    assert_depth(a, b);
}
pub fn assert_depth(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert!(
        a.depth()
            .iter()
            .zip(b.depth())
            .all(|(a, b)| a.to_bits() == b.to_bits())
    );
}
pub fn check(case: &str, t: &SoftwareFramebuffer, reqs: &[(usize, Profile)]) {
    for y in 0..64 {
        for x in 0..64 {
            let side = if (28..36).contains(&y) && (4..12).contains(&x) {
                Some(0)
            } else if (28..36).contains(&y) && (32..40).contains(&x) {
                Some(1)
            } else {
                None
            };
            let i = y * 64 + x;
            if let Some(side) = side {
                let rgb = encoded(case, side, x, y, selected(reqs, side)).map(code);
                assert_eq!(
                    t.pixels()[i],
                    [rgb[0], rgb[1], rgb[2], 255],
                    "{case} at {x},{y}"
                );
                let d = depth(case, side, x);
                let z = if perspective(case) {
                    9. / 8. - 9. / (8. * d)
                } else {
                    (d - 1.) / 8.
                };
                assert!(
                    (f64::from(t.depth()[i]) - z).abs() <= 2e-6,
                    "{case} depth at {x},{y}"
                );
            } else {
                assert_eq!(t.pixels()[i], [0, 0, 0, 255], "{case} clear at {x},{y}");
                assert_eq!(t.depth()[i].to_bits(), 1_f32.to_bits());
            }
        }
    }
}
pub fn record(name: &str, w: usize, t: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R95_VIEW_DEPTH_FOG_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let depth: Vec<u8> = t
            .depth()
            .iter()
            .flat_map(|v| v.to_bits().to_le_bytes())
            .collect();
        std::fs::write(dir.join(format!("{name}-w{w}.rgba")), t.rgba8()).unwrap();
        std::fs::write(dir.join(format!("{name}-w{w}.depth")), depth).unwrap();
    }
}
