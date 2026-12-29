//! Independent R92 full-image indirect visibility and legacy controls.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, DirectionalLight, Draw, EnvironmentLighting, EnvironmentMap, Frame,
    IblData, Material, NodeShadows, ShadingModel, SoftwareFramebuffer, Texture, TextureFilter,
    TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: [u32; 2] = [64, 64];
const SENT: ([u8; 4], u32) = ([37, 19, 71, 43], 0x7fc0_2345);
const RED: [u8; 6] = [0, 85, 170, 255, 170, 85];
pub const CASES: [&str; 34] = [
    "diffuse-chart",
    "diffuse-quarter",
    "diffuse-half",
    "diffuse-three-quarter",
    "neutral-zero-strength",
    "neutral-white",
    "zero-red",
    "decoys",
    "complementary",
    "retained-complement",
    "flip",
    "quarter-turn",
    "wrap",
    "negative-tiny-repeat",
    "negative-tiny-mirror",
    "shared-ordinal",
    "hidden",
    "back",
    "budget",
    "perspective",
    "perspective-complement",
    "spec-front-smooth",
    "spec-mid-smooth",
    "spec-grazing-smooth",
    "spec-front-rough",
    "spec-grazing-rough",
    "spec-zero",
    "spec-unoccluded",
    "mixed",
    "direct-only",
    "emission-only",
    "diffuse-direct",
    "no-light",
    "hdr-constant",
];
pub fn perspective(c: &str) -> bool {
    matches!(c, "perspective" | "perspective-complement")
}
pub fn spec_only(c: &str) -> bool {
    c.starts_with("spec-") || c == "hdr-constant"
}
fn normal(c: &str) -> [f64; 3] {
    match c {
        "spec-mid-smooth" => [0.6, 0., 0.8],
        "spec-grazing-smooth" | "spec-grazing-rough" => [0.96, 0., 0.28],
        _ => [0., 0., 1.],
    }
}
fn bounds(panel: usize) -> [i32; 4] {
    let l = 8 + panel as i32 * 24;
    [l, 20, l + 24, 44]
}
fn mesh(c: &str, panel: usize, [l, t, r, b]: [i32; 4]) -> MeshData {
    let points = [
        (l, b, 0., 1.),
        (r, b, 1., 1.),
        (r, t, 1., 0.),
        (l, t, 0., 0.),
    ];
    let [nx, ny, nz] = normal(c).map(|v| v as f32);
    let vertices = points.map(|(x, y, u, v)| {
        let sx = x as f32 / 32. - 1.;
        let sy = 1. - y as f32 / 32.;
        let w = if u == 0. { 1.5 } else { 2.5 };
        Vertex {
            position: if perspective(c) {
                Vec3::new(sx * w, sy * w, -w)
            } else {
                Vec3::new(sx, sy, -2.)
            },
            normal: Vec3::new(nx, ny, nz),
            uv: match c {
                "perspective-complement" => [0.25; 2],
                "negative-tiny-repeat" | "negative-tiny-mirror" => [-1. / 1073741824., 0.25],
                _ => [u, v],
            },
        }
    });
    let indices = if c == "back" && panel == 0 {
        vec![0, 2, 1, 0, 3, 2]
    } else {
        vec![0, 1, 2, 0, 2, 3]
    };
    let mut m = MeshData::from_vertices(vertices.to_vec(), indices).unwrap();
    let other = points
        .map(|(_, _, u, v)| if perspective(c) { [u, v] } else { [1. - u, v] })
        .to_vec();
    if matches!(c, "complementary" | "perspective-complement") {
        m = m.with_uv1(other).unwrap();
    } else if c == "retained-complement" {
        m = m.with_uv1(vec![[0.25; 2]; 4]).unwrap();
        m.set_source_uv0(Some(other)).unwrap();
    }
    m
}
fn use_secondary(c: &str) -> bool {
    matches!(
        c,
        "complementary" | "retained-complement" | "perspective-complement"
    )
}
fn strength(c: &str) -> f32 {
    match c {
        "diffuse-quarter"
        | "spec-front-smooth"
        | "spec-mid-smooth"
        | "spec-grazing-smooth"
        | "spec-front-rough"
        | "spec-grazing-rough"
        | "mixed"
        | "hdr-constant"
        | "diffuse-direct" => 0.75,
        "diffuse-half" => 0.5,
        "diffuse-three-quarter" => 0.25,
        "neutral-zero-strength" => 0.,
        _ => 1.,
    }
}
fn red(c: &str, i: usize) -> u8 {
    if matches!(c, "neutral-white" | "spec-unoccluded") {
        255
    } else if matches!(
        c,
        "diffuse-quarter"
            | "diffuse-half"
            | "diffuse-three-quarter"
            | "zero-red"
            | "spec-zero"
            | "mixed"
            | "direct-only"
            | "emission-only"
            | "diffuse-direct"
            | "no-light"
    ) || spec_only(c)
    {
        0
    } else if perspective(c) {
        [85, 170][i]
    } else {
        RED[i]
    }
}
pub fn texture(c: &str) -> Texture {
    let [w, h] = if perspective(c) { [2, 1] } else { [3, 2] };
    let raw = (0..(w * h) as usize)
        .flat_map(|i| {
            let [g, b, a] = [
                [144, 11, 255],
                [255, 92, 0],
                [80, 231, 37],
                [0, 203, 11],
                [144, 7, 190],
                [80, 119, 83],
            ][i];
            if c == "decoys" {
                [red(c, i), 255 - g, 255 - b, 255 - a]
            } else {
                [red(c, i), g, b, a]
            }
        })
        .collect();
    let (u, v) = match c {
        "wrap" => (AddressMode::Repeat, AddressMode::Repeat),
        "negative-tiny-repeat" => (AddressMode::Repeat, AddressMode::ClampToEdge),
        "negative-tiny-mirror" => (AddressMode::MirrorRepeat, AddressMode::ClampToEdge),
        _ => (AddressMode::ClampToEdge, AddressMode::ClampToEdge),
    };
    Texture::new(w, h, raw)
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_filter(TextureFilter::Nearest)
        .with_address_modes(u, v)
        .with_secondary_uv(use_secondary(c))
}
fn transform(c: &str) -> TextureTransform {
    match c {
        "flip" => TextureTransform {
            offset: [1., 0.],
            scale: [-1., 1.],
            rotation: 0.,
        },
        "quarter-turn" => TextureTransform {
            offset: [1., 0.],
            scale: [1.; 2],
            rotation: core::f32::consts::FRAC_PI_2,
        },
        "wrap" => TextureTransform {
            offset: [0.5; 2],
            ..Default::default()
        },
        _ => TextureTransform::default(),
    }
}
fn albedo(c: &str) -> [f64; 3] {
    if spec_only(c) || c == "mixed" {
        [0.25, 0.5, 0.75]
    } else {
        [0.875, 0.5, 0.125]
    }
}
fn metal(c: &str) -> f64 {
    if spec_only(c) {
        1.
    } else if c == "mixed" {
        0.25
    } else {
        0.
    }
}
fn roughness(c: &str) -> f64 {
    f64::from(if c.ends_with("-rough") {
        0.75_f32
    } else if spec_only(c) {
        0.045_f32
    } else {
        0.5_f32
    })
}
fn specular(c: &str) -> f64 {
    if spec_only(c) || c == "mixed" { 1. } else { 0. }
}
fn emitted(c: &str) -> [f64; 3] {
    if c == "emission-only" || c == "diffuse-direct" {
        [0.0625, 0.125, 0.25]
    } else {
        [0.; 3]
    }
}
fn direct_scale(c: &str) -> f64 {
    if matches!(c, "direct-only" | "diffuse-direct") {
        0.25
    } else {
        0.
    }
}
fn radiant(c: &str) -> [f64; 3] {
    if spec_only(c) || c == "mixed" {
        [1., 0.75, 0.5]
    } else {
        [0.; 3]
    }
}
fn l00(c: &str) -> [f64; 3] {
    if spec_only(c) || matches!(c, "direct-only" | "emission-only" | "no-light") {
        [0.; 3]
    } else {
        [2., 1., 0.5]
    }
}
fn make_ibl(c: &str) -> IblData {
    let rgb = radiant(c).map(|v| v as f32);
    let mut coeff = [[0.; 3]; 9];
    coeff[0] = l00(c).map(|v| v as f32);
    let map = if c == "hdr-constant" {
        EnvironmentMap::EquirectangularHdr {
            width: 2,
            height: 2,
            data: rgb.repeat(4).into(),
        }
    } else {
        EnvironmentMap::ProceduralSky {
            zenith: rgb,
            horizon: rgb,
            ground: rgb,
        }
    };
    IblData {
        map,
        intensity: 1.,
        sh9: EnvironmentLighting {
            sh_coefficients: coeff,
            intensity: 1.,
        },
    }
}
fn base_frame(c: &str) -> Frame {
    let p = if perspective(c) {
        let mut p = Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1., 1., 3.).unwrap();
        p.elements[0] = 1.;
        p.elements[5] = 1.;
        p
    } else {
        Mat4::orthographic_rh_zo(-1., 1., -1., 1., 1., 3.).unwrap()
    };
    let mut f = Frame::new_with_camera(Mat4::IDENTITY, p, Vec3::ZERO);
    f.clear = [0.; 4];
    f.ambient = [0.; 3];
    f.sun.color = [0.; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.environment = Some(make_ibl(c));
    f.csm = None;
    f.layer_mask = 1;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = 0.;
    if direct_scale(c) > 0. {
        f.lights.directionals.push(DirectionalLight {
            direction: Vec3::Z,
            color: [1.; 3],
            intensity: core::f32::consts::PI * direct_scale(c) as f32,
        });
    }
    f
}
fn material(c: &str, source: Arc<Texture>) -> Material {
    let [r, g, b] = albedo(c).map(|v| v as f32);
    Material {
        base_color: [r, g, b, 1.],
        metallic: metal(c) as f32,
        roughness: roughness(c) as f32,
        specular: specular(c) as f32,
        ior: 1.5,
        emissive: emitted(c).map(|v| v as f32),
        shading_model: if c == "mixed" {
            ShadingModel::Physical
        } else {
            ShadingModel::Standard
        },
        occlusion_texture: Some(source),
        occlusion_strength: strength(c),
        occlusion_uv: transform(c),
        ..Default::default()
    }
}
fn push(scene: &mut Scene, f: &mut Frame, m: MeshData, mat: Material, layer: u32) {
    let node = scene
        .add_root(Node::new("R92 IBL authored occlusion"))
        .unwrap();
    f.draws.push(
        Draw::new(node, Arc::new(m), Arc::new(mat), Mat4::IDENTITY)
            .unwrap()
            .with_layer_mask(layer)
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            }),
    );
}
pub struct Chart {
    pub frame: Frame,
    pub ordinals: Vec<usize>,
}
pub fn chart(c: &str) -> Chart {
    let mut f = base_frame(c);
    let mut scene = Scene::new();
    let source = Arc::new(texture(c));
    let first = if perspective(c) {
        [24, 24, 40, 40]
    } else {
        bounds(0)
    };
    push(
        &mut scene,
        &mut f,
        mesh(c, 0, first),
        material(c, source.clone()),
        2,
    );
    push(
        &mut scene,
        &mut f,
        mesh(c, 0, first),
        material(c, source.clone()),
        1,
    );
    if !perspective(c) {
        if c == "shared-ordinal" {
            let mut draw = f.draws[1].clone();
            draw.set_model(Mat4::from_translation(Vec3::new(0.75, 0., 0.)))
                .unwrap();
            assert!(Arc::ptr_eq(&draw.material, &f.draws[1].material));
            assert!(Arc::ptr_eq(&draw.mesh, &f.draws[1].mesh));
            f.draws.push(draw);
        } else {
            push(
                &mut scene,
                &mut f,
                mesh(c, 1, bounds(1)),
                material(c, source),
                1,
            );
        }
    }
    let mut ordinals = match c {
        "hidden" => vec![0],
        "shared-ordinal" => vec![1],
        _ if perspective(c) => vec![1],
        _ => vec![1, 2],
    };
    if c == "budget" {
        ordinals.push(0);
        for _ in 0..253 {
            ordinals.push(f.draws.len());
            f.draws.push(f.draws[0].clone());
        }
        ordinals.reverse();
        assert_eq!(ordinals.len(), 256);
    }
    f.validate().unwrap();
    Chart { frame: f, ordinals }
}

// Frozen independent math: no call to an IBL visibility implementation.
fn nearest(u: f64, size: usize, mode: u8) -> usize {
    let q = match mode {
        1 => u - u.floor(),
        2 => {
            let v = u - 2. * (u / 2.).floor();
            v.min(2. - v)
        }
        _ => u.clamp(0., 1.),
    };
    ((q * size as f64) as usize).min(size - 1)
}
fn ao(c: &str, p: usize, x: f64, y: f64) -> f64 {
    let (mut u, mut v) = if perspective(c) {
        let s = (x - 24.) / 16.;
        (3. * s / (5. - 2. * s), 0.5)
    } else if matches!(c, "negative-tiny-repeat" | "negative-tiny-mirror") {
        (-2_f64.powi(-30), 0.25)
    } else {
        ((x - (8. + 24. * p as f64)) / 24., (y - 20.) / 24.)
    };
    if matches!(c, "complementary" | "retained-complement" | "flip") {
        u = 1. - u;
    }
    if c == "quarter-turn" {
        (u, v) = (1. - v, u);
    }
    if c == "wrap" {
        u += 0.5;
        v += 0.5;
    }
    let mode = match c {
        "wrap" | "negative-tiny-repeat" => 1,
        "negative-tiny-mirror" => 2,
        _ => 0,
    };
    let (width, height) = if perspective(c) { (2, 1) } else { (3, 2) };
    let q = f64::from(red(
        c,
        nearest(u, width, mode) + width * nearest(v, height, u8::from(c == "wrap")),
    )) / 255.;
    1. + f64::from(strength(c)) * (q - 1.)
}
fn multi(v: f64, c: f64) -> f64 {
    if v == 0. || v == 1. {
        return v;
    }
    let polynomial =
        ((v * (2.0404 * c - 0.3324) + (0.6417 - 4.7951 * c)) * v + (2.7552 * c + 0.6903)) * v;
    v.max(polynomial).min(1.)
}
fn spec_visibility(n: f64, a: f64, r: f64) -> f64 {
    if a == 0. || a == 1. {
        return a;
    }
    ((n + a).powf(2_f64.powf(-16. * r - 1.)) - 1. + a).clamp(0., 1.)
}
// Independent quadrature from six-bit radical inverse, not the product table.
fn cell(row: usize, col: usize) -> [f64; 2] {
    let r = ((row as f64 + 0.5) / 64.).max(0.02);
    let nv = ((col as f64 + 0.5) / 64.).max(0.01);
    let side = (1. - nv * nv).sqrt();
    let k = r * r * 0.5;
    let open = |x: f64| x / (x * (1. - k) + k).max(1e-5);
    let mut sum = [0.; 2];
    for j in 0_u32..64 {
        let u = (0..6)
            .map(|bit| f64::from((j >> bit) & 1) * 2_f64.powi(-bit - 1))
            .sum::<f64>();
        let z2 = (1. - u) / (1. + (r.powi(4) - 1.) * u);
        let z = z2.max(0.).sqrt();
        let hx = (core::f64::consts::TAU * f64::from(j) / 64.).cos() * (1. - z2).max(0.).sqrt();
        let vh = (side * hx + nv * z).max(0.);
        let nl = 2. * vh * z - nv;
        if nl > 0. {
            let weight = open(nv) * open(nl) * vh / (z * nv).max(1e-5);
            let g = (1. - vh).powi(5);
            sum[0] += (1. - g) * weight;
            sum[1] += g * weight;
        }
    }
    sum.map(|v| v / 64.)
}
fn split(n: f64, r: f64) -> [f64; 2] {
    let pos = |v: f64| {
        let f = (v * 64. - 0.5).clamp(0., 63.);
        let i = (f as usize).min(62);
        (i, f - i as f64)
    };
    let (x, tx) = pos(n);
    let (y, ty) = pos(r);
    let q = [
        cell(y, x),
        cell(y, x + 1),
        cell(y + 1, x),
        cell(y + 1, x + 1),
    ];
    std::array::from_fn(|i| {
        (q[0][i] * (1. - tx) + q[1][i] * tx) * (1. - ty) + (q[2][i] * (1. - tx) + q[3][i] * tx) * ty
    })
}
fn fresnel0(c: &str, i: usize) -> f64 {
    0.04 * specular(c) * (1. - metal(c)) + albedo(c)[i] * metal(c)
}
fn linear(c: &str, p: usize, x: f64, y: f64, explicit: bool) -> [f64; 3] {
    let a = ao(c, p, x, y);
    let enabled = explicit && c != "hidden" && (c != "shared-ordinal" || p == 0);
    let nv = normal(c)[2];
    let rough = roughness(c);
    let m = metal(c);
    let f90 = specular(c) * (1. - m) + m;
    let g = (1. - nv).powi(5);
    let [factor, summand] = if specular(c) > 0. || m > 0. {
        split(nv, rough)
    } else {
        [0.; 2]
    };
    std::array::from_fn(|i| {
        let al = albedo(c)[i];
        let f0 = fresnel0(c, i);
        let f = f0 + ((f90 * (1. - rough)).max(f0) - f0) * g;
        let diffuse = (1. - f) * (1. - m) * l00(c)[i] * 0.282095 * al;
        let reflection = radiant(c)[i] * (f * factor + f90 * summand);
        let indirect = if enabled {
            diffuse * multi(a, al * (1. - m))
                + reflection * multi(spec_visibility(nv, a, rough), f0)
        } else {
            (diffuse + reflection) * a
        };
        indirect + al * direct_scale(c) + emitted(c)[i]
    })
}
fn code(x: f64) -> u8 {
    let s = if x <= 0.0031308 {
        12.92 * x
    } else {
        1.055 * x.powf(1. / 2.4) - 0.055
    };
    (s.clamp(0., 1.) * 255.).round() as u8
}
pub fn changed(c: &str) -> bool {
    !matches!(
        c,
        "neutral-zero-strength"
            | "neutral-white"
            | "zero-red"
            | "hidden"
            | "negative-tiny-mirror"
            | "spec-zero"
            | "spec-unoccluded"
            | "direct-only"
            | "emission-only"
            | "no-light"
    )
}
pub fn check(t: &SoftwareFramebuffer, c: &str, explicit: bool) {
    for y in 0..64 {
        for x in 0..64 {
            let i = y * 64 + x;
            let panel = usize::from(x >= 32);
            let inside = if perspective(c) {
                (24..40).contains(&x) && (24..40).contains(&y)
            } else {
                (8..56).contains(&x) && (20..44).contains(&y) && (c != "back" || panel != 0)
            };
            if !inside {
                assert_eq!(t.pixels()[i], [0; 4], "{c} clear {x} {y}");
                assert_eq!(t.depth()[i].to_bits(), 1_f32.to_bits());
                continue;
            }
            let [r, g, b] = linear(c, panel, x as f64 + 0.5, y as f64 + 0.5, explicit).map(code);
            assert_eq!(
                t.pixels()[i],
                [r, g, b, 255],
                "{c} {x} {y}, corrected={explicit}"
            );
            if perspective(c) {
                let z = 0.5 + 0.4 * (x as f64 + 0.5 - 24.) / 16.;
                assert!((f64::from(t.depth()[i]) - z).abs() < 2e-7);
            } else {
                assert_eq!(t.depth()[i].to_bits(), 0.5_f32.to_bits());
            }
        }
    }
}
pub fn baked(c: &str) -> Frame {
    assert!(!perspective(c));
    let mut f = base_frame(c);
    f.environment = None;
    f.lights.directionals.clear();
    let mut scene = Scene::new();
    for p in 0..2 {
        if c == "back" && p == 0 {
            continue;
        }
        let [l, t, _, _] = bounds(p);
        for y in 0..6 {
            for x in 0..6 {
                let (x, y) = (l + x * 4, t + y * 4);
                let [r, g, b] = linear(c, p, f64::from(x) + 2., f64::from(y) + 2., true)
                    .map(|v| v.clamp(0., 1.) as f32);
                push(
                    &mut scene,
                    &mut f,
                    mesh(c, p, [x, y, x + 4, y + 4]),
                    Material {
                        base_color: [r, g, b, 1.],
                        unlit: true,
                        ..Default::default()
                    },
                    1,
                );
            }
        }
    }
    f.validate().unwrap();
    f
}
pub fn physical_baked(c: &str) -> Option<Frame> {
    if !matches!(c, "diffuse-quarter" | "spec-grazing-smooth") {
        return None;
    }
    let mut f = chart(c).frame;
    for d in &mut f.draws {
        Arc::make_mut(&mut d.material).occlusion_texture = None;
    }
    let env = f.environment.as_mut().unwrap();
    let a = 0.25;
    if c == "diffuse-quarter" {
        for (i, coefficient) in env.sh9.sh_coefficients[0].iter_mut().enumerate() {
            *coefficient = (l00(c)[i] * multi(a, albedo(c)[i])) as f32;
        }
    } else {
        let s = spec_visibility(normal(c)[2], a, roughness(c));
        let rgb = std::array::from_fn(|i| (radiant(c)[i] * multi(s, fresnel0(c, i))) as f32);
        env.map = EnvironmentMap::ProceduralSky {
            zenith: rgb,
            horizon: rgb,
            ground: rgb,
        };
    }
    f.validate().unwrap();
    Some(f)
}
pub fn no_ibl() -> Frame {
    let mut f = chart("diffuse-chart").frame;
    f.environment = None;
    f.ambient = [0.25; 3];
    f.validate().unwrap();
    f
}
pub fn ordinary(frame: &Frame, w: usize) -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    t.render_with_workers(frame, w).unwrap();
    t
}
pub fn exact_depth(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert_eq!((a.width(), a.height()), (b.width(), b.height()));
    assert!(
        a.depth()
            .iter()
            .zip(b.depth())
            .all(|(a, b)| a.to_bits() == b.to_bits())
    );
}
pub fn exact(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert_eq!(a.pixels(), b.pixels());
    exact_depth(a, b);
}
pub fn sentinel() -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    t.clear(SENT.0, f32::from_bits(SENT.1));
    t
}
pub fn unchanged(t: &SoftwareFramebuffer) {
    assert!(t.pixels().iter().all(|c| *c == SENT.0));
    assert!(t.depth().iter().all(|v| v.to_bits() == SENT.1));
}
pub fn record(label: &str, w: usize, t: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R92_IBL_OCCLUSION_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let depth: Vec<u8> = t
            .depth()
            .iter()
            .flat_map(|v| v.to_bits().to_le_bytes())
            .collect();
        std::fs::write(dir.join(format!("{label}-w{w}.rgba")), t.rgba8()).unwrap();
        std::fs::write(dir.join(format!("{label}-w{w}.depth")), depth).unwrap();
    }
}
