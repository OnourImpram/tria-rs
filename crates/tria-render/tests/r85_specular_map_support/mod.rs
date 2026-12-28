//! Independent authored specular-map charts, existing scalar references and full attachments.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, DirectionalLight, Draw, Frame, Material, NodeShadows, ShadingModel,
    SoftwareFramebuffer, Texture, TextureFilter, TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: [u32; 2] = [64, 64];
pub const SENTINEL: ([u8; 4], u32) = ([13, 31, 55, 79], 0x7fc0_2345);
const INTENSITY: [[u8; 4]; 6] = [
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
    IntensityOnly,
    SrgbOnly,
    LinearOnly,
    SameSource,
    SharedViews,
    DecoyChannels,
    ZeroAlpha,
    ZeroStrength,
    WhiteNeutral,
    Grazing,
    FullMetal,
    MixedMetal,
    ClampOrder,
    IorOne,
    Extreme,
    SplitCharts,
    RetainedComplement,
    SourceView,
    FlipRotate,
    Wrap,
    NegativeTiny,
    Hidden,
    Partial,
    Reversed,
    Budget,
    SharedOrdinal,
    Back,
    Physical,
    UnboundCoat,
    Perspective,
    PerspectiveComplement,
}
pub const CASES: [Case; 32] = [
    Case::Both,
    Case::IntensityOnly,
    Case::SrgbOnly,
    Case::LinearOnly,
    Case::SameSource,
    Case::SharedViews,
    Case::DecoyChannels,
    Case::ZeroAlpha,
    Case::ZeroStrength,
    Case::WhiteNeutral,
    Case::Grazing,
    Case::FullMetal,
    Case::MixedMetal,
    Case::ClampOrder,
    Case::IorOne,
    Case::Extreme,
    Case::SplitCharts,
    Case::RetainedComplement,
    Case::SourceView,
    Case::FlipRotate,
    Case::Wrap,
    Case::NegativeTiny,
    Case::Hidden,
    Case::Partial,
    Case::Reversed,
    Case::Budget,
    Case::SharedOrdinal,
    Case::Back,
    Case::Physical,
    Case::UnboundCoat,
    Case::Perspective,
    Case::PerspectiveComplement,
];
pub fn name(case: Case) -> &'static str {
    match case {
        Case::Both => "both",
        Case::IntensityOnly => "intensity-only",
        Case::SrgbOnly => "srgb-only",
        Case::LinearOnly => "linear-only",
        Case::SameSource => "same-source",
        Case::SharedViews => "shared-views",
        Case::DecoyChannels => "decoy-channels",
        Case::ZeroAlpha => "zero-alpha",
        Case::ZeroStrength => "zero-strength",
        Case::WhiteNeutral => "white-neutral",
        Case::Grazing => "grazing",
        Case::FullMetal => "full-metal",
        Case::MixedMetal => "mixed-metal",
        Case::ClampOrder => "clamp-order",
        Case::IorOne => "ior-one",
        Case::Extreme => "extreme",
        Case::SplitCharts => "split-charts",
        Case::RetainedComplement => "retained-complement",
        Case::SourceView => "source-view",
        Case::FlipRotate => "flip-rotate",
        Case::Wrap => "wrap",
        Case::NegativeTiny => "negative-tiny",
        Case::Hidden => "hidden",
        Case::Partial => "partial",
        Case::Reversed => "reversed",
        Case::Budget => "budget-256",
        Case::SharedOrdinal => "shared-ordinal",
        Case::Back => "back",
        Case::Physical => "physical",
        Case::UnboundCoat => "unbound-coat",
        Case::Perspective => "perspective",
        Case::PerspectiveComplement => "perspective-complement",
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
            normal: if case == Case::Grazing {
                Vec3::new(12. / 13., 0., 5. / 13.)
            } else {
                Vec3::Z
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
    if matches!(case, Case::SplitCharts | Case::PerspectiveComplement) {
        mesh = mesh.with_uv1(comp).unwrap();
    } else if case == Case::RetainedComplement {
        mesh = mesh.with_uv1(vec![[0.25, 0.25]; 4]).unwrap();
        mesh.set_source_uv0(Some(comp)).unwrap();
    }
    mesh
}
fn texel(case: Case, source: usize, i: usize) -> [u8; 4] {
    let mut out = if source == 0 { INTENSITY[i] } else { COLOR[i] };
    match case {
        Case::DecoyChannels => {
            if source == 0 {
                out[..3].copy_from_slice(&[255, 0, 17]);
            } else {
                out[3] = 255 - out[3];
            }
        }
        Case::ZeroAlpha if source == 0 => out[3] = 0,
        Case::WhiteNeutral => {
            out = if source == 0 {
                [5, 61, 201, 255]
            } else {
                [255, 255, 255, 0]
            }
        }
        Case::Grazing if source == 0 => out[3] = [0, 64, 255, 64, 0, 255][i],
        Case::Grazing => out = [0, 0, 0, 197],
        Case::ClampOrder => {
            out = if source == 0 {
                [5, 91, 201, 255]
            } else {
                [128, 128, 128, 0]
            }
        }
        // Unequal W: all texture rows agree, isolating the projective U quotient.
        Case::Perspective | Case::PerspectiveComplement => {
            out = if source == 0 {
                INTENSITY[i % 3]
            } else {
                COLOR[i % 2]
            }
        }
        _ => {}
    }
    out
}
fn dimensions(case: Case, color: bool) -> [u32; 2] {
    if !color || matches!(case, Case::SameSource | Case::SharedViews) {
        [3, 2]
    } else {
        [2, 3]
    }
}
fn encoding(case: Case, color: bool) -> ColorSpace {
    if color
        && !matches!(
            case,
            Case::LinearOnly | Case::SameSource | Case::ClampOrder | Case::Extreme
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
    let rgba = (0..6)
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
fn request(index: usize, case: Case, panel: usize) -> Request {
    let intensity = (!matches!(case, Case::SrgbOnly | Case::LinearOnly)).then_some(Map {
        source: 0,
        complementary: case == Case::PerspectiveComplement,
        transform: match case {
            Case::FlipRotate => TextureTransform {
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
    let color = (case != Case::IntensityOnly).then_some(Map {
        source: if case == Case::SameSource { 0 } else { 1 },
        complementary: matches!(
            case,
            Case::SplitCharts | Case::RetainedComplement | Case::PerspectiveComplement
        ),
        transform: match case {
            Case::FlipRotate => TextureTransform {
                offset: [1., 0.],
                scale: [1., 1.],
                rotation: core::f32::consts::FRAC_PI_2,
            },
            Case::Wrap => TextureTransform {
                offset: [1., 0.5],
                ..Default::default()
            },
            Case::Reversed if panel == 1 => TextureTransform {
                offset: [1., 0.],
                scale: [-1., 1.],
                rotation: 0.,
            },
            _ => TextureTransform::default(),
        },
    });
    Request {
        index,
        intensity,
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
    frame.lights.directionals.push(DirectionalLight {
        direction: if case == Case::Grazing {
            Vec3::new(120. / 169., 0., -119. / 169.)
        } else {
            Vec3::Z
        },
        color: [1.; 3],
        intensity: core::f32::consts::PI
            * if matches!(case, Case::ClampOrder | Case::Extreme) {
                0.25
            } else {
                1.
            },
    });
    frame
}
fn material(case: Case, panel: usize) -> Material {
    Material {
        base_color: if matches!(case, Case::ZeroAlpha | Case::FullMetal | Case::MixedMetal) {
            [0.03125, 0.0625, 0.125, 1.]
        } else {
            [0., 0., 0., 1.]
        },
        metallic: match case {
            Case::FullMetal => 1.,
            Case::MixedMetal => 0.5,
            _ => 0.,
        },
        roughness: 0.5,
        specular: match case {
            Case::ZeroStrength => -0.,
            Case::ClampOrder | Case::Extreme => 0.125,
            Case::UnboundCoat if panel == 1 => 0.,
            Case::Perspective | Case::PerspectiveComplement => 0.5625,
            _ => 0.5,
        },
        specular_color: match case {
            Case::Grazing => [0.; 3],
            Case::ClampOrder => [16., 4., 1.],
            Case::IorOne | Case::Extreme => [f32::MAX; 3],
            _ => [1., 0.5, 0.25],
        },
        ior: match case {
            Case::ClampOrder => 3.,
            Case::IorOne => 1.,
            Case::Extreme => f32::MAX,
            _ => 1.5,
        },
        clearcoat: if case == Case::UnboundCoat && panel == 1 {
            0.25
        } else {
            0.
        },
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
    let node = scene.add_root(Node::new("R85 specular chart")).unwrap();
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
        [16, 28, 48, 36]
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
        Case::Hidden => vec![request(0, case, 0)],
        Case::Partial | Case::SharedOrdinal | Case::UnboundCoat => vec![request(1, case, 0)],
        Case::Reversed => vec![request(2, case, 1), request(1, case, 0)],
        _ if perspective(case) => vec![request(1, case, 0)],
        _ => vec![request(1, case, 0), request(2, case, 1)],
    };
    if case == Case::Budget {
        requests.push(request(0, case, 0));
        for _ in 0..253 {
            requests.push(request(frame.draws.len(), case, 0));
            frame.draws.push(frame.draws[0].clone());
        }
        requests.reverse();
        assert_eq!(requests.len(), 256);
    }
    let i = texture(case, false);
    let c = if case == Case::SharedViews {
        i.clone().with_color_space(ColorSpace::Srgb)
    } else {
        texture(case, true)
    };
    if case == Case::SharedViews {
        assert_eq!(i.rgba().as_ptr(), c.rgba().as_ptr());
        assert_eq!(i.color_space(), ColorSpace::Linear);
        assert_eq!(c.color_space(), ColorSpace::Srgb);
    }
    frame.validate().unwrap();
    Chart {
        frame,
        sources: [i, c],
        requests,
    }
}
// Independent analytic pixel centers, discrete chart equations and transfer:
// never use the renderer's Texture::sample or TextureTransform::apply.
fn uv(case: Case, color: bool, panel: usize, x: f64, y: f64) -> [f64; 2] {
    let (mut u, mut v) = if perspective(case) {
        let s = (x - 16.) / 32.;
        (3. * s / (5. - 2. * s), (y - 28.) / 8.)
    } else {
        ((x - (8. + 24. * panel as f64)) / 24., (y - 20.) / 24.)
    };
    if case == Case::NegativeTiny {
        u = -1. / 1073741824.;
        v = 0.25;
    }
    if color && matches!(case, Case::SplitCharts | Case::RetainedComplement) {
        v = 1. - v;
    }
    match (case, color) {
        (Case::FlipRotate, false) => [1. - u, v],
        (Case::FlipRotate, true) => [1. - v, u],
        (Case::Wrap, false) => [u + 0.5, v],
        (Case::Wrap, true) => [u + 1., v + 0.5],
        (Case::Reversed, true) if panel == 1 => [1. - u, v],
        _ => [u, v],
    }
}
fn index(value: f64, n: u32, mode: AddressMode) -> usize {
    let q = match mode {
        AddressMode::Repeat => value - value.floor(),
        AddressMode::MirrorRepeat => {
            let q = value - 2. * (value / 2.).floor();
            if q <= 1. { q } else { 2. - q }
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
    let strength = f64::from(m.specular);
    let tint = m.specular_color.map(f64::from);
    if !mapped
        || case == Case::Hidden
        || (matches!(
            case,
            Case::Partial | Case::UnboundCoat | Case::SharedOrdinal
        ) && panel == 1)
    {
        return (strength, tint);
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
    let s = if matches!(case, Case::SrgbOnly | Case::LinearOnly) {
        strength
    } else {
        strength * f64::from(fetch(false)[3]) / 255.
    };
    let c = if case == Case::IntensityOnly {
        tint
    } else {
        let rgb = fetch(true);
        std::array::from_fn(|k| tint[k] * decode(rgb[k], encoding(case, true)))
    };
    (s, c)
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
        // 6x6 cells: LCM of 2/3 source dimensions, half shift, flip and rotation.
        for row in 0..6 {
            for col in 0..6 {
                let x = l + col * 4;
                let y = t + row * 4;
                let (strength, tint) =
                    factors(case, panel, f64::from(x) + 2., f64::from(y) + 2., true);
                let mut mat = material(case, panel);
                mat.specular = strength as f32;
                mat.specular_color = tint.map(|c| c as f32);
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
        Case::ZeroStrength | Case::WhiteNeutral | Case::FullMetal | Case::IorOne | Case::Hidden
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
                (16..48).contains(&x) && (28..36).contains(&y)
            } else {
                (8..56).contains(&x) && (20..44).contains(&y) && (case != Case::Back || panel != 0)
            };
            if !inside {
                assert_eq!(target.pixels()[i], [0; 4], "{} clear ({x},{y})", name(case));
                assert_eq!(target.depth()[i].to_bits(), 1.0_f32.to_bits());
                continue;
            }
            let (strength, tint) = factors(case, panel, x as f64 + 0.5, y as f64 + 0.5, mapped);
            let m = material(case, panel);
            let ior = f64::from(m.ior);
            let f0 = ((ior - 1.) / (ior + 1.)).powi(2);
            let metal = f64::from(m.metallic);
            let f90 = metal + (1. - metal) * strength;
            let (nl, nv, nh, vh) = if case == Case::Grazing {
                (5. / 13., 5. / 13., 1., 5. / 13.)
            } else if perspective(case) {
                let sx = (x as f64 + 0.5 - 32.) / 32.;
                let sy = (y as f64 + 0.5 - 32.) / 32.;
                let nv = 1. / (1. + sx * sx + sy * sy).sqrt();
                let nh = ((1. + nv) * 0.5).sqrt();
                (1., nv, nh, nh)
            } else {
                (1., 1., 1., 1.)
            };
            let g = |c: f64| c / (c * (1. - 9. / 32.) + 9. / 32.);
            let distribution =
                (1. / 16.) / (core::f64::consts::PI * (nh * nh * (1. / 16. - 1.) + 1.).powi(2));
            let spec = distribution * g(nl) * g(nv) / (4. * nl * nv);
            let fresnel = (1. - vh).powi(5);
            let light = core::f64::consts::PI
                * if matches!(case, Case::ClampOrder | Case::Extreme) {
                    0.25
                } else {
                    1.
                };
            let [r, g, b] = std::array::from_fn(|k| {
                let base = f64::from(m.base_color[k]);
                let head = (f0 * tint[k]).min(1.) * strength * (1. - metal) + base * metal;
                let f = head + (f90 - head) * fresnel;
                let diffuse = (1. - f) * (1. - metal) * base / core::f64::consts::PI;
                code(if case == Case::UnboundCoat && panel == 1 {
                    0.04
                } else {
                    (diffuse + spec * f) * light * nl
                })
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
    if let Some(dir) = std::env::var_os("TRIA_R85_SPECULAR_MAP_RAW") {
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
