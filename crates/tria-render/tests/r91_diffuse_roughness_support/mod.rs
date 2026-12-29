//! Independent direct EON and old GGX/legacy diffuse equations, complete attachments.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, DirectionalLight, Draw, Frame, IblData, Material, NodeShadows,
    ShadingModel, SoftwareFramebuffer, Sun, Texture, TextureFilter, TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: [u32; 2] = [64, 64];
const SENTINEL: ([u8; 4], u32) = ([37, 19, 71, 43], 0x7fc0_2345);
const TEXELS: [[u8; 4]; 6] = [
    [0, 144, 11, 255],
    [85, 255, 92, 0],
    [170, 80, 231, 37],
    [255, 0, 203, 11],
    [170, 144, 7, 190],
    [85, 80, 119, 83],
];
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Case {
    Chart,
    Front,
    NegativeS,
    ScalarZero,
    ScalarNegativeZero,
    ScalarQuarter,
    ScalarHalf,
    ScalarThreeQuarter,
    ScalarOne,
    ScalarTiny,
    ScalarEpsilon,
    ScalarAboveEpsilon,
    RedZero,
    Fractional,
    Decoys,
    Complementary,
    RetainedComplement,
    SourceView,
    Flip,
    QuarterTurn,
    Wrap,
    NegativeTinyRepeat,
    NegativeTinyMirror,
    Perspective,
    PerspectiveComplement,
    SharedOrdinal,
    Hidden,
    Back,
    Budget,
    NonzeroSpec,
    FullMetal,
    SpecOnly,
    SpecWide,
    NoLight,
    SunDirectionals,
    UnboundCoat,
}
pub const CASES: [Case; 36] = [
    Case::Chart,
    Case::Front,
    Case::NegativeS,
    Case::ScalarZero,
    Case::ScalarNegativeZero,
    Case::ScalarQuarter,
    Case::ScalarHalf,
    Case::ScalarThreeQuarter,
    Case::ScalarOne,
    Case::ScalarTiny,
    Case::ScalarEpsilon,
    Case::ScalarAboveEpsilon,
    Case::RedZero,
    Case::Fractional,
    Case::Decoys,
    Case::Complementary,
    Case::RetainedComplement,
    Case::SourceView,
    Case::Flip,
    Case::QuarterTurn,
    Case::Wrap,
    Case::NegativeTinyRepeat,
    Case::NegativeTinyMirror,
    Case::Perspective,
    Case::PerspectiveComplement,
    Case::SharedOrdinal,
    Case::Hidden,
    Case::Back,
    Case::Budget,
    Case::NonzeroSpec,
    Case::FullMetal,
    Case::SpecOnly,
    Case::SpecWide,
    Case::NoLight,
    Case::SunDirectionals,
    Case::UnboundCoat,
];
pub fn name(case: Case) -> &'static str {
    match case {
        Case::Chart => "chart",
        Case::Front => "front",
        Case::NegativeS => "negative-s",
        Case::ScalarZero => "scalar-zero",
        Case::ScalarNegativeZero => "scalar-negative-zero",
        Case::ScalarQuarter => "scalar-quarter",
        Case::ScalarHalf => "scalar-half",
        Case::ScalarThreeQuarter => "scalar-three-quarter",
        Case::ScalarOne => "scalar-one",
        Case::ScalarTiny => "scalar-tiny",
        Case::ScalarEpsilon => "scalar-epsilon",
        Case::ScalarAboveEpsilon => "scalar-above-epsilon",
        Case::RedZero => "red-zero",
        Case::Fractional => "fractional",
        Case::Decoys => "decoys",
        Case::Complementary => "complementary",
        Case::RetainedComplement => "retained-complement",
        Case::SourceView => "source-view",
        Case::Flip => "flip",
        Case::QuarterTurn => "quarter-turn",
        Case::Wrap => "wrap",
        Case::NegativeTinyRepeat => "negative-tiny-repeat",
        Case::NegativeTinyMirror => "negative-tiny-mirror",
        Case::Perspective => "perspective",
        Case::PerspectiveComplement => "perspective-complement",
        Case::SharedOrdinal => "shared-ordinal",
        Case::Hidden => "hidden",
        Case::Back => "back",
        Case::Budget => "budget",
        Case::NonzeroSpec => "nonzero-spec",
        Case::FullMetal => "full-metal",
        Case::SpecOnly => "spec-only",
        Case::SpecWide => "spec-wide",
        Case::NoLight => "no-light",
        Case::SunDirectionals => "sun-directionals",
        Case::UnboundCoat => "unbound-coat",
    }
}
#[derive(Clone, Copy)]
pub struct Map {
    pub complementary: bool,
    pub transform: TextureTransform,
}
#[derive(Clone, Copy)]
pub struct Request {
    pub index: usize,
    pub roughness: f32,
    pub map: Option<Map>,
}
pub struct Chart {
    pub frame: Frame,
    pub source: Texture,
    pub requests: Vec<Request>,
}
fn perspective(c: Case) -> bool {
    matches!(c, Case::Perspective | Case::PerspectiveComplement)
}
pub fn has_baked(c: Case) -> bool {
    !perspective(c)
}
pub fn unchanged_case(c: Case) -> bool {
    matches!(
        c,
        Case::FullMetal | Case::Hidden | Case::NoLight | Case::SpecOnly | Case::SpecWide
    )
}
fn rect(panel: usize) -> [i32; 4] {
    [8 + panel as i32 * 24, 20, 32 + panel as i32 * 24, 44]
}
fn normal(case: Case, panel: usize) -> [f64; 3] {
    if matches!(
        case,
        Case::Front | Case::FullMetal | Case::SpecOnly | Case::SpecWide | Case::NonzeroSpec
    ) || perspective(case)
        || (case == Case::UnboundCoat && panel == 1)
    {
        [0., 0., 1.]
    } else {
        [0.6, 0., 0.8]
    }
}
fn light_direction(case: Case) -> [f64; 3] {
    if case == Case::NegativeS {
        [0.8, 0., 0.6]
    } else {
        [0., 0., 1.]
    }
}
fn mesh(case: Case, panel: usize, bounds: [i32; 4]) -> MeshData {
    let [l, t, r, b] = bounds;
    let points = [
        (l, b, 0., 1.),
        (r, b, 1., 1.),
        (r, t, 1., 0.),
        (l, t, 0., 0.),
    ];
    let [nx, ny, nz] = normal(case, panel).map(|v| v as f32);
    let vertices = points.map(|(x, y, u, v)| {
        let sx = x as f32 / 32. - 1.;
        let sy = 1. - y as f32 / 32.;
        let w = if u == 0. { 1.5 } else { 2.5 };
        Vertex {
            position: if perspective(case) {
                Vec3::new(sx * w, sy * w, -w)
            } else {
                Vec3::new(sx, sy, -2.)
            },
            normal: Vec3::new(nx, ny, nz),
            uv: match case {
                Case::PerspectiveComplement => [0.25; 2],
                Case::NegativeTinyRepeat | Case::NegativeTinyMirror => [-1. / 1073741824., 0.25],
                _ => [u, v],
            },
        }
    });
    let indices = if case == Case::Back && panel == 0 {
        vec![0, 2, 1, 0, 3, 2]
    } else {
        vec![0, 1, 2, 0, 2, 3]
    };
    let mut mesh = MeshData::from_vertices(vertices.to_vec(), indices).unwrap();
    let comp = points
        .map(|(_, _, u, v)| {
            if perspective(case) {
                [u, v]
            } else {
                [1. - u, v]
            }
        })
        .to_vec();
    if matches!(case, Case::Complementary | Case::PerspectiveComplement) {
        mesh = mesh.with_uv1(comp).unwrap();
    } else if case == Case::RetainedComplement {
        mesh = mesh.with_uv1(vec![[0.25; 2]; 4]).unwrap();
        mesh.set_source_uv0(Some(comp)).unwrap();
    }
    mesh
}
fn dimensions(case: Case) -> [u32; 2] {
    if perspective(case) { [2, 1] } else { [3, 2] }
}
fn texel(case: Case, i: usize) -> [u8; 4] {
    let mut p = if perspective(case) {
        [[0, 144, 11, 0], [255, 80, 222, 255]][i]
    } else {
        TEXELS[i]
    };
    if case == Case::Decoys {
        p[1] = 255 - p[1];
        p[2] = 255 - p[2];
        p[3] = 255 - p[3];
    }
    if case == Case::RedZero {
        p[0] = 0;
    }
    p
}
fn address(case: Case) -> [AddressMode; 2] {
    match case {
        Case::Wrap => [AddressMode::Repeat; 2],
        Case::NegativeTinyRepeat => [AddressMode::Repeat, AddressMode::ClampToEdge],
        Case::NegativeTinyMirror => [AddressMode::MirrorRepeat, AddressMode::ClampToEdge],
        _ => [AddressMode::ClampToEdge; 2],
    }
}
fn texture(case: Case) -> Texture {
    let [w, h] = dimensions(case);
    let rgba = (0..(w * h) as usize).flat_map(|i| texel(case, i)).collect();
    let [u, v] = address(case);
    Texture::new(w, h, rgba)
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_filter(TextureFilter::Nearest)
        .with_address_modes(u, v)
        .with_secondary_uv(case == Case::SourceView)
}
fn scalar(case: Case) -> Option<f32> {
    Some(match case {
        Case::ScalarZero => 0.,
        Case::ScalarNegativeZero => -0.,
        Case::ScalarQuarter => 0.25,
        Case::ScalarHalf => 0.5,
        Case::ScalarThreeQuarter => 0.75,
        Case::ScalarOne => 1.,
        Case::ScalarTiny => 1. / 1073741824.,
        Case::ScalarEpsilon => 1e-7,
        Case::ScalarAboveEpsilon => f32::from_bits(1e-7_f32.to_bits() + 1),
        _ => return None,
    })
}
fn request(index: usize, case: Case) -> Request {
    let map = scalar(case).is_none().then_some(Map {
        complementary: matches!(
            case,
            Case::Complementary | Case::RetainedComplement | Case::PerspectiveComplement
        ),
        transform: match case {
            Case::Flip => TextureTransform {
                offset: [1., 0.],
                scale: [-1., 1.],
                rotation: 0.,
            },
            Case::QuarterTurn => TextureTransform {
                offset: [1., 0.],
                scale: [1., 1.],
                rotation: core::f32::consts::FRAC_PI_2,
            },
            Case::Wrap => TextureTransform {
                offset: [0.5; 2],
                ..Default::default()
            },
            _ => TextureTransform::default(),
        },
    });
    Request {
        index,
        roughness: scalar(case).unwrap_or(if case == Case::Fractional { 0.75 } else { 1. }),
        map,
    }
}
fn base_frame(case: Case) -> Frame {
    let projection = if perspective(case) {
        let mut p = Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1., 1., 3.).unwrap();
        p.elements[0] = 1.;
        p.elements[5] = 1.;
        p
    } else {
        Mat4::orthographic_rh_zo(-1., 1., -1., 1., 1., 3.).unwrap()
    };
    let mut f = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    f.clear = [0.; 4];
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
    let [x, y, z] = light_direction(case).map(|v| v as f32);
    let direction = Vec3::new(x, y, z);
    let pi = core::f32::consts::PI;
    if case == Case::SunDirectionals {
        f.sun = Sun {
            direction,
            color: [pi * 0.25, pi * 0.5, pi * 0.125],
        };
        f.lights.sun = Some(f.sun);
        for color in [[0.5, 0.125, 0.25], [0.25, 0.125, 0.125]] {
            f.lights.directionals.push(DirectionalLight {
                direction,
                color,
                intensity: pi,
            });
        }
    } else if case != Case::NoLight {
        f.lights.directionals.push(DirectionalLight {
            direction,
            color: [1.; 3],
            intensity: pi,
        });
    }
    f
}
fn material(case: Case, panel: usize) -> Material {
    let coat = case == Case::UnboundCoat && panel == 1;
    let pure_spec = matches!(case, Case::SpecOnly | Case::SpecWide);
    Material {
        base_color: if coat || pure_spec {
            [0., 0., 0., 1.]
        } else if case == Case::FullMetal {
            [0.0625, 0.03125, 0.015625, 1.]
        } else if case == Case::NonzeroSpec {
            [0.25, 0.125, 0.0625, 1.]
        } else {
            [0.5, 0.25, 0.125, 1.]
        },
        metallic: if case == Case::FullMetal {
            1.
        } else if case == Case::NonzeroSpec {
            0.125
        } else {
            0.
        },
        roughness: if case == Case::SpecWide { 0.75 } else { 0.5 },
        specular: if pure_spec || matches!(case, Case::FullMetal | Case::NonzeroSpec) {
            1.
        } else {
            0.
        },
        ior: 1.5,
        clearcoat: if coat { 0.25 } else { 0. },
        clearcoat_roughness: 0.5,
        shading_model: ShadingModel::Physical,
        ..Default::default()
    }
}
fn push(scene: &mut Scene, f: &mut Frame, m: MeshData, mat: Material, layer: u32) {
    let node = scene
        .add_root(Node::new("R91 diffuse roughness chart"))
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
pub fn chart(case: Case) -> Chart {
    let mut f = base_frame(case);
    let mut scene = Scene::new();
    let bounds = if perspective(case) {
        [24, 24, 40, 40]
    } else {
        rect(0)
    };
    push(
        &mut scene,
        &mut f,
        mesh(case, 0, bounds),
        material(case, 0),
        2,
    );
    push(
        &mut scene,
        &mut f,
        mesh(case, 0, bounds),
        material(case, 0),
        1,
    );
    if !perspective(case) {
        if case == Case::SharedOrdinal {
            let mut draw = f.draws[1].clone();
            draw.set_model(Mat4::from_translation(Vec3::new(0.75, 0., 0.)))
                .unwrap();
            assert!(Arc::ptr_eq(&draw.mesh, &f.draws[1].mesh));
            assert!(Arc::ptr_eq(&draw.material, &f.draws[1].material));
            f.draws.push(draw);
        } else {
            push(
                &mut scene,
                &mut f,
                mesh(case, 1, rect(1)),
                material(case, 1),
                1,
            );
        }
    }
    let mut requests = match case {
        Case::Hidden => vec![request(0, case)],
        Case::SharedOrdinal | Case::UnboundCoat => vec![request(1, case)],
        _ if perspective(case) => vec![request(1, case)],
        _ => vec![request(1, case), request(2, case)],
    };
    if case == Case::Budget {
        requests.push(request(0, case));
        for _ in 0..253 {
            requests.push(request(f.draws.len(), case));
            f.draws.push(f.draws[0].clone());
        }
        requests.reverse();
        assert_eq!(requests.len(), 256);
    }
    f.validate().unwrap();
    Chart {
        frame: f,
        source: texture(case),
        requests,
    }
}
// Pure independent geometry, nearest addressing and upstream direct diffuse math.
// Do not call the renderer's Texture::sample, transform or lobe formulas.
fn index(value: f64, n: u32, mode: AddressMode) -> usize {
    let q = match mode {
        AddressMode::Repeat => value - value.floor(),
        AddressMode::MirrorRepeat => {
            let x = value - 2. * (value / 2.).floor();
            x.min(2. - x)
        }
        AddressMode::ClampToEdge => value.clamp(0., 1.),
    };
    ((q * f64::from(n)).floor() as usize).min(n as usize - 1)
}
fn diffuse_roughness(case: Case, panel: usize, x: f64, y: f64) -> f64 {
    if let Some(v) = scalar(case) {
        return f64::from(v);
    }
    let (mut u, mut v) = if perspective(case) {
        let s = (x - 24.) / 16.;
        (3. * s / (5. - 2. * s), 0.5)
    } else {
        ((x - (8. + 24. * panel as f64)) / 24., (y - 20.) / 24.)
    };
    if matches!(
        case,
        Case::Complementary | Case::RetainedComplement | Case::Flip
    ) {
        u = 1. - u;
    }
    if case == Case::QuarterTurn {
        (u, v) = (1. - v, u);
    }
    if case == Case::Wrap {
        u += 0.5;
        v += 0.5;
    }
    if matches!(case, Case::NegativeTinyRepeat | Case::NegativeTinyMirror) {
        u = -1. / 1073741824.;
        v = 0.25;
    }
    let [w, h] = dimensions(case);
    let [a, b] = address(case);
    let red = texel(case, index(u, w, a) + w as usize * index(v, h, b))[0];
    (if case == Case::Fractional { 0.75 } else { 1. }) * f64::from(red) / 255.
}
fn mapped(case: Case, panel: usize) -> bool {
    case != Case::Hidden && (panel == 0 || !matches!(case, Case::SharedOrdinal | Case::UnboundCoat))
}
fn dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a.into_iter().zip(b).map(|(x, y)| x * y).sum()
}
fn unit(v: [f64; 3]) -> [f64; 3] {
    let n = dot(v, v).sqrt();
    v.map(|x| x / n)
}
fn directional_albedo(mu: f64, r: f64, a: f64) -> f64 {
    let m = 1. - mu;
    let p = m * (0.0571085289 + m * (0.491881867 + m * (-0.332181442 + m * 0.0714429953)));
    a * (1. + r * p)
}
fn diffuse(rho: f64, r: f64, nl: f64, nv: f64, lv: f64, explicit: bool) -> f64 {
    let pi = core::f64::consts::PI;
    let s = lv - nl * nv;
    let a = 1. / (1. + (0.5 - 2. / (3. * pi)) * r);
    if explicit {
        if r <= 1e-7 {
            return rho / pi;
        }
        let q = if s > 0. { s / nl.max(nv).max(1e-7) } else { s };
        let avg = a * (1. + (2. / 3. - 28. / (15. * pi)) * r);
        let rho2 = rho * rho * avg / (1. - rho * (1. - avg)).max(1e-7);
        let multi = rho2 / (pi * (1. - avg).max(1e-7))
            * (1. - directional_albedo(nv, r, a)).max(1e-7)
            * (1. - directional_albedo(nl, r, a)).max(1e-7);
        rho * a * (1. + r * q) / pi + multi
    } else {
        let q = if s > 0. { s / nl.max(nv).max(1e-4) } else { s };
        rho * (a * (1. + r * q) / pi + rho * (1. - a) * 0.35 / pi)
    }
}
fn linear(case: Case, panel: usize, x: f64, y: f64, explicit: bool) -> [f64; 3] {
    let pi = core::f64::consts::PI;
    let m = material(case, panel);
    let n = normal(case, panel);
    let v = if perspective(case) {
        unit([1. - x / 32., y / 32. - 1., 1.])
    } else {
        [0., 0., 1.]
    };
    let l = light_direction(case);
    let h = unit(std::array::from_fn(|i| l[i] + v[i]));
    let nl = dot(n, l).clamp(0., 1.);
    let nv = dot(n, v).clamp(0.0001, 1.);
    let lv = dot(l, v);
    let nh = dot(n, h).clamp(0., 1.);
    let vh = dot(v, h).clamp(0., 1.);
    let r = f64::from(m.roughness);
    let a2 = r.powi(4);
    let k = (r + 1.).powi(2) / 8.;
    let d = a2 / (pi * (nh * nh * (a2 - 1.) + 1.).powi(2));
    let g = nl / (nl * (1. - k) + k) * nv / (nv * (1. - k) + k);
    let spec = d * g / (4. * nl * nv).max(0.0001);
    let metal = f64::from(m.metallic);
    let strength = f64::from(m.specular);
    let f90 = strength * (1. - metal) + metal;
    let explicit = explicit && mapped(case, panel);
    let rd = if explicit {
        diffuse_roughness(case, panel, x, y)
    } else {
        r
    };
    let radiance = if case == Case::NoLight {
        [0.; 3]
    } else if case == Case::SunDirectionals {
        [1., 0.75, 0.5]
    } else {
        [1.; 3]
    };
    let coat = f64::from(m.clearcoat);
    let fcc = 0.04 + 0.96 * (1. - vh).powi(5);
    let cc =
        coat * (1. / 16.) / (pi * (nh * nh * (1. / 16. - 1.) + 1.).powi(2)).max(1e-5) * fcc * 0.25;
    std::array::from_fn(|i| {
        let rho = f64::from(m.base_color[i]);
        let f0 = 0.04 * strength * (1. - metal) + rho * metal;
        let fresnel = f0 + (f90 - f0) * (1. - vh).powi(5);
        let diff = diffuse(rho, rd, nl, nv, lv, explicit)
            * (1. - metal)
            * if explicit { 1. - fresnel } else { 1. };
        ((diff + spec * fresnel) * (1. - coat * fcc) + cc) * nl * pi * radiance[i]
    })
}
fn code(x: f64) -> u8 {
    let v = if x <= 0.0031308 {
        12.92 * x
    } else {
        1.055 * x.powf(1. / 2.4) - 0.055
    };
    (v.clamp(0., 1.) * 255.).round() as u8
}
fn rgb(case: Case, panel: usize, x: f64, y: f64, explicit: bool) -> [u8; 4] {
    let [r, g, b] = linear(case, panel, x, y, explicit).map(code);
    [r, g, b, 255]
}
pub fn check(target: &SoftwareFramebuffer, case: Case, explicit: bool) {
    for y in 0..64 {
        for x in 0..64 {
            let i = y * 64 + x;
            let panel = usize::from(x >= 32);
            let inside = if perspective(case) {
                (24..40).contains(&x) && (24..40).contains(&y)
            } else {
                (8..56).contains(&x) && (20..44).contains(&y) && (case != Case::Back || panel != 0)
            };
            if !inside {
                assert_eq!(target.pixels()[i], [0; 4], "{} clear ({x},{y})", name(case));
                assert_eq!(target.depth()[i].to_bits(), 1.0_f32.to_bits());
                continue;
            }
            assert_eq!(
                target.pixels()[i],
                rgb(case, panel, x as f64 + 0.5, y as f64 + 0.5, explicit),
                "{} pixel ({x},{y})",
                name(case)
            );
            if perspective(case) {
                let z = 0.5 + 0.4 * (x as f64 + 0.5 - 24.) / 16.;
                assert!(
                    (f64::from(target.depth()[i]) - z).abs() < 2e-7,
                    "{} depth ({x},{y})",
                    name(case)
                );
            } else {
                assert_eq!(target.depth()[i].to_bits(), 0.5_f32.to_bits());
            }
        }
    }
}
pub fn baked(case: Case) -> Frame {
    assert!(has_baked(case));
    let mut f = base_frame(case);
    let mut scene = Scene::new();
    for panel in 0..2 {
        if case == Case::Back && panel == 0 {
            continue;
        }
        let [l, t, _, _] = rect(panel);
        for y in 0..6 {
            for x in 0..6 {
                let x = l + x * 4;
                let y = t + y * 4;
                let [r, g, b] = linear(case, panel, f64::from(x) + 2., f64::from(y) + 2., true)
                    .map(|v| v.clamp(0., 1.) as f32);
                let mat = Material {
                    base_color: [r, g, b, 1.],
                    unlit: true,
                    ..Default::default()
                };
                push(
                    &mut scene,
                    &mut f,
                    mesh(case, panel, [x, y, x + 4, y + 4]),
                    mat,
                    1,
                );
            }
        }
    }
    f.validate().unwrap();
    f
}
pub fn standard_zero() -> Frame {
    let mut f = chart(Case::ScalarZero).frame;
    for draw in &mut f.draws {
        Arc::make_mut(&mut draw.material).shading_model = ShadingModel::Standard;
    }
    f.validate().unwrap();
    f
}
pub fn ibl_frame() -> Frame {
    let mut f = chart(Case::Chart).frame;
    f.environment = Some(IblData::procedural_studio(1.));
    f.validate().unwrap();
    f
}
pub fn ordinary(frame: &Frame, workers: usize) -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    t.render_with_workers(frame, workers).unwrap();
    t
}
pub fn exact_depth(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert_eq!((a.width(), a.height()), (b.width(), b.height()));
    assert!(
        a.depth()
            .iter()
            .zip(b.depth())
            .all(|(x, y)| x.to_bits() == y.to_bits())
    );
}
pub fn exact(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert_eq!(a.pixels(), b.pixels());
    exact_depth(a, b);
}
pub fn sentinel() -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    t.clear(SENTINEL.0, f32::from_bits(SENTINEL.1));
    t
}
pub fn unchanged(t: &SoftwareFramebuffer) {
    assert!(t.pixels().iter().all(|c| *c == SENTINEL.0));
    assert!(t.depth().iter().all(|z| z.to_bits() == SENTINEL.1));
}
pub fn record(label: &str, worker: usize, t: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R91_DIFFUSE_ROUGHNESS_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let depth: Vec<u8> = t
            .depth()
            .iter()
            .flat_map(|d| d.to_bits().to_le_bytes())
            .collect();
        std::fs::write(dir.join(format!("{label}-w{worker}.rgba")), t.rgba8()).unwrap();
        std::fs::write(dir.join(format!("{label}-w{worker}.depth")), depth).unwrap();
    }
}
