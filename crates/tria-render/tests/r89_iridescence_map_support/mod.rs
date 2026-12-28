//! Independent direct iridescence factors, scalar baked geometry, and complete CPU attachments.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, DirectionalLight, Draw, Frame, Material, NodeShadows, ShadingModel,
    SoftwareFramebuffer, Sun, Texture, TextureFilter, TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: [u32; 2] = [64, 64];
pub const SENTINEL: ([u8; 4], u32) = ([37, 19, 71, 43], 0x7fc0_2345);
const INTENSITY: [[u8; 4]; 6] = [
    [0, 144, 11, 255],
    [85, 255, 92, 0],
    [170, 80, 231, 37],
    [255, 0, 203, 11],
    [170, 144, 7, 190],
    [85, 80, 119, 83],
];
const THICKNESS: [[u8; 4]; 6] = [
    [19, 255, 111, 0],
    [237, 0, 77, 255],
    [51, 80, 29, 17],
    [250, 144, 195, 37],
    [80, 144, 14, 201],
    [192, 255, 121, 127],
];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Case {
    Both,
    IntensityOnly,
    ThicknessOnly,
    SharedSource,
    SharedViews,
    Decoys,
    Neutral,
    ZeroIntensity,
    RedZero,
    ZeroThickness,
    NegativeZeroThickness,
    PositiveTiny,
    RangeEqual,
    Endpoints,
    UpperIor,
    LowerIor,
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
    Physical,
    BaseGgx,
    SunDirectionals,
    NoLight,
    UnboundCoat,
}
pub const CASES: [Case; 35] = [
    Case::Both,
    Case::IntensityOnly,
    Case::ThicknessOnly,
    Case::SharedSource,
    Case::SharedViews,
    Case::Decoys,
    Case::Neutral,
    Case::ZeroIntensity,
    Case::RedZero,
    Case::ZeroThickness,
    Case::NegativeZeroThickness,
    Case::PositiveTiny,
    Case::RangeEqual,
    Case::Endpoints,
    Case::UpperIor,
    Case::LowerIor,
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
    Case::Physical,
    Case::BaseGgx,
    Case::SunDirectionals,
    Case::NoLight,
    Case::UnboundCoat,
];
pub fn name(case: Case) -> &'static str {
    match case {
        Case::Both => "both",
        Case::IntensityOnly => "intensity-only",
        Case::ThicknessOnly => "thickness-only",
        Case::SharedSource => "shared-source",
        Case::SharedViews => "shared-views",
        Case::Decoys => "decoys",
        Case::Neutral => "neutral",
        Case::ZeroIntensity => "zero-intensity",
        Case::RedZero => "red-zero",
        Case::ZeroThickness => "zero-thickness",
        Case::NegativeZeroThickness => "negative-zero-thickness",
        Case::PositiveTiny => "positive-tiny",
        Case::RangeEqual => "range-equal",
        Case::Endpoints => "endpoints",
        Case::UpperIor => "upper-ior",
        Case::LowerIor => "lower-ior",
        Case::Complementary => "complementary",
        Case::RetainedComplement => "retained-complement",
        Case::SourceView => "source-view",
        Case::Flip => "flip",
        Case::QuarterTurn => "quarter-turn",
        Case::Wrap => "wrap",
        Case::NegativeTiny => "negative-tiny",
        Case::Perspective => "perspective",
        Case::PerspectiveComplement => "perspective-complement",
        Case::SharedOrdinal => "shared-ordinal",
        Case::Partial => "partial",
        Case::Hidden => "hidden",
        Case::Back => "back",
        Case::Budget => "budget",
        Case::Physical => "physical",
        Case::BaseGgx => "base-ggx",
        Case::SunDirectionals => "sun-directionals",
        Case::NoLight => "no-light",
        Case::UnboundCoat => "unbound-coat",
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
    pub intensity: Option<Map>,
    pub thickness: Option<Map>,
    pub range: [f32; 2],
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
        let w = if u == 0. { 1.5 } else { 2.5 };
        Vertex {
            position: if perspective(case) {
                Vec3::new(sx * w, sy * w, -w)
            } else {
                Vec3::new(sx, sy, -2.)
            },
            normal: Vec3::Z,
            uv: match case {
                Case::PerspectiveComplement => [0.25; 2],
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
    assert!(mesh.tangents().is_none());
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
fn texel(case: Case, source: usize, i: usize) -> [u8; 4] {
    if perspective(case) {
        return if source == 0 {
            [[255, 144, 11, 0], [255, 80, 222, 255]][i]
        } else {
            [[19, 0, 91, 255], [237, 255, 12, 0]][i]
        };
    }
    let mut out = if source == 0 {
        INTENSITY[i]
    } else {
        THICKNESS[i]
    };
    match case {
        Case::Decoys if source == 0 => {
            out[1] = 255 - out[1];
            out[2] = 255 - out[2];
            out[3] = 255 - out[3];
        }
        Case::Decoys => {
            out[0] = 255 - out[0];
            out[2] = 255 - out[2];
            out[3] = 255 - out[3];
        }
        Case::Neutral | Case::NegativeZeroThickness => {
            out = if source == 0 {
                [255, 17, 83, 0]
            } else {
                [17, 255, 103, 0]
            };
        }
        Case::RedZero if source == 0 => out[0] = 0,
        _ => {}
    }
    out
}
fn dimensions(case: Case, thickness: bool) -> [u32; 2] {
    if perspective(case) {
        [2, 1]
    } else if !thickness || matches!(case, Case::SharedSource | Case::SharedViews) {
        [3, 2]
    } else {
        [2, 3]
    }
}
fn address(case: Case, thickness: bool) -> [AddressMode; 2] {
    match (case, thickness) {
        (Case::Wrap | Case::NegativeTiny, false) => [AddressMode::Repeat, AddressMode::ClampToEdge],
        (Case::Wrap, true) => [AddressMode::MirrorRepeat, AddressMode::Repeat],
        (Case::NegativeTiny, true) => [AddressMode::MirrorRepeat, AddressMode::ClampToEdge],
        _ => [AddressMode::ClampToEdge; 2],
    }
}
fn image_slot(case: Case, thickness: bool) -> usize {
    usize::from(thickness && !matches!(case, Case::SharedSource | Case::SharedViews))
}
fn texture(case: Case, thickness: bool) -> Texture {
    let [w, h] = dimensions(case, thickness);
    let rgba = (0..(w * h) as usize)
        .flat_map(|i| texel(case, image_slot(case, thickness), i))
        .collect();
    let [u, v] = address(case, thickness);
    Texture::new(w, h, rgba)
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_filter(TextureFilter::Nearest)
        .with_address_modes(u, v)
        .with_secondary_uv(case == Case::SourceView)
}
fn intensity_only(case: Case) -> bool {
    matches!(case, Case::IntensityOnly | Case::NegativeZeroThickness)
}
fn thickness_only(case: Case) -> bool {
    matches!(
        case,
        Case::ThicknessOnly | Case::Perspective | Case::PerspectiveComplement
    )
}
fn range(case: Case) -> [f32; 2] {
    match case {
        Case::ZeroThickness => [0., 0.],
        Case::PositiveTiny => [1. / 1048576.; 2],
        Case::RangeEqual => [200.; 2],
        Case::Endpoints => [0., 2000.],
        Case::UpperIor | Case::LowerIor => [2000.; 2],
        _ => [100., 400.],
    }
}
fn request(index: usize, case: Case) -> Request {
    let intensity = (!thickness_only(case)).then_some(Map {
        source: 0,
        complementary: false,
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
    let thickness = (!intensity_only(case)).then_some(Map {
        source: if case == Case::SharedSource { 0 } else { 1 },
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
        intensity,
        thickness,
        range: range(case),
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
    frame.environment = None;
    frame.csm = None;
    frame.layer_mask = 1;
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.post_process.outline_width = 0.;
    let light = core::f32::consts::PI / 16.;
    if case == Case::SunDirectionals {
        frame.sun = Sun {
            direction: Vec3::Z,
            color: [light * 0.25, light * 0.5, light * 0.125],
        };
        frame.lights.sun = Some(frame.sun);
        for color in [[0.5, 0.125, 0.25], [0.25, 0.125, 0.125]] {
            frame.lights.directionals.push(DirectionalLight {
                direction: Vec3::Z,
                color,
                intensity: light,
            });
        }
    } else if case != Case::NoLight {
        frame.lights.directionals.push(DirectionalLight {
            direction: Vec3::Z,
            color: [1.; 3],
            intensity: if perspective(case) {
                light * 225. / 256.
            } else {
                light
            },
        });
    }
    frame
}
fn material(case: Case, panel: usize) -> Material {
    let coat = case == Case::UnboundCoat && panel == 1;
    Material {
        base_color: if case == Case::BaseGgx {
            [0.25, 0.125, 0.0625, 1.]
        } else {
            [0., 0., 0., 1.]
        },
        metallic: if case == Case::BaseGgx { 0.25 } else { 0. },
        roughness: 0.5,
        specular: if case == Case::BaseGgx { 0.5 } else { 0. },
        specular_color: [1., 0.5, 2.],
        ior: 1.5,
        iridescence: if coat || case == Case::ZeroIntensity {
            0.
        } else {
            0.75
        },
        iridescence_ior: match case {
            Case::UpperIor => 4.,
            Case::LowerIor => 1.,
            _ => 1.3,
        },
        iridescence_thickness: if case == Case::NegativeZeroThickness {
            -0.
        } else {
            400.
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
fn push(scene: &mut Scene, frame: &mut Frame, m: MeshData, mat: Material, layer: u32) {
    let node = scene.add_root(Node::new("R89 iridescence chart")).unwrap();
    frame.draws.push(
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
    let mut frame = base_frame(case);
    let mut scene = Scene::new();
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
    let g = if case == Case::SharedViews {
        r.clone().with_secondary_uv(true)
    } else {
        texture(case, true)
    };
    if case == Case::SharedViews {
        assert_eq!(r.rgba().as_ptr(), g.rgba().as_ptr());
        assert!(!r.uses_secondary_uv() && g.uses_secondary_uv());
    }
    frame.validate().unwrap();
    Chart {
        frame,
        sources: [r, g],
        requests,
    }
}
// Independent chart and nearest wrapping equations, never Texture::sample or TextureTransform::apply.
fn uv(case: Case, thickness: bool, panel: usize, x: f64, y: f64) -> [f64; 2] {
    let (mut u, mut v) = if perspective(case) {
        let s = (x - 24.) / 16.;
        (3. * s / (5. - 2. * s), (y - 24.) / 16.)
    } else {
        ((x - (8. + 24. * panel as f64)) / 24., (y - 20.) / 24.)
    };
    if case == Case::NegativeTiny {
        u = -1. / 1073741824.;
        v = 0.25;
    }
    if thickness && matches!(case, Case::Complementary | Case::RetainedComplement) {
        u = 1. - u;
    }
    match (case, thickness) {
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
fn factors(case: Case, panel: usize, x: f64, y: f64, mapped: bool) -> (f64, f64) {
    let m = material(case, panel);
    let original = (f64::from(m.iridescence), f64::from(m.iridescence_thickness));
    if !mapped
        || case == Case::Hidden
        || (matches!(
            case,
            Case::Partial | Case::SharedOrdinal | Case::UnboundCoat
        ) && panel == 1)
    {
        return original;
    }
    let fetch = |thickness: bool| {
        let [u, v] = uv(case, thickness, panel, x, y);
        let [w, h] = dimensions(case, thickness);
        let [a, b] = address(case, thickness);
        texel(
            case,
            image_slot(case, thickness),
            index(u, w, a) + w as usize * index(v, h, b),
        )
    };
    let r = if thickness_only(case) {
        original.0
    } else {
        original.0 * f64::from(fetch(false)[0]) / 255.
    };
    let g = if intensity_only(case) {
        original.1
    } else {
        let [lo, hi] = range(case).map(f64::from);
        lo + (hi - lo) * f64::from(fetch(true)[1]) / 255.
    };
    (if g == 0. { 0. } else { r }, g)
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
                let (strength, thickness) =
                    factors(case, panel, f64::from(x) + 2., f64::from(y) + 2., true);
                let mut mat = material(case, panel);
                mat.iridescence = strength as f32;
                mat.iridescence_thickness = thickness as f32;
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
        Case::Neutral | Case::ZeroIntensity | Case::Hidden | Case::NoLight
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
    let pi = core::f64::consts::PI;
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
            let m = material(case, panel);
            let (strength, thickness) =
                factors(case, panel, x as f64 + 0.5, y as f64 + 0.5, mapped);
            let nv = if perspective(case) {
                let sx = (x as f64 + 0.5) / 32. - 1.;
                let sy = 1. - (y as f64 + 0.5) / 32.;
                1. / (1. + sx * sx + sy * sy).sqrt()
            } else {
                1.
            };
            let vh = ((1. + nv) / 2.).sqrt();
            let d = (1. / 16.) / (pi * (1. + (1. / 16. - 1.) * vh * vh).powi(2));
            let g = nv / (nv * (1. - 9. / 32.) + 9. / 32.);
            let spec = d * g / (4. * nv);
            let opd = 2. * f64::from(m.iridescence_ior) * thickness * vh;
            let rgb: [u8; 3] = std::array::from_fn(|k| {
                if case == Case::NoLight {
                    return 0;
                }
                if case == Case::UnboundCoat && panel == 1 {
                    return code(0.04 / 16.);
                }
                let albedo = f64::from(m.base_color[k]);
                let metal = f64::from(m.metallic);
                let dielectric =
                    (0.04 * f64::from(m.specular_color[k])).min(1.) * f64::from(m.specular);
                let f0 = dielectric * (1. - metal) + albedo * metal;
                let f90 = f64::from(m.specular) * (1. - metal) + metal;
                let f = f0 + (f90 - f0) * (1. - vh).powi(5);
                let film = 0.5 + 0.5 * (opd * [0.0098, 0.0114, 0.0135][k]).cos();
                let fresnel = f * (1. - strength) + film * strength;
                let diffuse = (1. - fresnel) * (1. - metal) * albedo / pi;
                let light = pi / 16.
                    * if perspective(case) {
                        225. / 256.
                    } else if case == Case::SunDirectionals {
                        [1., 0.75, 0.5][k]
                    } else {
                        1.
                    };
                code((diffuse + spec * fresnel) * light)
            });
            assert_eq!(
                target.pixels()[i],
                [rgb[0], rgb[1], rgb[2], 255],
                "{} color ({x},{y})",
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
    if let Some(dir) = std::env::var_os("TRIA_R89_IRIDESCENCE_MAP_RAW") {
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
