//! Deterministic brushed-metal charts and independent analytic ordinary scalar references.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, DirectionalLight, Draw, Frame, Material, NodeShadows, ShadingModel,
    SoftwareFramebuffer, Sun, Texture, TextureFilter, TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: [u32; 2] = [64, 64];
pub const SENTINEL: ([u8; 4], u32) = ([19, 29, 53, 83], 0x7fc0_2345);
const PALETTE: [[u8; 4]; 6] = [
    [255, 255, 255, 0],
    [255, 0, 255, 255],
    [0, 255, 128, 17],
    [128, 255, 255, 37],
    [255, 128, 255, 201],
    [127, 127, 64, 127],
];
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Case {
    Pattern,
    AlphaDecoy,
    Antipodal,
    NearCenter,
    ZeroBlue,
    ZeroAuthored,
    HandNegative,
    TurnQuarter,
    TurnNegative,
    Complementary,
    RetainedComplement,
    SourceView,
    Flip,
    UvQuarter,
    Wrap,
    NegativeTiny,
    Perspective,
    PerspectiveComplement,
    SharedOrdinal,
    Hidden,
    Back,
    Budget,
    PhysicalMetal,
    LegacyIor,
    SunDirectionals,
    NoLight,
    UnboundCoat,
    ModelQuarter,
}
pub const CASES: [Case; 28] = [
    Case::Pattern,
    Case::AlphaDecoy,
    Case::Antipodal,
    Case::NearCenter,
    Case::ZeroBlue,
    Case::ZeroAuthored,
    Case::HandNegative,
    Case::TurnQuarter,
    Case::TurnNegative,
    Case::Complementary,
    Case::RetainedComplement,
    Case::SourceView,
    Case::Flip,
    Case::UvQuarter,
    Case::Wrap,
    Case::NegativeTiny,
    Case::Perspective,
    Case::PerspectiveComplement,
    Case::SharedOrdinal,
    Case::Hidden,
    Case::Back,
    Case::Budget,
    Case::PhysicalMetal,
    Case::LegacyIor,
    Case::SunDirectionals,
    Case::NoLight,
    Case::UnboundCoat,
    Case::ModelQuarter,
];
pub fn name(case: Case) -> &'static str {
    match case {
        Case::Pattern => "pattern",
        Case::AlphaDecoy => "alpha-decoy",
        Case::Antipodal => "antipodal",
        Case::NearCenter => "near-center",
        Case::ZeroBlue => "zero-blue",
        Case::ZeroAuthored => "zero-authored",
        Case::HandNegative => "hand-negative",
        Case::TurnQuarter => "turn-quarter",
        Case::TurnNegative => "turn-negative",
        Case::Complementary => "complementary",
        Case::RetainedComplement => "retained-complement",
        Case::SourceView => "source-view",
        Case::Flip => "flip",
        Case::UvQuarter => "uv-quarter",
        Case::Wrap => "wrap",
        Case::NegativeTiny => "negative-tiny",
        Case::Perspective => "perspective",
        Case::PerspectiveComplement => "perspective-complement",
        Case::SharedOrdinal => "shared-ordinal",
        Case::Hidden => "hidden",
        Case::Back => "back",
        Case::Budget => "budget",
        Case::PhysicalMetal => "physical-metal",
        Case::LegacyIor => "legacy-ior",
        Case::SunDirectionals => "sun-directionals",
        Case::NoLight => "no-light",
        Case::UnboundCoat => "unbound-coat",
        Case::ModelQuarter => "model-quarter",
    }
}
#[derive(Clone, Copy)]
pub struct Request {
    pub index: usize,
    pub complementary: bool,
    pub transform: TextureTransform,
}
pub struct Chart {
    pub frame: Frame,
    pub source: Texture,
    pub requests: Vec<Request>,
}
pub fn perspective(case: Case) -> bool {
    matches!(case, Case::Perspective | Case::PerspectiveComplement)
}
pub fn unchanged_case(case: Case) -> bool {
    matches!(case, Case::ZeroAuthored | Case::Hidden | Case::NoLight)
}
pub fn has_baked_reference(case: Case) -> bool {
    !perspective(case)
}
fn rect(panel: usize) -> [i32; 4] {
    [8 + panel as i32 * 24, 20, 32 + panel as i32 * 24, 44]
}
fn mesh(case: Case, panel: usize, bounds: [i32; 4]) -> MeshData {
    let [l, t, r, b] = bounds;
    let rows = [
        (l, b, 0., 1.),
        (r, b, 1., 1.),
        (r, t, 1., 0.),
        (l, t, 0., 0.),
    ];
    let vertices = rows.map(|(x, y, u, v)| {
        let sx = x as f32 / 32. - 1.;
        let sy = 1. - y as f32 / 32.;
        let w = if perspective(case) {
            if u == 0. { 1.5 } else { 2.5 }
        } else {
            1.
        };
        let position = if perspective(case) {
            Vec3::new(sx * w, sy * w, -w)
        } else if case == Case::ModelQuarter {
            // Exact inverse +90 degree Z rotation. World viewport rectangles stay fixed.
            Vec3::new(sy, -sx, -2.)
        } else {
            Vec3::new(sx, sy, -2.)
        };
        Vertex {
            position,
            normal: Vec3::Z,
            uv: match case {
                Case::PerspectiveComplement => [0.25, 0.25],
                Case::NegativeTiny => [-1. / 1073741824., 0.25],
                _ => [u, v],
            },
        }
    });
    let indices = if case == Case::Back && panel == 0 {
        vec![0, 2, 1, 0, 3, 2]
    } else {
        vec![0, 1, 2, 0, 2, 3]
    };
    let hand = if case == Case::HandNegative { -1. } else { 1. };
    let mut m = MeshData::from_vertices(vertices.to_vec(), indices)
        .unwrap()
        .with_tangents(vec![[1., 0., 0., hand]; 4])
        .unwrap();
    let uv = rows
        .map(|(_, _, u, v)| {
            if case == Case::PerspectiveComplement {
                [u, v]
            } else {
                [u, 1. - v]
            }
        })
        .to_vec();
    if matches!(case, Case::Complementary | Case::PerspectiveComplement) {
        m = m.with_uv1(uv).unwrap();
    } else if case == Case::RetainedComplement {
        m = m.with_uv1(vec![[0.25; 2]; 4]).unwrap();
        m.set_source_uv0(Some(uv)).unwrap();
    }
    m
}
fn model(case: Case) -> Mat4 {
    if case == Case::ModelQuarter {
        Mat4::from_cols([
            0., 1., 0., 0., -1., 0., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.,
        ])
    } else {
        Mat4::IDENTITY
    }
}
fn texel(case: Case, i: usize) -> [u8; 4] {
    if perspective(case) {
        return [[255, 255, 255, 0], [255, 0, 128, 255]][i];
    }
    let mut t = PALETTE[i];
    match case {
        Case::AlphaDecoy => t[3] = 255 - t[3],
        Case::Antipodal => {
            t[0] = 255 - t[0];
            t[1] = 255 - t[1];
        }
        Case::NearCenter => t[..2].copy_from_slice(
            &[
                [128, 128],
                [128, 127],
                [127, 128],
                [127, 127],
                [128, 128],
                [127, 127],
            ][i],
        ),
        Case::ZeroBlue => t[2] = 0,
        _ => {}
    }
    t
}
fn dimensions(case: Case) -> [u32; 2] {
    if perspective(case) { [2, 1] } else { [3, 2] }
}
fn address(case: Case) -> [AddressMode; 2] {
    match case {
        Case::Wrap => [AddressMode::MirrorRepeat, AddressMode::Repeat],
        Case::NegativeTiny => [AddressMode::Repeat, AddressMode::ClampToEdge],
        _ => [AddressMode::ClampToEdge; 2],
    }
}
fn source(case: Case) -> Texture {
    let [w, h] = dimensions(case);
    let raw = (0..(w * h) as usize).flat_map(|i| texel(case, i)).collect();
    let [a, b] = address(case);
    Texture::new(w, h, raw)
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_filter(TextureFilter::Nearest)
        .with_address_modes(a, b)
        .with_secondary_uv(case == Case::SourceView)
}
fn request(index: usize, case: Case) -> Request {
    Request {
        index,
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
            Case::UvQuarter => TextureTransform {
                offset: [1., 0.],
                scale: [1., 1.],
                rotation: core::f32::consts::FRAC_PI_2,
            },
            Case::Wrap => TextureTransform {
                offset: [1., 0.5],
                ..Default::default()
            },
            _ => TextureTransform::default(),
        },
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
    f.layer_mask = 1;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = 0.;
    let light = Vec3::new(12. / 25., 16. / 25., 3. / 5.);
    let pi = core::f32::consts::PI;
    if case == Case::SunDirectionals {
        f.sun = Sun {
            direction: light,
            color: [pi * 0.25, pi * 0.5, pi * 0.125],
        };
        f.lights.sun = Some(f.sun);
        f.lights.directionals.push(DirectionalLight {
            direction: light,
            color: [0.5, 0.125, 0.25],
            intensity: pi,
        });
        f.lights.directionals.push(DirectionalLight {
            direction: light,
            color: [0.25, 0.125, 0.125],
            intensity: pi,
        });
    } else {
        f.lights.directionals.push(DirectionalLight {
            direction: if case == Case::NoLight { -light } else { light },
            color: [1.; 3],
            intensity: if perspective(case) {
                pi * (45. / 32.)
            } else {
                pi
            },
        });
    }
    f
}
fn material(case: Case, panel: usize) -> Material {
    let coat = case == Case::UnboundCoat && panel == 1;
    Material {
        base_color: if coat {
            [0., 0., 0., 1.]
        } else {
            [0.45, 0.23, 0.12, 1.]
        },
        metallic: if coat {
            0.
        } else if case == Case::PhysicalMetal {
            1.
        } else {
            0.8
        },
        roughness: 0.5,
        specular: if coat {
            0.
        } else if case == Case::LegacyIor {
            0.5
        } else {
            1.
        },
        specular_color: [1.; 3],
        ior: if case == Case::LegacyIor { 0. } else { 1.5 },
        anisotropy: if coat || case == Case::ZeroAuthored {
            0.
        } else {
            0.75
        },
        anisotropy_rotation: match case {
            Case::TurnQuarter => core::f32::consts::FRAC_PI_2,
            Case::TurnNegative => -core::f32::consts::FRAC_PI_4,
            _ => 0.,
        },
        clearcoat: if coat { 0.25 } else { 0. },
        clearcoat_roughness: 0.5,
        shading_model: if case == Case::PhysicalMetal {
            ShadingModel::Physical
        } else {
            ShadingModel::Standard
        },
        ..Default::default()
    }
}
fn push(
    scene: &mut Scene,
    frame: &mut Frame,
    mesh: MeshData,
    material: Material,
    layer: u32,
    model: Mat4,
) {
    let id = scene
        .add_root(Node::new("R87 anisotropic brushed chart"))
        .unwrap();
    frame.draws.push(
        Draw::new(id, Arc::new(mesh), Arc::new(material), model)
            .unwrap()
            .with_layer_mask(layer)
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            }),
    );
}
pub fn chart(case: Case) -> Chart {
    let mut frame = base_frame(case);
    let mut scene = Scene::new();
    let m = model(case);
    let bounds = if perspective(case) {
        [24, 24, 40, 40]
    } else {
        rect(0)
    };
    push(
        &mut scene,
        &mut frame,
        mesh(case, 0, bounds),
        material(case, 0),
        2,
        m,
    );
    push(
        &mut scene,
        &mut frame,
        mesh(case, 0, bounds),
        material(case, 0),
        1,
        m,
    );
    if !perspective(case) {
        if case == Case::SharedOrdinal {
            let mut d = frame.draws[1].clone();
            d.set_model(Mat4::from_translation(Vec3::new(0.75, 0., 0.)))
                .unwrap();
            assert!(
                Arc::ptr_eq(&d.mesh, &frame.draws[1].mesh)
                    && Arc::ptr_eq(&d.material, &frame.draws[1].material)
            );
            frame.draws.push(d);
        } else {
            push(
                &mut scene,
                &mut frame,
                mesh(case, 1, rect(1)),
                material(case, 1),
                1,
                m,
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
            requests.push(request(frame.draws.len(), case));
            frame.draws.push(frame.draws[0].clone());
        }
        requests.reverse();
        assert_eq!(requests.len(), 256);
    }
    frame.validate().unwrap();
    Chart {
        frame,
        source: source(case),
        requests,
    }
}
// Independent chart address, signed direction and strength. Never call the
// runtime texture sampler, transform method, or Tria anisotropy helpers.
fn uv(case: Case, panel: usize, x: f64, y: f64) -> [f64; 2] {
    let (mut u, mut v) = if perspective(case) {
        let s = (x - 24.) / 16.;
        (3. * s / (5. - 2. * s), (y - 24.) / 16.)
    } else {
        ((x - (8. + 24. * panel as f64)) / 24., (y - 20.) / 24.)
    };
    if matches!(case, Case::Complementary | Case::RetainedComplement) {
        v = 1. - v;
    }
    if case == Case::NegativeTiny {
        u = -1. / 1073741824.;
        v = 0.25;
    }
    match case {
        Case::Flip => [1. - u, v],
        Case::UvQuarter => [1. - v, u],
        Case::Wrap => [u + 1., v + 0.5],
        _ => [u, v],
    }
}
fn index(value: f64, n: u32, mode: AddressMode) -> usize {
    let x = match mode {
        AddressMode::Repeat => value - value.floor(),
        AddressMode::MirrorRepeat => {
            let z = value - 2. * (value / 2.).floor();
            if z <= 1. { z } else { 2. - z }
        }
        AddressMode::ClampToEdge => value.clamp(0., 1.),
    };
    ((x * f64::from(n)).floor() as usize).min(n as usize - 1)
}
fn factors(case: Case, panel: usize, x: f64, y: f64, mapped: bool) -> (f64, f64) {
    let m = material(case, panel);
    let a = f64::from(m.anisotropy);
    let t = match case {
        Case::TurnQuarter => core::f64::consts::FRAC_PI_2,
        Case::TurnNegative => -core::f64::consts::FRAC_PI_4,
        _ => 0.,
    };
    if !mapped
        || case == Case::Hidden
        || matches!(case, Case::SharedOrdinal | Case::UnboundCoat) && panel == 1
    {
        return (a, t);
    }
    let [u, v] = uv(case, panel, x, y);
    let [w, h] = dimensions(case);
    let [ax, ay] = address(case);
    let [r, g, b, _] = texel(case, index(u, w, ax) + w as usize * index(v, h, ay));
    // The RG8 lattice has no exactly zero signed pair. The nearest-center
    // codes still encode a direction, not their magnitude.
    let rx = 2. * f64::from(r) - 255.;
    let gy = 2. * f64::from(g) - 255.;
    (a * f64::from(b) / 255., t + gy.atan2(rx))
}
pub fn baked_reference(case: Case) -> Frame {
    assert!(has_baked_reference(case));
    let mut frame = base_frame(case);
    let mut scene = Scene::new();
    for panel in 0..2 {
        let [l, t, _, _] = rect(panel);
        for row in 0..6 {
            for col in 0..6 {
                let x = l + col * 4;
                let y = t + row * 4;
                let (strength, rotation) =
                    factors(case, panel, f64::from(x) + 2., f64::from(y) + 2., true);
                let mut mat = material(case, panel);
                mat.anisotropy = strength as f32;
                mat.anisotropy_rotation = rotation as f32;
                push(
                    &mut scene,
                    &mut frame,
                    mesh(case, panel, [x, y, x + 4, y + 4]),
                    mat,
                    1,
                    model(case),
                );
            }
        }
    }
    frame.validate().unwrap();
    frame
}
fn dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a.into_iter().zip(b).map(|(x, y)| x * y).sum()
}
fn unit(v: [f64; 3]) -> [f64; 3] {
    let n = dot(v, v).sqrt();
    v.map(|x| x / n)
}
fn code(value: f64) -> u8 {
    let x = if value <= 0.0031308 {
        12.92 * value
    } else {
        1.055 * value.powf(1. / 2.4) - 0.055
    };
    (x.clamp(0., 1.) * 255.).round() as u8
}
fn shade(case: Case, panel: usize, x: f64, y: f64, mapped: bool) -> [u8; 3] {
    if case == Case::NoLight {
        return [0; 3];
    }
    let (strength, rotation) = factors(case, panel, x, y, mapped);
    let v = if perspective(case) {
        unit([1. - x / 32., y / 32. - 1., 1.])
    } else {
        [0., 0., 1.]
    };
    let l = [12. / 25., 16. / 25., 3. / 5.];
    let h = unit(std::array::from_fn(|k| v[k] + l[k]));
    let nl = l[2];
    let nv = v[2];
    let nh = h[2];
    let vh = dot(v, h).clamp(0., 1.);
    let (s, c) = rotation.sin_cos();
    let mut t = [c, if case == Case::HandNegative { -s } else { s }, 0.];
    if case == Case::ModelQuarter {
        t = [-t[1], t[0], 0.];
    }
    let b = [-t[1], t[0], 0.];
    let pi = core::f64::consts::PI;
    let anisotropic = if strength > 0. {
        // Existing Tria stretched GGX and correlated masking, evaluated
        // independently in explicit tangent coordinates.
        let at = 0.25 + 0.75 * strength * strength;
        let ab = 0.25;
        let a2 = at * ab;
        let f = [ab * dot(t, h), at * dot(b, h), a2 * nh];
        let d = a2 * (a2 / dot(f, f)).powi(2) / pi;
        let mask = |n: f64, z: [f64; 3]| {
            ((at * dot(t, z)).powi(2) + (ab * dot(b, z)).powi(2) + n * n).sqrt()
        };
        d * 0.5 / (nl * mask(nv, v) + nv * mask(nl, l))
    } else {
        // A zero strength factor must use the old isotropic Schlick masking,
        // not the stretched distribution evaluated with a zero parameter.
        let d = (1. / 16.) / (pi * (nh * nh * (1. / 16. - 1.) + 1.).powi(2));
        let k = 9. / 32.;
        let g = |n: f64| n / (n * (1. - k) + k);
        d * g(nl) * g(nv) / (4. * nl * nv).max(0.0001)
    };
    let f_pow = (1. - vh).powi(5);
    if case == Case::UnboundCoat && panel == 1 {
        let ca2 = 1. / 16.;
        let cd = nh * nh * (ca2 - 1.) + 1.;
        let cc = 0.25 * ca2 / (pi * cd * cd).max(1e-5) * (0.04 + 0.96 * f_pow) * 0.25 * pi * nl;
        return [code(cc); 3];
    }
    let m = material(case, panel);
    let metallic = f64::from(m.metallic);
    let specular = f64::from(m.specular);
    let f0_d = if case == Case::LegacyIor {
        specular
    } else {
        0.04 * specular
    };
    let f90 = 1. - (1. - metallic) * (1. - specular);
    let light = if case == Case::SunDirectionals {
        [1., 0.75, 0.5]
    } else if perspective(case) {
        [45. / 32.; 3]
    } else {
        [1.; 3]
    };
    std::array::from_fn(|k| {
        let c = f64::from(m.base_color[k]);
        let f0 = f0_d * (1. - metallic) + c * metallic;
        let fresnel = f0 + (f90 - f0) * f_pow;
        // PhysicalMetal has exactly zero ordinary diffuse contribution.
        let diffuse = (1. - fresnel) * (1. - metallic) * c / pi;
        code((diffuse + anisotropic * fresnel) * pi * nl * light[k])
    })
}
pub fn check(target: &SoftwareFramebuffer, case: Case, mapped: bool) {
    for yi in 0..64 {
        for xi in 0..64 {
            let i = yi * 64 + xi;
            let panel = if perspective(case) {
                0
            } else {
                usize::from(xi >= 32)
            };
            let inside = if perspective(case) {
                (24..40).contains(&xi) && (24..40).contains(&yi)
            } else {
                (8..56).contains(&xi)
                    && (20..44).contains(&yi)
                    && (case != Case::Back || panel != 0)
            };
            if !inside {
                assert_eq!(
                    target.pixels()[i],
                    [0; 4],
                    "{} clear ({xi},{yi})",
                    name(case)
                );
                assert_eq!(target.depth()[i].to_bits(), 1.0_f32.to_bits());
                continue;
            }
            let x = xi as f64 + 0.5;
            let y = yi as f64 + 0.5;
            let [r, g, b] = shade(case, panel, x, y, mapped);
            assert_eq!(
                target.pixels()[i],
                [r, g, b, 255],
                "{} color ({xi},{yi})",
                name(case)
            );
            if perspective(case) {
                let z = 0.5 + 0.4 * (x - 24.) / 16.;
                assert!(
                    (f64::from(target.depth()[i]) - z).abs() < 2e-7,
                    "{} depth ({xi},{yi})",
                    name(case)
                );
            } else {
                assert_eq!(target.depth()[i].to_bits(), 0.5_f32.to_bits());
            }
        }
    }
}
pub fn ordinary(frame: &Frame, workers: usize) -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    t.render_with_workers(frame, workers).unwrap();
    t
}
pub fn exact_depth(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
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
    assert!(t.depth().iter().all(|d| d.to_bits() == SENTINEL.1));
}
pub fn record(label: &str, worker: usize, t: &SoftwareFramebuffer) {
    if let Some(path) = std::env::var_os("TRIA_R87_ANISOTROPY_MAP_RAW") {
        let dir = std::path::PathBuf::from(path);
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
