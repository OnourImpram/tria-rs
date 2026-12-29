//! Independent analytic classic diffuse/highlight panels and complete attachments.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    DirectionalLight, Draw, Frame, Material, NodeShadows, ShadingModel, SoftwareFramebuffer, Sun,
    ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: [u32; 2] = [64, 64];
pub const INDEX: usize = 1;
pub const CASES: [&str; 29] = [
    "lambert",
    "front-phong",
    "exponent-one",
    "exponent-32",
    "exponent-128",
    "tail-eight",
    "tail-32",
    "tail-128",
    "half-strength",
    "zero-strength",
    "signed-zero",
    "spec-only",
    "zero-f0-grazing",
    "grazing-lambert",
    "backlit",
    "horizon",
    "no-light",
    "tilted",
    "rotated",
    "nonuniform",
    "vertex-color",
    "ignored-pbr",
    "two-bindings",
    "hidden",
    "cap",
    "perspective",
    "sun-directionals",
    "unbound-legacy",
    "unbound-physical",
];

#[derive(Clone, Copy)]
pub enum Classic {
    Lambert,
    Phong {
        color: [f32; 3],
        shininess: f32,
        strength: f32,
    },
}
const COLOR: [f32; 3] = [0.125, 0.25, 0.5];
const BASE: [f32; 3] = [0.25, 0.5, 0.125];
const LIGHT: [f32; 3] = [0.5, 0.25, 0.125];
fn phong(shininess: f32, strength: f32) -> Classic {
    Classic::Phong {
        color: COLOR,
        shininess,
        strength,
    }
}
fn profile(case: &str) -> Classic {
    match case {
        "lambert" | "grazing-lambert" => Classic::Lambert,
        "exponent-one" => phong(1., 1.),
        "exponent-32" | "tail-32" => phong(32., 1.),
        "exponent-128" | "tail-128" => phong(128., 1.),
        "half-strength" => phong(8., 0.5),
        "zero-strength" => phong(8., 0.),
        "signed-zero" => phong(8., -0.),
        "zero-f0-grazing" => Classic::Phong {
            color: [0.; 3],
            shininess: 8.,
            strength: 1.,
        },
        _ => phong(8., 1.),
    }
}
fn perspective(case: &str) -> bool {
    case == "perspective"
}
pub fn has_baked(case: &str) -> bool {
    !perspective(case)
}
fn local_normal(case: &str) -> [f32; 3] {
    match case {
        "tilted" | "rotated" | "unbound-legacy" => [0.6, 0., 0.8],
        "nonuniform" => [1.2, 0., 0.8],
        "zero-f0-grazing" | "grazing-lambert" => [0.96, 0., 0.28],
        _ => [0., 0., 1.],
    }
}
fn world_normal(case: &str) -> [f64; 3] {
    let n = match case {
        "rotated" => [0., 0.6_f32, 0.8_f32],
        "nonuniform" => [0.6_f32, 0., 0.8_f32],
        _ => local_normal(case),
    };
    unit(n.map(f64::from))
}
fn lights(case: &str) -> Vec<DirectionalLight> {
    let dir = match case {
        "tail-eight" | "tail-32" | "tail-128" => Vec3::new(0.6, 0., 0.8),
        "zero-f0-grazing" | "grazing-lambert" => Vec3::new(0.6, 0., -0.8),
        "backlit" => -Vec3::Z,
        "horizon" => Vec3::X,
        "tilted" | "nonuniform" => Vec3::new(0.6, 0., 0.8),
        "unbound-legacy" => Vec3::new(-0.6, 0., 0.8),
        "rotated" => Vec3::new(0., 0.6, 0.8),
        "perspective" => Vec3::new(0.6, 0., 0.8),
        _ => Vec3::Z,
    };
    if case == "no-light" {
        return Vec::new();
    }
    if case == "sun-directionals" {
        return vec![
            DirectionalLight {
                direction: Vec3::new(0.6, 0., 0.8),
                color: [0.125, 0.25, 0.0625],
                intensity: 0.5,
            },
            DirectionalLight {
                direction: Vec3::new(0., 0.6, 0.8),
                color: [0.25, 0.0625, 0.125],
                intensity: 0.5,
            },
        ];
    }
    vec![DirectionalLight {
        direction: dir,
        color: LIGHT,
        intensity: if perspective(case) { 130. / 128. } else { 1. },
    }]
}
fn sun() -> Sun {
    Sun {
        direction: Vec3::Z,
        color: [0.125, 0.25, 0.125],
    }
}
fn mesh(case: &str) -> MeshData {
    let (x, y) = if case == "nonuniform" {
        (0.125, 0.5)
    } else {
        (0.25, 0.25)
    };
    let [nx, ny, nz] = local_normal(case);
    let vertices = [(-x, -y), (x, -y), (x, y), (-x, y)].map(|(x, y)| Vertex {
        position: Vec3::new(x, y, -2.),
        normal: Vec3::new(nx, ny, nz),
        uv: [0.5; 2],
    });
    let mut m = MeshData::from_vertices(vertices.to_vec(), vec![0, 1, 2, 0, 2, 3]).unwrap();
    if case == "vertex-color" {
        m.set_colors(Some(vec![[0.5, 1., 0.25, 1.]; 4])).unwrap();
    }
    m
}
fn model(case: &str, side: usize) -> Mat4 {
    let x = (if side == 0 { -0.5 } else { 0.5 }) * if perspective(case) { 2. } else { 1. };
    let orientation = match case {
        "rotated" => Mat4::from_cols([
            0., 1., 0., 0., -1., 0., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.,
        ]),
        "nonuniform" => Mat4::from_scale(Vec3::new(2., 0.5, 1.)),
        _ => Mat4::IDENTITY,
    };
    Mat4::from_translation(Vec3::new(x, 0., 0.)).mul_mat4(orientation)
}
fn material(case: &str, side: usize) -> Material {
    let base = if case == "vertex-color" {
        [0.5; 3]
    } else if case == "spec-only" {
        [0.; 3]
    } else {
        BASE
    };
    let mut m = Material {
        base_color: [base[0], base[1], base[2], 1.],
        roughness: 0.5,
        ..Default::default()
    };
    if case == "ignored-pbr" {
        m.roughness = 0.875;
        m.ior = 2.;
        m.specular = 0.5;
        m.specular_color = [0.25, 0.5, 0.75];
    }
    if case == "unbound-legacy" && side == 1 {
        m.shading_model = ShadingModel::Toon { steps: 4 };
    }
    if case == "unbound-physical" && side == 1 {
        m.shading_model = ShadingModel::Physical;
        m.base_color = [0., 0., 0., 1.];
        m.specular = 0.;
        m.emissive = [0.125, 0.25, 0.5];
    }
    m
}
fn base_frame(case: &str) -> Frame {
    let projection = if perspective(case) {
        let mut p = Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1., 1., 3.).unwrap();
        p.elements[0] = 1.;
        p.elements[5] = 1.;
        p
    } else {
        Mat4::orthographic_rh_zo(-1., 1., -1., 1., 1., 3.).unwrap()
    };
    let mut f = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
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
    f.lights.directionals = lights(case);
    if case == "sun-directionals" {
        f.sun = sun();
        // Presence is authoritative; current native renderer uses frame.sun.
        f.lights.sun = Some(Sun {
            direction: Vec3::X,
            color: [0.75, 0.75, 0.75],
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
        scene.add_root(Node::new("R94 classic panels")).unwrap(),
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
    pub requests: Vec<(usize, Classic)>,
}
pub fn chart(case: &str) -> Chart {
    let mut f = base_frame(case);
    let mut scene = Scene::new();
    let m = Arc::new(mesh(case));
    let mat = Arc::new(material(case, 0));
    let right = if matches!(case, "unbound-legacy" | "unbound-physical") {
        Arc::new(material(case, 1))
    } else {
        mat.clone()
    };
    push(
        &mut scene,
        &mut f,
        m.clone(),
        mat.clone(),
        model(case, 0),
        0,
    );
    push(&mut scene, &mut f, m.clone(), mat, model(case, 0), 1);
    push(&mut scene, &mut f, m, right, model(case, 1), 1);
    let p = profile(case);
    let mut requests = match case {
        "hidden" => vec![(0, p)],
        "two-bindings" => vec![(2, Classic::Lambert), (INDEX, p)],
        _ => vec![(INDEX, p)],
    };
    if case == "cap" {
        requests.push((0, Classic::Lambert));
        for _ in 0..254 {
            requests.push((f.draws.len(), Classic::Lambert));
            let hidden = f.draws[0].clone();
            f.draws.push(hidden);
        }
    }
    f.validate().unwrap();
    Chart { frame: f, requests }
}

fn dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a.into_iter().zip(b).map(|(x, y)| x * y).sum()
}
fn unit(a: [f64; 3]) -> [f64; 3] {
    let length = dot(a, a).sqrt();
    a.map(|x| x / length)
}
fn view(case: &str, x: usize, y: usize) -> [f64; 3] {
    if perspective(case) {
        unit([1. - (x as f64 + 0.5) / 32., (y as f64 + 0.5) / 32. - 1., 1.])
    } else {
        [0., 0., 1.]
    }
}
fn diffuse(case: &str) -> [f64; 3] {
    if case == "spec-only" {
        [0.; 3]
    } else {
        BASE.map(f64::from)
    }
}
// Independent math, not a call into the renderer. Source describes r188 direct
// Lambert and normalized Blinn-Phong; no PBR diffuse Fresnel share.
fn classic_term(
    p: Classic,
    a: [f64; 3],
    i: [f64; 3],
    n: [f64; 3],
    l: [f64; 3],
    v: [f64; 3],
) -> [f64; 3] {
    let nl = dot(n, l).clamp(0., 1.);
    if nl == 0. {
        return [0.; 3];
    }
    let lambert = a.map(|c| c / core::f64::consts::PI);
    let mut brdf = lambert;
    if let Classic::Phong {
        color,
        shininess,
        strength,
    } = p
        && strength != 0.
    {
        let h = unit(std::array::from_fn(|c| v[c] + l[c]));
        let nh = dot(n, h).clamp(0., 1.);
        let vh = dot(v, h).clamp(0., 1.);
        let fresnel = 2_f64.powf((-5.55473 * vh - 6.98316) * vh);
        let sh = f64::from(shininess);
        let d = (sh * 0.5 + 1.) * nh.powf(sh) / core::f64::consts::PI;
        for (c, b) in brdf.iter_mut().enumerate() {
            let f = f64::from(color[c]) * (1. - fresnel) + fresnel;
            *b += f64::from(strength) * f * 0.25 * d;
        }
    }
    std::array::from_fn(|c| i[c] * nl * brdf[c])
}
fn old_term(
    case: &str,
    side: usize,
    a: [f64; 3],
    i: [f64; 3],
    n: [f64; 3],
    l: [f64; 3],
    v: [f64; 3],
) -> [f64; 3] {
    let nl = dot(n, l).clamp(0., 1.);
    if nl == 0. {
        return [0.; 3];
    }
    if case == "unbound-legacy" && side == 1 {
        let band = (nl * 4. + 0.5).floor() / 4.;
        return std::array::from_fn(|c| i[c] * band * a[c] / core::f64::consts::PI);
    }
    let (r, ior, ss, sc) = if case == "ignored-pbr" {
        (0.875_f64, 2., 0.5, [0.25, 0.5, 0.75])
    } else {
        (0.5_f64, 1.5, 1., [1.; 3])
    };
    let nv = dot(n, v).max(0.0001);
    let h = unit(std::array::from_fn(|c| l[c] + v[c]));
    let nh = dot(n, h).clamp(0., 1.);
    let vh = dot(v, h).clamp(0., 1.);
    let a2 = r.powi(4);
    let d = a2 / (core::f64::consts::PI * (nh * nh * (a2 - 1.) + 1.).powi(2));
    let k = (r + 1.).powi(2) / 8.;
    let g = |x: f64| x / (x * (1. - k) + k);
    let spec = d * g(nl) * g(nv) / (4. * nl * nv).max(0.0001);
    let f0 = ((ior - 1_f64) / (ior + 1.)).powi(2);
    let ff = (1. - vh).powi(5);
    std::array::from_fn(|c| {
        let f = (f0 * sc[c]).min(1.) * ss;
        let f = f + (ss - f) * ff;
        i[c] * nl * ((1. - f) * a[c] / core::f64::consts::PI + spec * f)
    })
}
fn linear(case: &str, side: usize, x: usize, y: usize, p: Option<Classic>) -> [f64; 3] {
    if case == "unbound-physical" && side == 1 && p.is_none() {
        return [0.125, 0.25, 0.5];
    }
    let n = world_normal(case);
    let v = view(case, x, y);
    let a = diffuse(case);
    let mut rgb = [0.; 3];
    let mut direct = lights(case);
    if case == "sun-directionals" {
        let s = sun();
        direct.insert(
            0,
            DirectionalLight {
                direction: s.direction,
                color: s.color,
                intensity: 1.,
            },
        );
    }
    for light in direct {
        let i = light
            .color
            .map(|c| f64::from(c) * f64::from(light.intensity));
        let l = unit(light.direction.to_array().map(f64::from));
        let term = if let Some(p) = p {
            classic_term(p, a, i, n, l, v)
        } else {
            old_term(case, side, a, i, n, l, v)
        };
        for (out, q) in rgb.iter_mut().zip(term) {
            *out += q;
        }
    }
    rgb
}
fn code(v: f64) -> u8 {
    let x = v.clamp(0., 1.);
    let s = if x <= 0.0031308 {
        12.92 * x
    } else {
        1.055 * x.powf(1. / 2.4) - 0.055
    };
    (s * 255.).round() as u8
}
fn selected(requests: &[(usize, Classic)], side: usize) -> Option<Classic> {
    requests
        .iter()
        .find(|(index, _)| *index == side + 1)
        .map(|(_, p)| *p)
}
pub fn baked(case: &str, c: &Chart) -> Frame {
    assert!(has_baked(case));
    let mut f = c.frame.clone();
    for (side, draw) in f.draws.iter_mut().skip(1).take(2).enumerate() {
        if let Some(p) = selected(&c.requests, side) {
            let rgb = linear(case, side, 16, 32, Some(p)).map(|v| v.clamp(0., 1.) as f32);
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
pub fn ordinary(frame: &Frame, w: usize) -> SoftwareFramebuffer {
    let mut target = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    target.render_with_workers(frame, w).unwrap();
    target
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
            .all(|(x, y)| x.to_bits() == y.to_bits())
    );
}
pub fn check(case: &str, t: &SoftwareFramebuffer, requests: &[(usize, Classic)]) {
    for y in 0..64 {
        for x in 0..64 {
            let half = if perspective(case) { 4 } else { 8 };
            let side = if ((32 - half)..(32 + half)).contains(&y)
                && ((16 - half)..(16 + half)).contains(&x)
            {
                Some(0)
            } else if ((32 - half)..(32 + half)).contains(&y)
                && ((48 - half)..(48 + half)).contains(&x)
            {
                Some(1)
            } else {
                None
            };
            let i = y * 64 + x;
            if let Some(side) = side {
                let rgb = linear(case, side, x, y, selected(requests, side)).map(code);
                assert_eq!(
                    t.pixels()[i],
                    [rgb[0], rgb[1], rgb[2], 255],
                    "{case} at {x},{y}"
                );
                let depth = if perspective(case) { 0.75 } else { 0.5 };
                assert!((t.depth()[i] - depth).abs() <= 2e-6, "{case} at {x},{y}");
            } else {
                assert_eq!(t.pixels()[i], [0, 0, 0, 255], "{case} clear at {x},{y}");
                assert_eq!(t.depth()[i].to_bits(), 1_f32.to_bits());
            }
        }
    }
}
pub fn record(name: &str, w: usize, t: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R94_CLASSIC_DIRECT_RAW") {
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
