//! Independent punctual-light charts: represented world geometry, legacy and
//! r188-default incident-radiance equations. No new product API is used here.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    DirectionalLight, Draw, Frame, Material, NodeShadows, PointLight, ShadingModel,
    SoftwareFramebuffer, SpotLight, ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: [u32; 2] = [64, 64];
pub const INDEX: usize = 1;
pub const MAIN: [usize; 4] = [30, 30, 34, 34];
pub const CONTROL: [usize; 4] = [48, 30, 52, 34];
const BASE: [f32; 3] = [0.5, 0.25, 0.75];
const CONTROL_RGB: [f32; 3] = [0.25, 0.5, 0.75];
const LAMP: [f32; 3] = [1., 0.75, 0.5];
pub const CASES: [&str; 26] = [
    "point-floor-near",
    "point-floor-far",
    "point-above-floor",
    "point-half",
    "point-one",
    "point-near-cutoff",
    "point-cutoff",
    "point-outside",
    "point-unbounded",
    "point-unbounded-negative-zero",
    "point-tiny-range",
    "spot-quarter",
    "spot-half",
    "spot-three-quarter",
    "spot-inner",
    "spot-outside",
    "spot-unbounded",
    "point-zero-intensity",
    "spot-negative-zero-intensity",
    "point-coincident",
    "ggx-point",
    "perspective-point",
    "rotated-point",
    "mixed",
    "cap",
    "empty",
];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Chosen {
    Point(usize),
    Spot(usize),
}

pub struct Config {
    width: f32,
    perspective: bool,
    rotated: bool,
    specular: f32,
    vertex_color: [f32; 3],
    emissive: [f32; 3],
    points: Vec<PointLight>,
    spots: Vec<SpotLight>,
    directionals: Vec<DirectionalLight>,
    pub requests: Vec<Chosen>,
}
fn lamp_position(width: f32, z: f32, offset_x: f32) -> Vec3 {
    // The exact sample at pixel (32,32) is on the source's axis.
    Vec3::new(width / 128. + offset_x, -width / 128., z)
}
fn point(width: f32, z: f32, range: f32, intensity: f32) -> PointLight {
    PointLight {
        position: lamp_position(width, z, 0.),
        range,
        intensity,
        color: LAMP,
    }
}
fn spot(width: f32, range: f32, intensity: f32, cosine: f64) -> SpotLight {
    SpotLight {
        position: lamp_position(width, 0.5, 0.),
        direction: Vec3::new((1. - cosine * cosine).sqrt() as f32, 0., -cosine as f32),
        range,
        intensity,
        color: LAMP,
        inner_angle: 0.9_f64.acos() as f32,
        outer_angle: 0.5_f64.acos() as f32,
    }
}
fn config(case: &str) -> Config {
    let mut c = Config {
        width: 0.5,
        perspective: false,
        rotated: false,
        specular: 0.,
        vertex_color: [1.; 3],
        emissive: [0.; 3],
        points: Vec::new(),
        spots: Vec::new(),
        directionals: Vec::new(),
        requests: Vec::new(),
    };
    match case {
        "point-floor-near" | "point-floor-far" | "point-above-floor" => {
            c.width = 0.25;
            let z = match case {
                "point-floor-near" => 1. / 32.,
                "point-floor-far" => 1. / 16.,
                _ => 1. / 8.,
            };
            c.points.push(point(c.width, z, 2., 92. / 8192.));
        }
        "point-half" | "point-one" | "point-near-cutoff" | "point-cutoff" | "point-outside"
        | "rotated-point" | "empty" => {
            let z = match case {
                "point-one" => 1.,
                "point-near-cutoff" => 1.5,
                "point-cutoff" => 2.,
                "point-outside" => 2.25,
                _ => 0.5,
            };
            c.rotated = case == "rotated-point";
            c.points.push(point(c.width, z, 2., 4966. / 8192.));
        }
        "point-unbounded" | "point-unbounded-negative-zero" => {
            let range = if case == "point-unbounded" { 0. } else { -0. };
            c.points.push(point(c.width, 0.5, range, 1142. / 8192.));
        }
        "point-tiny-range" => {
            c.width = 1. / 256.;
            c.points
                .push(point(c.width, 1. / 2048., 1. / 1024., 41. / 8192.));
        }
        "spot-quarter" | "spot-half" | "spot-three-quarter" | "spot-inner" | "spot-outside" => {
            c.width = 0.25;
            let cosine = match case {
                "spot-quarter" => 0.6,
                "spot-half" => 0.7,
                "spot-three-quarter" => 0.8,
                "spot-inner" => 0.98,
                _ => 0.4,
            };
            c.spots.push(spot(c.width, 2., 2888. / 8192., cosine));
        }
        "spot-unbounded" => {
            c.width = 0.25;
            c.spots.push(spot(c.width, 0., 601. / 8192., 0.7));
        }
        "point-zero-intensity" => c.points.push(point(c.width, 0.5, 2., 0.)),
        "spot-negative-zero-intensity" => c.spots.push(spot(c.width, 2., -0., 0.7)),
        "point-coincident" => c.points.push(point(c.width, 0., 2., 0.5)),
        "ggx-point" | "perspective-point" => {
            c.specular = 1.;
            c.perspective = case == "perspective-point";
            let intensity = if c.perspective { 2832. } else { 2831. };
            c.points.push(point(c.width, 0.5, 2., intensity / 8192.));
        }
        "mixed" => {
            c.specular = 1.;
            c.vertex_color = [0.75, 0.5, 1.];
            c.emissive = [1. / 64., 1. / 32., 1. / 128.];
            c.directionals.push(DirectionalLight {
                direction: Vec3::Z,
                color: [0.25, 0.5, 1.],
                intensity: 0.125,
            });
            c.points.push(point(c.width, 0.5, 2., MIXED_INTENSITY));
            c.points.push(PointLight {
                position: lamp_position(c.width, 0.75, 0.125),
                color: [0.5, 1., 0.25],
                intensity: 0.0625,
                range: 2.,
            });
            // Unselected range zero retains the exact ordinary disabled convention.
            c.points.push(point(c.width, 0.25, 0., 1.));
            c.spots.push(spot(c.width, 2., 0.125, 0.7));
            let mut other = spot(c.width, 2., 0.0625, 0.98);
            other.position.z = 1.;
            c.spots.push(other);
        }
        "cap" => {
            c.points.resize(63, point(c.width, 0.5, 2., 0.));
            c.points.push(point(c.width, 0.5, 2., 4966. / 8192.));
        }
        _ => unreachable!("unknown punctual chart {case}"),
    }
    c.requests = match case {
        "empty" => Vec::new(),
        "mixed" => vec![Chosen::Spot(0), Chosen::Point(0)],
        "cap" => (0..64).rev().map(Chosen::Point).collect(),
        _ if c.points.is_empty() => vec![Chosen::Spot(0)],
        _ => vec![Chosen::Point(0)],
    };
    c
}
const MIXED_INTENSITY: f32 = 2511. / 8192.;

// Camera and geometry are authored separately from the mathematical light model.
// World coordinate zero is the receiver plane, avoiding cancellation at tiny radii.
fn rigid(c: &Config) -> Mat4 {
    if c.rotated {
        Mat4::from_cols([
            0., 0., 1., 0., 0., 1., 0., 0., -1., 0., 0., 0., 2., 1., 3., 1.,
        ])
    } else {
        Mat4::IDENTITY
    }
}
fn vertices(width: f32, rect: [usize; 4]) -> [Vertex; 4] {
    let [left, top, right, bottom] = rect;
    let x = |i: usize| width * (i as f32 / 64. - 0.5);
    let y = |i: usize| width * (0.5 - i as f32 / 64.);
    [
        [x(left), y(bottom)],
        [x(right), y(bottom)],
        [x(right), y(top)],
        [x(left), y(top)],
    ]
    .map(|[x, y]| Vertex {
        position: Vec3::new(x, y, 0.),
        normal: Vec3::Z,
        uv: [0., 0.],
    })
}
fn quad(width: f32, rect: [usize; 4], color: [f32; 3]) -> MeshData {
    let mut mesh =
        MeshData::from_vertices(vertices(width, rect).to_vec(), vec![0, 1, 2, 0, 2, 3]).unwrap();
    if color != [1.; 3] {
        mesh.set_colors(Some(vec![[color[0], color[1], color[2], 1.]; 4]))
            .unwrap();
    }
    mesh
}
fn unlit(rgb: [f32; 3]) -> Material {
    Material {
        shading_model: ShadingModel::Unlit,
        base_color: [rgb[0], rgb[1], rgb[2], 1.],
        ..Default::default()
    }
}

pub struct Chart {
    pub frame: Frame,
    pub config: Config,
}
pub fn chart(case: &str) -> Chart {
    let c = config(case);
    let model = rigid(&c);
    let camera = model * Mat4::from_translation(Vec3::Z * 4.);
    let eye = model.transform_point(Vec3::Z * 4.).unwrap();
    let h = c.width * 0.5;
    let projection = if c.perspective {
        let mut p = Mat4::perspective_rh_zo(2. * (c.width / 8.).atan(), 1., 2., 6.).unwrap();
        p.elements[0] = 8. / c.width;
        p.elements[5] = 8. / c.width;
        p
    } else {
        Mat4::orthographic_rh_zo(-h, h, -h, h, 2., 6.).unwrap()
    };
    let mut f = Frame::new_with_camera(camera.inverse().unwrap(), projection, eye);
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
    f.lights.points = c
        .points
        .iter()
        .map(|p| PointLight {
            position: model.transform_point(p.position).unwrap(),
            ..*p
        })
        .collect();
    f.lights.spots = c
        .spots
        .iter()
        .map(|p| SpotLight {
            position: model.transform_point(p.position).unwrap(),
            direction: model.transform_vector(p.direction),
            ..*p
        })
        .collect();
    f.lights.directionals = c
        .directionals
        .iter()
        .map(|p| DirectionalLight {
            direction: model.transform_vector(p.direction),
            ..*p
        })
        .collect();
    let lit = Arc::new(Material {
        base_color: [BASE[0], BASE[1], BASE[2], 1.],
        specular: c.specular,
        roughness: 0.5,
        emissive: c.emissive,
        ..Default::default()
    });
    let mesh = Arc::new(quad(c.width, MAIN, c.vertex_color));
    let mut scene = Scene::new();
    for layer in [0, 1] {
        f.draws.push(
            Draw::new(
                scene.add_root(Node::new("R97 retained receiver")).unwrap(),
                mesh.clone(),
                lit.clone(),
                model,
            )
            .unwrap()
            .with_layer_mask(layer)
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            }),
        );
    }
    f.draws.push(
        Draw::new(
            scene.add_root(Node::new("R97 unlit control")).unwrap(),
            Arc::new(quad(c.width, CONTROL, [1.; 3])),
            Arc::new(unlit(CONTROL_RGB)),
            model,
        )
        .unwrap()
        .with_shadows(NodeShadows {
            cast: false,
            receive: false,
        }),
    );
    f.validate().unwrap();
    assert!(Arc::ptr_eq(&f.draws[0].mesh, &f.draws[INDEX].mesh));
    assert!(Arc::ptr_eq(&f.draws[0].material, &f.draws[INDEX].material));
    Chart {
        frame: f,
        config: c,
    }
}

// Independent mathematical model: derive positions directly from integer pixel
// centers, not the rasterizer's vertex interpolation, old light helper or new API.
fn dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a.into_iter().zip(b).map(|(x, y)| x * y).sum()
}
fn norm(v: [f64; 3]) -> Option<[f64; 3]> {
    let len = dot(v, v).sqrt();
    (len > 0.).then(|| v.map(|x| x / len))
}
fn position(c: &Config, x: usize, y: usize) -> [f64; 3] {
    let width = f64::from(c.width);
    [
        width * ((x as f64 + 0.5) / 64. - 0.5),
        width * (0.5 - (y as f64 + 0.5) / 64.),
        0.,
    ]
}
fn radial(d: f64, range: f64, mapped: bool) -> f64 {
    if d == 0. || (!mapped && range == 0.) || (range > 0. && d >= range) {
        return 0.;
    }
    let window = if range == 0. {
        1.
    } else {
        (1. - (d / range).powi(4)).max(0.).powi(2)
    };
    if mapped {
        window / (d * d).max(0.01)
    } else {
        window / (d * d + 1.)
    }
}
fn light_model(c: &Config, p: [f64; 3], requests: &[Chosen]) -> [f64; 3] {
    let v = if c.perspective {
        norm([-p[0], -p[1], 4.]).unwrap()
    } else {
        [0., 0., 1.]
    };
    let base =
        std::array::from_fn::<_, 3, _>(|i| f64::from(BASE[i]) * f64::from(c.vertex_color[i]));
    let mut sum = c.emissive.map(f64::from);
    let mut add = |l: [f64; 3], color: [f32; 3], a: f64| {
        let nl = l[2].clamp(0., 1.);
        if a == 0. || nl == 0. {
            return;
        }
        let h = norm(std::array::from_fn(|i| l[i] + v[i])).unwrap();
        let nv = v[2].max(0.0001);
        let nh = h[2].clamp(0., 1.);
        let vh = dot(v, h).clamp(0., 1.);
        let pi = core::f64::consts::PI;
        // Existing Standard isotropic GGX, metallic0, roughness1/2, IOR1.5.
        // Specular strength is independently authored; light transport replaces
        // neither the BRDF nor the directional, vertex or emission terms.
        let fresnel = f64::from(c.specular) * (0.04 + 0.96 * (1. - vh).powi(5));
        let d = 0.0625 / (pi * (nh * nh * (0.0625 - 1.) + 1.).powi(2));
        let g = |x: f64| x / (x * (1. - 9. / 32.) + 9. / 32.);
        let spec = d * g(nl) * g(nv) * fresnel / (4. * nl * nv).max(0.0001);
        for ((out, b), color) in sum.iter_mut().zip(base).zip(color) {
            *out += ((1. - fresnel) * b / pi + spec) * nl * a * f64::from(color);
        }
    };
    for light in &c.directionals {
        add(
            norm(light.direction.to_array().map(f64::from)).unwrap(),
            light.color,
            f64::from(light.intensity),
        );
    }
    for (i, light) in c.points.iter().enumerate() {
        let origin = light.position.to_array().map(f64::from);
        let toward = std::array::from_fn(|k| origin[k] - p[k]);
        let d = dot(toward, toward).sqrt();
        if let Some(l) = norm(toward) {
            let a = radial(
                d,
                f64::from(light.range),
                requests.contains(&Chosen::Point(i)),
            );
            add(l, light.color, a * f64::from(light.intensity));
        }
    }
    for (i, light) in c.spots.iter().enumerate() {
        let origin = light.position.to_array().map(f64::from);
        let toward = std::array::from_fn(|k| origin[k] - p[k]);
        let d = dot(toward, toward).sqrt();
        if let Some(l) = norm(toward) {
            let mapped = requests.contains(&Chosen::Spot(i));
            let direction = norm(light.direction.to_array().map(f64::from)).unwrap();
            let ct = -dot(l, direction);
            let o = f64::from(light.outer_angle).cos();
            let inside = f64::from(light.inner_angle).cos();
            // All positive charts have a represented distinct broad cone;
            // the old minimum interval is inactive.
            let t = ((ct - o) / (inside - o)).clamp(0., 1.);
            let angular = if mapped { t * t * (3. - 2. * t) } else { t * t };
            let a = radial(d, f64::from(light.range), mapped) * angular;
            add(l, light.color, a * f64::from(light.intensity));
        }
    }
    sum
}

fn contains(rect: [usize; 4], x: usize, y: usize) -> bool {
    x >= rect[0] && x < rect[2] && y >= rect[1] && y < rect[3]
}
fn encode(x: f64) -> u8 {
    let s = if x <= 0.0031308 {
        12.92 * x
    } else {
        1.055 * x.powf(1. / 2.4) - 0.055
    };
    (s.clamp(0., 1.) * 255.).round() as u8
}
pub fn check(c: &Chart, t: &SoftwareFramebuffer, requests: &[Chosen]) {
    let depth = if c.config.perspective { 0.75f32 } else { 0.5 };
    for y in 0..64 {
        for x in 0..64 {
            let at = y * 64 + x;
            let (rgb, z) = if contains(MAIN, x, y) {
                (
                    light_model(&c.config, position(&c.config, x, y), requests),
                    depth,
                )
            } else if contains(CONTROL, x, y) {
                (CONTROL_RGB.map(f64::from), depth)
            } else {
                ([0.; 3], 1.)
            };
            let [r, g, b] = rgb.map(encode);
            assert_eq!(t.pixels()[at], [r, g, b, 255], "analytic pixel {x},{y}");
            assert!((t.depth()[at] - z).abs() <= 2e-6, "analytic depth {x},{y}");
            if z == 1. {
                assert_eq!(t.depth()[at].to_bits(), 1f32.to_bits());
            }
        }
    }
}
// A separately authored per-pixel color-cell mesh, rendered by the ordinary
// Unlit route: every projected cell is one whole pixel. No product light
// function, light color inversion, or sampling of the actual output is used.
pub fn baked(c: &Chart, requests: &[Chosen]) -> Frame {
    let mut f = c.frame.clone();
    let mut verts = Vec::new();
    let mut indices = Vec::new();
    let mut colors = Vec::new();
    for y in MAIN[1]..MAIN[3] {
        for x in MAIN[0]..MAIN[2] {
            let base = verts.len() as u32;
            verts.extend(vertices(c.config.width, [x, y, x + 1, y + 1]));
            indices.extend([0, 1, 2, 0, 2, 3].map(|i| base + i));
            let [r, g, b] = light_model(&c.config, position(&c.config, x, y), requests)
                .map(|v| v.clamp(0., 1.) as f32);
            colors.extend([[r, g, b, 1.]; 4]);
        }
    }
    let mut mesh = MeshData::from_vertices(verts, indices).unwrap();
    mesh.set_colors(Some(colors)).unwrap();
    f.draws[INDEX].mesh = Arc::new(mesh);
    f.draws[INDEX].material = Arc::new(unlit([1.; 3]));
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
pub fn changed(case: &str) -> bool {
    !matches!(
        case,
        "point-cutoff"
            | "point-outside"
            | "spot-outside"
            | "point-zero-intensity"
            | "spot-negative-zero-intensity"
            | "point-coincident"
            | "empty"
    )
}
pub fn sentinel() -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    t.clear([37, 19, 71, 43], f32::from_bits(0x7fc0_2345));
    t
}
pub fn record(name: &str, w: usize, t: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R97_PUNCTUAL_LIGHTING_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let depth: Vec<u8> = t.depth().iter().flat_map(|v| v.to_le_bytes()).collect();
        let rgba: Vec<u8> = t.pixels().iter().flatten().copied().collect();
        std::fs::write(dir.join(format!("{name}-w{w}.depth")), depth).unwrap();
        std::fs::write(dir.join(format!("{name}-w{w}.rgba")), rgba).unwrap();
    }
}
