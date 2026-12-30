//! Shared-index geometric-face and independently authored per-face normal controls.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, DirectionalLight, Draw, Frame, Material, NodeShadows, ShadingModel,
    SoftwareFramebuffer, Texture, TextureFilter, TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: [u32; 2] = [64, 64];
pub const INDEX: usize = 1;
pub const CASES: [&str; 17] = [
    "normal-wedge",
    "lit-wedge",
    "ggx-wedge",
    "texture-linear",
    "texture-srgb",
    "perspective-wedge",
    "rotated-camera",
    "nonuniform-model",
    "reverse-culled",
    "reverse-double",
    "lateral-clip",
    "already-flat",
    "zero-authored",
    "shared-one",
    "shared-both",
    "hidden",
    "cap",
];
const BASE: [f64; 3] = [0.5, 0.25, 0.125];
const TEXELS: [[u8; 3]; 2] = [[255, 128, 64], [64, 192, 255]];

fn lit(case: &str) -> bool {
    matches!(
        case,
        "lit-wedge" | "ggx-wedge" | "texture-linear" | "texture-srgb"
    )
}
fn textured(case: &str) -> bool {
    matches!(case, "texture-linear" | "texture-srgb")
}
fn perspective(case: &str) -> bool {
    case == "perspective-wedge"
}
fn shared(case: &str) -> bool {
    matches!(case, "shared-one" | "shared-both")
}
fn camera_world(case: &str) -> Mat4 {
    if case == "rotated-camera" {
        // Right +Z, up +Y, back -X, positive rigid basis; exact dyadic translation.
        Mat4::from_cols([
            0., 0., 1., 0., 0., 1., 0., 0., -1., 0., 0., 0., 2., 1., 3., 1.,
        ])
    } else {
        Mat4::IDENTITY
    }
}
fn model(case: &str, ordinal: usize) -> Mat4 {
    if shared(case) {
        let x = if ordinal == 2 { 0.5 } else { -0.5 };
        Mat4::from_translation(Vec3::new(x, 0., -2.)) * Mat4::from_scale(Vec3::new(0.5, 0.5, 0.5))
    } else if case == "nonuniform-model" {
        Mat4::from_translation(Vec3::new(0., 0., -2.)) * Mat4::from_scale(Vec3::new(1., 1., 0.5))
    } else if case == "lateral-clip" {
        Mat4::from_translation(Vec3::new(-0.5, 0., 0.))
    } else {
        camera_world(case)
    }
}
fn color(u: f64) -> [f64; 3] {
    [0.5 + 0.25 * u, 0.875 - 0.25 * u, 0.625 + 0.125 * u]
}
fn mesh(case: &str) -> MeshData {
    // Six shared vertices, one shared ridge edge, not one vertex per face.
    let corners = [
        (-0.75_f32, -0.5_f32),
        (0., -0.5),
        (0., 0.5),
        (-0.75, 0.5),
        (0.75, -0.5),
        (0.75, 0.5),
    ];
    let vertices = corners.map(|(x, y)| {
        let d = if perspective(case) {
            if x == 0. { 2. } else { 3. }
        } else if x == 0. && case != "already-flat" {
            3.5
        } else {
            4.
        };
        let span = if perspective(case) { d } else { 1. };
        Vertex {
            position: Vec3::new(x * span, y * span, -d),
            normal: if case == "zero-authored" {
                Vec3::ZERO
            } else {
                Vec3::Z
            },
            uv: [(x + 0.75) / 1.5, y + 0.5],
        }
    });
    let mut indices = vec![0, 1, 2, 0, 2, 3, 1, 4, 5, 1, 5, 2];
    if matches!(case, "reverse-culled" | "reverse-double") {
        for tri in indices.as_chunks_mut::<3>().0 {
            tri.swap(1, 2);
        }
    }
    let mut m = MeshData::from_vertices(vertices.to_vec(), indices).unwrap();
    if textured(case) {
        m.set_colors(Some(
            vertices
                .iter()
                .map(|v| {
                    let [r, g, b] = color(f64::from(v.uv[0])).map(|v| v as f32);
                    [r, g, b, 1.]
                })
                .collect(),
        ))
        .unwrap();
    }
    m
}
fn material(case: &str) -> Material {
    let mut m = Material {
        shading_model: if lit(case) {
            ShadingModel::Standard
        } else {
            ShadingModel::Normal
        },
        base_color: [0.5, 0.25, 0.125, 1.],
        specular: if case == "ggx-wedge" { 1. } else { 0. },
        roughness: 0.5,
        double_sided: case == "reverse-double",
        ..Default::default()
    };
    if textured(case) {
        let rgba = TEXELS
            .into_iter()
            .flat_map(|[r, g, b]| [r, g, b, 255])
            .collect();
        m.texture = Some(Arc::new(
            Texture::new(2, 1, rgba)
                .unwrap()
                .with_filter(TextureFilter::Nearest)
                .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge)
                .with_color_space(if case == "texture-linear" {
                    ColorSpace::Linear
                } else {
                    ColorSpace::Srgb
                }),
        ));
        // Flip U, so left face samples texel 1 and right face samples texel 0.
        m.base_color_uv = TextureTransform {
            offset: [1., 0.],
            scale: [-1., 1.],
            rotation: 0.,
        };
    }
    m
}
fn frame(case: &str) -> Frame {
    let projection = if perspective(case) {
        let mut p = Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1., 1., 9.).unwrap();
        p.elements[0] = 1.;
        p.elements[5] = 1.;
        p
    } else {
        Mat4::orthographic_rh_zo(-1., 1., -1., 1., 1., 9.).unwrap()
    };
    let camera = camera_world(case);
    let mut f = Frame::new_with_camera(
        camera.inverse().unwrap(),
        projection,
        camera.transform_point(Vec3::ZERO).unwrap(),
    );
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
    if lit(case) {
        f.lights.directionals.push(DirectionalLight {
            direction: Vec3::new(0.6, 0., 0.8),
            color: [1.; 3],
            intensity: 2.,
        });
    }
    let mut scene = Scene::new();
    let source = Arc::new(mesh(case));
    let mat = Arc::new(material(case));
    for i in 0..if shared(case) { 3 } else { 2 } {
        f.draws.push(
            Draw::new(
                scene
                    .add_root(Node::new("R96 shared indexed wedge"))
                    .unwrap(),
                source.clone(),
                mat.clone(),
                model(case, i),
            )
            .unwrap()
            .with_layer_mask(u32::from(i != 0))
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            }),
        );
    }
    f
}
pub struct Chart {
    pub frame: Frame,
    pub requests: Vec<usize>,
}
pub fn chart(case: &str) -> Chart {
    let mut f = frame(case);
    let mut requests = match case {
        "hidden" => vec![0],
        "shared-both" => vec![2, INDEX],
        _ => vec![INDEX],
    };
    if case == "cap" {
        requests.push(0);
        for _ in 0..254 {
            requests.push(f.draws.len());
            f.draws.push(f.draws[0].clone());
        }
    }
    f.validate().unwrap();
    assert_eq!(f.draws[INDEX].mesh.vertices().len(), 6);
    assert_eq!(f.draws[INDEX].mesh.indices().len(), 12);
    assert!(Arc::ptr_eq(&f.draws[0].mesh, &f.draws[INDEX].mesh));
    if shared(case) {
        assert!(Arc::ptr_eq(&f.draws[INDEX].mesh, &f.draws[2].mesh));
    }
    Chart { frame: f, requests }
}

// Analytic local directions are derived from the authored plane slopes;
// independent of renderer/cross helper. Left and right are two separate planes.
fn local_direction(case: &str, side: usize) -> [f64; 3] {
    let (x, z): (f64, f64) = if case == "already-flat" {
        (0., 1.)
    } else if perspective(case) {
        (4., 9.)
    } else {
        (2., 3.)
    };
    let len = (x * x + z * z).sqrt();
    [if side == 0 { -x / len } else { x / len }, 0., z / len]
}
pub fn baked(case: &str, c: &Chart) -> Frame {
    let mut out = c.frame.clone();
    for &i in &c.requests {
        let src = &c.frame.draws[i].mesh;
        let mut vertices = Vec::with_capacity(src.indices().len());
        let mut colors = Vec::with_capacity(src.indices().len());
        for (tri, ids) in src.indices().as_chunks::<3>().0.iter().enumerate() {
            let normal = Vec3::from_array(local_direction(case, tri / 2).map(|v| v as f32));
            for &id in ids {
                let mut v = src.vertices()[id as usize];
                v.normal = normal;
                vertices.push(v);
                if let Some(cs) = src.colors() {
                    colors.push(cs[id as usize]);
                }
            }
        }
        let count = vertices.len() as u32;
        let mut new = MeshData::from_vertices(vertices, (0..count).collect()).unwrap();
        if src.colors().is_some() {
            new.set_colors(Some(colors)).unwrap();
        }
        out.draws[i].mesh = Arc::new(new);
    }
    out.validate().unwrap();
    out
}
pub fn ordinary(f: &Frame, w: usize) -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    t.render_with_workers(f, w).unwrap();
    t
}
pub fn assert_depth(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert!(
        a.depth()
            .iter()
            .zip(b.depth())
            .all(|(a, b)| a.to_bits() == b.to_bits())
    );
}
pub fn exact(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert_eq!(a.pixels(), b.pixels());
    assert_depth(a, b);
}
pub fn changed(case: &str) -> bool {
    !matches!(
        case,
        "reverse-culled" | "already-flat" | "zero-authored" | "hidden"
    )
}

// Independent continuous analytic chart. X endpoints are screen pixel edges,
// not test renderer-derived coordinates; lateral clip retains original edges.
fn panel(case: &str, x: usize, y: usize) -> Option<(usize, usize, f64, f64)> {
    if case == "reverse-culled" {
        return None;
    }
    let (top, bottom) = if shared(case) { (24, 40) } else { (16, 48) };
    if !(top..bottom).contains(&y) {
        return None;
    }
    let (l, mid, r, draw) = if shared(case) {
        if (4..28).contains(&x) {
            (4., 16., 28., INDEX)
        } else if (36..60).contains(&x) {
            (36., 48., 60., 2)
        } else {
            return None;
        }
    } else if case == "lateral-clip" {
        if !(0..40).contains(&x) {
            return None;
        }
        (-8., 16., 40., INDEX)
    } else {
        if !(8..56).contains(&x) {
            return None;
        }
        (8., 32., 56., INDEX)
    };
    let xx = x as f64 + 0.5;
    let side = usize::from(xx >= mid);
    let toward_ridge = if side == 0 {
        (xx - l) / (mid - l)
    } else {
        (r - xx) / (r - mid)
    };
    Some((draw, side, (xx - l) / (r - l), toward_ridge))
}
fn direction(case: &str, side: usize, selected: bool) -> [f64; 3] {
    if (!selected && case != "zero-authored") || case == "already-flat" {
        return [0., 0., 1.];
    }
    if case == "nonuniform-model" {
        // Half Z scale changes the plane normal from (+/-2,0,3) to (+/-1,0,3).
        let r = 10_f64.sqrt();
        return [if side == 0 { -1. / r } else { 1. / r }, 0., 3. / r];
    }
    local_direction(case, side)
}
fn depth(case: &str, toward: f64) -> f64 {
    if perspective(case) {
        // Perspective-correct plane distance; depth is affine in reciprocal d.
        let d = 1. / ((1. - toward) / 3. + toward / 2.);
        9. / 8. - 9. / (8. * d)
    } else {
        let lift = if case == "already-flat" {
            0.
        } else if shared(case) || case == "nonuniform-model" {
            0.25
        } else {
            0.5
        };
        (3. - lift * toward) / 8.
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
fn code(x: f64) -> u8 {
    (x.clamp(0., 1.) * 255.).round() as u8
}
fn rgb(case: &str, side: usize, u: f64, selected: bool) -> [u8; 4] {
    let n = direction(case, side, selected);
    let c = if lit(case) {
        let (nl, nv) = ((0.6 * n[0] + 0.8 * n[2]).max(0.), n[2]);
        let mut albedo = BASE;
        if textured(case) {
            let texel = TEXELS[1 - side].map(|v| f64::from(v) / 255.);
            let texel = if case == "texture-srgb" {
                texel.map(eotf)
            } else {
                texel
            };
            let vc = color(u);
            albedo = std::array::from_fn(|i| albedo[i] * vc[i] * texel[i]);
        }
        let spec = if case == "ggx-wedge" { 1. } else { 0. };
        let inv = (0.6_f64 * 0.6 + 1.8 * 1.8).sqrt().recip();
        let vh = 1.8 * inv;
        let nh = (n[0] * 0.6 * inv + n[2] * vh).clamp(0., 1.);
        let f = spec * (0.04 + 0.96 * (1. - vh).powi(5));
        let a2 = 0.0625;
        let d = a2 / (core::f64::consts::PI * (nh * nh * (a2 - 1.) + 1.).powi(2));
        let g = |x: f64| x / (x * (1. - 9. / 32.) + 9. / 32.);
        let reflection = f * d * g(nl) * g(nv) / (4. * nl * nv).max(0.0001);
        albedo.map(|a| oetf(2. * nl * ((1. - f) * a / core::f64::consts::PI + reflection)))
    } else {
        n.map(|v| v * 0.5 + 0.5)
    };
    let [r, g, b] = c.map(code);
    [r, g, b, 255]
}
pub fn check(case: &str, t: &SoftwareFramebuffer, requests: &[usize]) {
    for y in 0..64 {
        for x in 0..64 {
            let i = y * 64 + x;
            if let Some((draw, side, u, toward)) = panel(case, x, y) {
                assert_eq!(
                    t.pixels()[i],
                    rgb(case, side, u, requests.contains(&draw)),
                    "{case} color {x},{y}"
                );
                assert!(
                    (f64::from(t.depth()[i]) - depth(case, toward)).abs() <= 2e-6,
                    "{case} depth {x},{y}"
                );
            } else {
                assert_eq!(t.pixels()[i], [0, 0, 0, 255], "{case} clear {x},{y}");
                assert_eq!(t.depth()[i].to_bits(), 1_f32.to_bits());
            }
        }
    }
}
pub fn record(name: &str, w: usize, t: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R96_FLAT_SHADING_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let depth: Vec<u8> = t.depth().iter().flat_map(|v| v.to_le_bytes()).collect();
        let rgba: Vec<u8> = t.pixels().iter().flatten().copied().collect();
        std::fs::write(dir.join(format!("{name}-w{w}.depth")), depth).unwrap();
        std::fs::write(dir.join(format!("{name}-w{w}.rgba")), rgba).unwrap();
    }
}
