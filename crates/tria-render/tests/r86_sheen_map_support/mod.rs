//! Authored independent cloth color/roughness charts and ordinary scalar references.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, DirectionalLight, Draw, Frame, Material, NodeShadows, ShadingModel,
    SoftwareFramebuffer, Sun, Texture, TextureFilter, TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: [u32; 2] = [64, 64];
pub const SENTINEL: ([u8; 4], u32) = ([13, 31, 55, 79], 0x7fc0_2345);
const ROUGHNESS: [[u8; 4]; 6] = [
    [17, 222, 91, 64],
    [201, 4, 55, 192],
    [38, 13, 247, 255],
    [80, 190, 8, 128],
    [237, 111, 19, 0],
    [5, 65, 215, 32],
];
const COLOR: [[u8; 4]; 6] = [
    [255, 0, 128, 0],
    [128, 255, 0, 203],
    [64, 192, 255, 71],
    [201, 51, 128, 255],
    [0, 128, 192, 31],
    [192, 64, 255, 0],
];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Case {
    Both,
    ColorLinear,
    ColorSrgb,
    RoughnessOnly,
    SameSource,
    SharedViews,
    RoughnessDecoy,
    ColorDecoy,
    ZeroTint,
    BlackMap,
    NeutralWhite,
    ZeroRoughness,
    ZeroAlpha,
    FloorNear,
    RoughnessUpper,
    Complementary,
    RetainedComplement,
    SourceView,
    Flip,
    QuarterTurn,
    Wrap,
    NegativeTiny,
    Perspective,
    PerspectiveComplement,
    SharedOrdinal,
    Partial,
    Hidden,
    Back,
    Budget,
    Standard,
    Physical,
    LegacyIor,
    BaseGgx,
    SunAndDirectionals,
    NoPositiveLight,
    UnboundCoat,
}
pub const CASES: [Case; 36] = [
    Case::Both,
    Case::ColorLinear,
    Case::ColorSrgb,
    Case::RoughnessOnly,
    Case::SameSource,
    Case::SharedViews,
    Case::RoughnessDecoy,
    Case::ColorDecoy,
    Case::ZeroTint,
    Case::BlackMap,
    Case::NeutralWhite,
    Case::ZeroRoughness,
    Case::ZeroAlpha,
    Case::FloorNear,
    Case::RoughnessUpper,
    Case::Complementary,
    Case::RetainedComplement,
    Case::SourceView,
    Case::Flip,
    Case::QuarterTurn,
    Case::Wrap,
    Case::NegativeTiny,
    Case::Perspective,
    Case::PerspectiveComplement,
    Case::SharedOrdinal,
    Case::Partial,
    Case::Hidden,
    Case::Back,
    Case::Budget,
    Case::Standard,
    Case::Physical,
    Case::LegacyIor,
    Case::BaseGgx,
    Case::SunAndDirectionals,
    Case::NoPositiveLight,
    Case::UnboundCoat,
];
pub fn name(case: Case) -> &'static str {
    match case {
        Case::Both => "both",
        Case::ColorLinear => "color-linear",
        Case::ColorSrgb => "color-srgb",
        Case::RoughnessOnly => "roughness-only",
        Case::SameSource => "same-source-linear",
        Case::SharedViews => "cloned-color-view",
        Case::RoughnessDecoy => "rgb-decoy-roughness",
        Case::ColorDecoy => "alpha-decoy-color",
        Case::ZeroTint => "zero-authored-tint",
        Case::BlackMap => "black-map",
        Case::NeutralWhite => "neutral-white",
        Case::ZeroRoughness => "zero-authored-roughness",
        Case::ZeroAlpha => "zero-map-alpha",
        Case::FloorNear => "floor-near",
        Case::RoughnessUpper => "roughness-upper",
        Case::Complementary => "complementary",
        Case::RetainedComplement => "retained-source-uv0",
        Case::SourceView => "source-view",
        Case::Flip => "transform-flip",
        Case::QuarterTurn => "rotation-quarter",
        Case::Wrap => "wrap",
        Case::NegativeTiny => "negative-tiny",
        Case::Perspective => "perspective",
        Case::PerspectiveComplement => "perspective-complement",
        Case::SharedOrdinal => "shared-ordinal",
        Case::Partial => "partial-binding",
        Case::Hidden => "hidden-first",
        Case::Back => "backface",
        Case::Budget => "budget-256",
        Case::Standard => "standard",
        Case::Physical => "physical",
        Case::LegacyIor => "legacy-ior-zero",
        Case::BaseGgx => "base-ggx",
        Case::SunAndDirectionals => "sun-and-directionals",
        Case::NoPositiveLight => "no-positive-light",
        Case::UnboundCoat => "mixed-unbound-coat",
    }
}
#[derive(Clone, Copy)]
pub struct Map {
    pub source: usize,
    pub complementary: bool,
    pub transform: TextureTransform,
}
#[derive(Clone, Copy)]
pub struct Request {
    pub index: usize,
    pub roughness: Option<Map>,
    pub color: Option<Map>,
}
pub struct Chart {
    pub frame: Frame,
    pub sources: [Texture; 2],
    pub requests: Vec<Request>,
}
pub fn perspective(case: Case) -> bool {
    matches!(case, Case::Perspective | Case::PerspectiveComplement)
}
fn rect(panel: usize) -> [i32; 4] {
    [8 + panel as i32 * 24, 20, 32 + panel as i32 * 24, 44]
}
fn mesh(case: Case, panel: usize, bounds: [i32; 4]) -> MeshData {
    let [l, t, r, b] = bounds;
    let points = [
        (l, b, 0., 1.),
        (r, b, 1., 1.),
        (r, t, 1., 0.),
        (l, t, 0., 0.),
    ];
    let vertices = points.map(|(x, y, u, v)| {
        let sx = x as f32 / 32. - 1.;
        let sy = 1. - y as f32 / 32.;
        let w = if perspective(case) {
            if u == 0. { 1.5 } else { 2.5 }
        } else {
            1.
        };
        Vertex {
            position: if perspective(case) {
                Vec3::new(sx * w, sy * w, -w)
            } else {
                Vec3::new(sx, sy, -2.)
            },
            normal: if case == Case::UnboundCoat && panel == 1 {
                Vec3::Z
            } else {
                Vec3::new(0.6, 0., 0.8)
            },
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
    let mut mesh = MeshData::from_vertices(vertices.to_vec(), indices).unwrap();
    let comp = points
        .map(|(_, _, u, v)| {
            if case == Case::PerspectiveComplement {
                [u, v]
            } else {
                [u, 1. - v]
            }
        })
        .to_vec();
    if matches!(case, Case::Complementary | Case::PerspectiveComplement) {
        mesh = mesh.with_uv1(comp).unwrap();
    } else if case == Case::RetainedComplement {
        mesh = mesh.with_uv1(vec![[0.25, 0.25]; 4]).unwrap();
        mesh.set_source_uv0(Some(comp)).unwrap();
    }
    mesh
}
fn texel(case: Case, source: usize, i: usize) -> [u8; 4] {
    if perspective(case) {
        if source == 0 {
            return [[17, 222, 91, 255], [201, 4, 55, 224]][i];
        }
        return if case == Case::PerspectiveComplement {
            [[36, 30, 62, 0], [219, 95, 227, 197]][i]
        } else {
            [[204, 31, 78, 0], [43, 195, 156, 197]][i]
        };
    }
    let mut out = if source == 0 { ROUGHNESS[i] } else { COLOR[i] };
    match case {
        Case::RoughnessDecoy if source == 0 => out[..3].copy_from_slice(&[255, 0, 17]),
        Case::ColorDecoy if source == 1 => out[3] = 255 - out[3],
        Case::BlackMap if source == 1 => out[..3].copy_from_slice(&[0; 3]),
        Case::ZeroAlpha if source == 0 => out[3] = 0,
        Case::NeutralWhite => {
            out = if source == 0 {
                [5, 61, 201, 255]
            } else {
                [255, 255, 255, 0]
            }
        }
        _ => {}
    }
    out
}
fn dimensions(case: Case, color: bool) -> [u32; 2] {
    if perspective(case) {
        [2, 1]
    } else if !color || matches!(case, Case::SameSource | Case::SharedViews) {
        [3, 2]
    } else {
        [2, 3]
    }
}
fn encoding(case: Case, color: bool) -> ColorSpace {
    if color
        && !matches!(
            case,
            Case::ColorLinear | Case::SameSource | Case::Perspective
        )
    {
        ColorSpace::Srgb
    } else {
        ColorSpace::Linear
    }
}
fn address(case: Case, color: bool) -> [AddressMode; 2] {
    match (case, color) {
        (Case::Wrap | Case::NegativeTiny, false) => [AddressMode::Repeat, AddressMode::ClampToEdge],
        (Case::Wrap, true) => [AddressMode::MirrorRepeat, AddressMode::Repeat],
        (Case::NegativeTiny, true) => [AddressMode::MirrorRepeat, AddressMode::ClampToEdge],
        _ => [AddressMode::ClampToEdge; 2],
    }
}
fn image_slot(case: Case, color: bool) -> usize {
    usize::from(color && !matches!(case, Case::SameSource | Case::SharedViews))
}
fn texture(case: Case, color: bool) -> Texture {
    let [w, h] = dimensions(case, color);
    let rgba = (0..(w * h) as usize)
        .flat_map(|i| texel(case, image_slot(case, color), i))
        .collect();
    let [u, v] = address(case, color);
    Texture::new(w, h, rgba)
        .unwrap()
        .with_color_space(encoding(case, color))
        .with_filter(TextureFilter::Nearest)
        .with_address_modes(u, v)
        .with_secondary_uv(case == Case::SourceView)
}
fn rough_only(case: Case) -> bool {
    matches!(
        case,
        Case::RoughnessOnly
            | Case::ZeroRoughness
            | Case::ZeroAlpha
            | Case::FloorNear
            | Case::RoughnessUpper
    )
}
fn color_only(case: Case) -> bool {
    matches!(case, Case::ColorLinear | Case::ColorSrgb | Case::BlackMap)
}
fn request(index: usize, case: Case) -> Request {
    let roughness = (!color_only(case)).then_some(Map {
        source: 0,
        complementary: case == Case::PerspectiveComplement,
        transform: match case {
            Case::Flip => TextureTransform {
                offset: [1., 0.],
                scale: [-1., 1.],
                rotation: 0.,
            },
            Case::Wrap => TextureTransform {
                offset: [0.5, 0.],
                ..Default::default()
            },
            _ => TextureTransform::default(),
        },
    });
    let color = (!rough_only(case)).then_some(Map {
        source: if case == Case::SameSource { 0 } else { 1 },
        complementary: matches!(
            case,
            Case::Complementary | Case::RetainedComplement | Case::PerspectiveComplement
        ),
        transform: match case {
            Case::QuarterTurn => TextureTransform {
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
    });
    Request {
        index,
        roughness,
        color,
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
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    frame.clear = [0.; 4];
    frame.ambient = [0.; 3];
    frame.sun.color = [0.; 3];
    frame.lights.sun = None;
    frame.lights.hemisphere = None;
    frame.lights.environment = None;
    frame.layer_mask = 1;
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.post_process.outline_width = 0.;
    if case == Case::SunAndDirectionals {
        let pi = core::f32::consts::PI;
        frame.sun = Sun {
            direction: Vec3::Z,
            color: [pi * 0.25, pi * 0.5, pi * 0.125],
        };
        frame.lights.sun = Some(frame.sun);
        frame.lights.directionals.push(DirectionalLight {
            direction: Vec3::Z,
            color: [0.5, 0.125, 0.25],
            intensity: pi,
        });
        frame.lights.directionals.push(DirectionalLight {
            direction: Vec3::Z,
            color: [0.25, 0.125, 0.125],
            intensity: pi,
        });
    } else {
        frame.lights.directionals.push(DirectionalLight {
            direction: if case == Case::NoPositiveLight {
                -Vec3::Z
            } else {
                Vec3::Z
            },
            color: [1.; 3],
            intensity: core::f32::consts::PI,
        });
    }
    frame
}
fn material(case: Case, panel: usize) -> Material {
    let coat = case == Case::UnboundCoat && panel == 1;
    Material {
        base_color: if case == Case::BaseGgx {
            [0.03125, 0.0625, 0.125, 1.]
        } else {
            [0., 0., 0., 1.]
        },
        metallic: if case == Case::BaseGgx { 0.25 } else { 0. },
        roughness: 0.5,
        specular: if case == Case::BaseGgx { 0.5 } else { 0. },
        specular_color: [1., 0.5, 0.25],
        ior: if case == Case::LegacyIor { 0. } else { 1.5 },
        sheen_color: if case == Case::ZeroTint || coat {
            [0.; 3]
        } else if matches!(case, Case::Standard | Case::Physical) {
            [0.5, 0.75, 0.25]
        } else {
            [1.; 3]
        },
        sheen_roughness: match case {
            Case::ZeroRoughness => -0.,
            Case::FloorNear => 0.03125,
            Case::RoughnessUpper => 1.,
            _ => 0.5,
        },
        clearcoat: if coat { 0.25 } else { 0. },
        clearcoat_roughness: 0.5,
        shading_model: if case == Case::Physical {
            ShadingModel::Physical
        } else {
            ShadingModel::Standard
        },
        ..Default::default()
    }
}
fn push(scene: &mut Scene, frame: &mut Frame, mesh: MeshData, material: Material, layer: u32) {
    let node = scene.add_root(Node::new("R86 sheen chart")).unwrap();
    frame.draws.push(
        Draw::new(node, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY)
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
    let bounds = if perspective(case) {
        [16, 16, 48, 48]
    } else {
        rect(0)
    };
    push(
        &mut scene,
        &mut frame,
        mesh(case, 0, bounds),
        material(case, 0),
        2,
    );
    push(
        &mut scene,
        &mut frame,
        mesh(case, 0, bounds),
        material(case, 0),
        1,
    );
    if !perspective(case) {
        if case == Case::SharedOrdinal {
            let mut draw = frame.draws[1].clone();
            draw.set_model(Mat4::from_translation(Vec3::new(0.75, 0., 0.)))
                .unwrap();
            assert!(Arc::ptr_eq(&draw.mesh, &frame.draws[1].mesh));
            assert!(Arc::ptr_eq(&draw.material, &frame.draws[1].material));
            frame.draws.push(draw);
        } else {
            push(
                &mut scene,
                &mut frame,
                mesh(case, 1, rect(1)),
                material(case, 1),
                1,
            );
        }
    }
    let mut requests = match case {
        Case::Hidden => vec![request(0, case)],
        Case::Partial | Case::SharedOrdinal | Case::UnboundCoat => vec![request(1, case)],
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
    let r = texture(case, false);
    let c = if case == Case::SharedViews {
        r.clone().with_color_space(ColorSpace::Srgb)
    } else {
        texture(case, true)
    };
    if case == Case::SharedViews {
        assert_eq!(r.rgba().as_ptr(), c.rgba().as_ptr());
        assert_eq!(r.color_space(), ColorSpace::Linear);
        assert_eq!(c.color_space(), ColorSpace::Srgb);
    }
    frame.validate().unwrap();
    Chart {
        frame,
        sources: [r, c],
        requests,
    }
}
// Independent chart geometry, address equations and transfer; no Texture::sample or transform calls.
fn uv(case: Case, color: bool, panel: usize, x: f64, y: f64) -> [f64; 2] {
    let (mut u, mut v) = if perspective(case) {
        let s = (x - 16.) / 32.;
        (3. * s / (5. - 2. * s), (y - 16.) / 32.)
    } else {
        ((x - (8. + 24. * panel as f64)) / 24., (y - 20.) / 24.)
    };
    if case == Case::NegativeTiny {
        u = -1. / 1073741824.;
        v = 0.25;
    }
    if color && matches!(case, Case::Complementary | Case::RetainedComplement) {
        v = 1. - v;
    }
    match (case, color) {
        (Case::Flip, false) => [1. - u, v],
        (Case::QuarterTurn, true) => [1. - v, u],
        (Case::Wrap, false) => [u + 0.5, v],
        (Case::Wrap, true) => [u + 1., v + 0.5],
        _ => [u, v],
    }
}
fn index(value: f64, n: u32, mode: AddressMode) -> usize {
    let q = match mode {
        AddressMode::Repeat => value - value.floor(),
        AddressMode::MirrorRepeat => {
            let z = value - 2. * (value / 2.).floor();
            if z <= 1. { z } else { 2. - z }
        }
        AddressMode::ClampToEdge => value.clamp(0., 1.),
    };
    ((q * f64::from(n)).floor() as usize).min(n as usize - 1)
}
fn decode(byte: u8, space: ColorSpace) -> f64 {
    let v = f64::from(byte) / 255.;
    if space == ColorSpace::Linear {
        v
    } else if v <= 0.04045 {
        v / 12.92
    } else {
        ((v + 0.055) / 1.055).powf(2.4)
    }
}
fn factors(case: Case, panel: usize, x: f64, y: f64, mapped: bool) -> (f64, [f64; 3]) {
    let m = material(case, panel);
    let rough = f64::from(m.sheen_roughness);
    let tint = m.sheen_color.map(f64::from);
    if !mapped
        || case == Case::Hidden
        || (matches!(
            case,
            Case::Partial | Case::SharedOrdinal | Case::UnboundCoat
        ) && panel == 1)
    {
        return (rough, tint);
    }
    let fetch = |color: bool| {
        let [u, v] = uv(case, color, panel, x, y);
        let [w, h] = dimensions(case, color);
        let [a, b] = address(case, color);
        texel(
            case,
            image_slot(case, color),
            index(u, w, a) + w as usize * index(v, h, b),
        )
    };
    let r = if color_only(case) {
        rough
    } else {
        rough * f64::from(fetch(false)[3]) / 255.
    };
    let c = if rough_only(case) {
        tint
    } else {
        let rgb = fetch(true);
        std::array::from_fn(|k| tint[k] * decode(rgb[k], encoding(case, true)))
    };
    (r, c)
}
pub fn has_baked_reference(case: Case) -> bool {
    !perspective(case)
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
                let (rough, tint) =
                    factors(case, panel, f64::from(x) + 2., f64::from(y) + 2., true);
                let mut mat = material(case, panel);
                mat.sheen_roughness = rough as f32;
                mat.sheen_color = tint.map(|c| c as f32);
                push(
                    &mut scene,
                    &mut frame,
                    mesh(case, panel, [x, y, x + 4, y + 4]),
                    mat,
                    1,
                );
            }
        }
    }
    frame.validate().unwrap();
    frame
}
pub fn unchanged_case(case: Case) -> bool {
    matches!(
        case,
        Case::ZeroTint
            | Case::NeutralWhite
            | Case::ZeroRoughness
            | Case::FloorNear
            | Case::Hidden
            | Case::NoPositiveLight
    )
}
fn code(value: f64) -> u8 {
    let v = if value <= 0.0031308 {
        12.92 * value
    } else {
        1.055 * value.powf(1. / 2.4) - 0.055
    };
    (v.clamp(0., 1.) * 255.).round() as u8
}
pub fn check(target: &SoftwareFramebuffer, case: Case, mapped: bool) {
    for y in 0..64 {
        for x in 0..64 {
            let i = y * 64 + x;
            let panel = usize::from(x >= 32);
            let inside = if perspective(case) {
                (16..48).contains(&x) && (16..48).contains(&y)
            } else {
                (8..56).contains(&x) && (20..44).contains(&y) && (case != Case::Back || panel != 0)
            };
            if !inside {
                assert_eq!(target.pixels()[i], [0; 4], "{} clear ({x},{y})", name(case));
                assert_eq!(target.depth()[i].to_bits(), 1.0_f32.to_bits());
                continue;
            }
            let (rough, tint) = factors(case, panel, x as f64 + 0.5, y as f64 + 0.5, mapped);
            let inv = 1. / rough.clamp(0.04, 1.);
            let coat = case == Case::UnboundCoat && panel == 1;
            let nh = if perspective(case) {
                let sx = (x as f64 + 0.5) / 32. - 1.;
                let sy = 1. - (y as f64 + 0.5) / 32.;
                let vz = 1. / (1. + sx * sx + sy * sy).sqrt();
                let vx = -sx * vz;
                let vy = -sy * vz;
                let hnorm = (vx * vx + vy * vy + (vz + 1.).powi(2)).sqrt();
                (0.6 * vx + 0.8 * (vz + 1.)) / hnorm
            } else {
                0.8
            };
            let distribution = (2. + inv) * (1. - nh * nh).max(1e-4).powf(inv * 0.5)
                / (2. * core::f64::consts::PI);
            let [r, g, b] = std::array::from_fn(|k| {
                if coat {
                    return code(0.04);
                }
                if case == Case::NoPositiveLight {
                    return 0;
                }
                let mut linear = tint[k] * distribution * 0.25 * core::f64::consts::PI * 0.8;
                if case == Case::BaseGgx {
                    // Independent standard diffuse+GGX at V=L=+Z,N=(3/5,0,4/5).
                    let m = material(case, panel);
                    let base = f64::from(m.base_color[k]);
                    let metal = 0.25;
                    let f =
                        (0.04 * f64::from(m.specular_color[k]) * 0.5) * (1. - metal) + base * metal;
                    let g = 0.8 / (0.8 * (1. - 9. / 32.) + 9. / 32.);
                    let d = (1. / 16.)
                        / (core::f64::consts::PI * (0.64_f64 * (1. / 16. - 1.) + 1.).powi(2));
                    linear += ((1. - f) * (1. - metal) * base / core::f64::consts::PI
                        + d * g * g * f / (4. * 0.64))
                        * core::f64::consts::PI
                        * 0.8;
                }
                if case == Case::SunAndDirectionals {
                    linear *= [1., 0.75, 0.5][k];
                }
                code(linear)
            });
            assert_eq!(
                target.pixels()[i],
                [r, g, b, 255],
                "{} color ({x},{y})",
                name(case)
            );
            if perspective(case) {
                let z = 0.5 + 0.4 * (x as f64 + 0.5 - 16.) / 32.;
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
pub fn ordinary(frame: &Frame, workers: usize) -> SoftwareFramebuffer {
    let mut target = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    target.render_with_workers(frame, workers).unwrap();
    target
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
    let mut target = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    target.clear(SENTINEL.0, f32::from_bits(SENTINEL.1));
    target
}
pub fn unchanged(target: &SoftwareFramebuffer) {
    assert!(target.pixels().iter().all(|c| *c == SENTINEL.0));
    assert!(target.depth().iter().all(|z| z.to_bits() == SENTINEL.1));
}
pub fn record(label: &str, worker: usize, target: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R86_SHEEN_MAP_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let depth: Vec<u8> = target
            .depth()
            .iter()
            .flat_map(|d| d.to_bits().to_le_bytes())
            .collect();
        std::fs::write(dir.join(format!("{label}-w{worker}.rgba")), target.rgba8()).unwrap();
        std::fs::write(dir.join(format!("{label}-w{worker}.depth")), depth).unwrap();
    }
}
