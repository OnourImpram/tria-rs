//! Independent authored coat-map charts, existing scalar references and full attachments.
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
const RED: [u8; 4] = [0, 51, 102, 255];
const GREEN: [u8; 4] = [255, 192, 128, 224];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Case {
    Both,
    AmountOnly,
    RoughnessOnly,
    SameSource,
    SplitCharts,
    RetainedComplement,
    AmountFlip,
    RoughRepeat,
    AmountMirror,
    SourceView,
    AlphaZero,
    WhiteNeutral,
    ZeroAmount,
    ClampFloor,
    Hidden,
    Back,
    Partial,
    Reversed,
    Budget,
    Physical,
    BaseLayer,
    TwoLights,
    NoLights,
    Perspective,
    PerspectiveComplement,
}
pub const CASES: [Case; 25] = [
    Case::Both,
    Case::AmountOnly,
    Case::RoughnessOnly,
    Case::SameSource,
    Case::SplitCharts,
    Case::RetainedComplement,
    Case::AmountFlip,
    Case::RoughRepeat,
    Case::AmountMirror,
    Case::SourceView,
    Case::AlphaZero,
    Case::WhiteNeutral,
    Case::ZeroAmount,
    Case::ClampFloor,
    Case::Hidden,
    Case::Back,
    Case::Partial,
    Case::Reversed,
    Case::Budget,
    Case::Physical,
    Case::BaseLayer,
    Case::TwoLights,
    Case::NoLights,
    Case::Perspective,
    Case::PerspectiveComplement,
];
pub fn name(case: Case) -> &'static str {
    match case {
        Case::Both => "both",
        Case::AmountOnly => "amount-only",
        Case::RoughnessOnly => "roughness-only",
        Case::SameSource => "same-source",
        Case::SplitCharts => "split-charts",
        Case::RetainedComplement => "retained-complement",
        Case::AmountFlip => "amount-flip",
        Case::RoughRepeat => "rough-repeat",
        Case::AmountMirror => "amount-mirror",
        Case::SourceView => "source-view",
        Case::AlphaZero => "alpha-zero",
        Case::WhiteNeutral => "white-neutral",
        Case::ZeroAmount => "zero-amount",
        Case::ClampFloor => "clamp-floor",
        Case::Hidden => "hidden",
        Case::Back => "back",
        Case::Partial => "partial",
        Case::Reversed => "reversed",
        Case::Budget => "budget-256",
        Case::Physical => "physical",
        Case::BaseLayer => "base-layer",
        Case::TwoLights => "two-lights",
        Case::NoLights => "no-lights",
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
    pub amount: Option<Map>,
    pub roughness: Option<Map>,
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
    [16 + panel as i32 * 16, 16, 32 + panel as i32 * 16, 48]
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
            // Exact W=1.5 on the left and 2.5 on the right; X+2Z=-15/4.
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
            normal: Vec3::Z,
            uv: if case == Case::PerspectiveComplement {
                [0.25, 0.25]
            } else {
                [u, v]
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
    if matches!(
        case,
        Case::SameSource | Case::SplitCharts | Case::PerspectiveComplement
    ) {
        mesh = mesh.with_uv1(comp).unwrap();
    } else if case == Case::RetainedComplement {
        mesh = mesh.with_uv1(vec![[0.25, 0.25]; 4]).unwrap();
        mesh.set_source_uv0(Some(comp)).unwrap();
    }
    mesh
}

fn texture(case: Case, second: bool) -> Texture {
    let rgba = (0..4)
        .flat_map(|i| {
            let p = if perspective(case) { i % 2 } else { i };
            let (r, g) = if case == Case::WhiteNeutral {
                (255, 255)
            } else if perspective(case) {
                ([51, 224][p], [224, 208][p])
            } else {
                (RED[p], GREEN[p])
            };
            if second {
                // Independently authored roughness in green; red is a decoy.
                [
                    255 - r,
                    if case == Case::ClampFloor { 0 } else { g },
                    27,
                    if case == Case::AlphaZero { 0 } else { 255 },
                ]
            } else {
                // Same-source case must read independent red/green channels.
                [r, g, 201, if case == Case::AlphaZero { 0 } else { 255 }]
            }
        })
        .collect();
    let wrap = match (case, second) {
        (Case::RoughRepeat, true) => AddressMode::Repeat,
        (Case::AmountMirror, false) => AddressMode::MirrorRepeat,
        _ => AddressMode::ClampToEdge,
    };
    Texture::new(2, 2, rgba)
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_filter(TextureFilter::Nearest)
        .with_address_modes(wrap, AddressMode::ClampToEdge)
        // The explicit source chart, not this PBR-view metadata, is authoritative.
        .with_secondary_uv(case == Case::SourceView)
}

fn request(index: usize, case: Case, panel: usize) -> Request {
    let complement = matches!(
        case,
        Case::SameSource
            | Case::SplitCharts
            | Case::RetainedComplement
            | Case::PerspectiveComplement
    );
    let amount = (case != Case::RoughnessOnly).then_some(Map {
        source: 0,
        complementary: case == Case::PerspectiveComplement,
        transform: match case {
            Case::AmountFlip => TextureTransform {
                offset: [1., 0.],
                scale: [-1., 1.],
                rotation: 0.,
            },
            Case::AmountMirror => TextureTransform {
                offset: [1., 0.],
                ..Default::default()
            },
            _ => TextureTransform::default(),
        },
    });
    let roughness = (case != Case::AmountOnly).then_some(Map {
        source: if case == Case::SameSource { 0 } else { 1 },
        complementary: complement,
        transform: if case == Case::RoughRepeat || (case == Case::Reversed && panel == 1) {
            // Repeat wraps for RoughRepeat; Reversed deliberately uses a distinct clamp/flip.
            if case == Case::RoughRepeat {
                TextureTransform {
                    offset: [0.5, 0.],
                    ..Default::default()
                }
            } else {
                TextureTransform {
                    offset: [1., 0.],
                    scale: [-1., 1.],
                    rotation: 0.,
                }
            }
        } else {
            TextureTransform::default()
        },
    });
    Request {
        index,
        amount,
        roughness,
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
    if case == Case::TwoLights {
        frame.sun = Sun {
            direction: Vec3::Z,
            color: [core::f32::consts::PI, 0., 0.],
        };
        frame.lights.sun = Some(frame.sun);
        frame.lights.directionals.push(DirectionalLight {
            direction: Vec3::Z,
            color: [0., 0.5, 1.],
            intensity: core::f32::consts::PI,
        });
    } else if case != Case::NoLights {
        frame.lights.directionals.push(DirectionalLight {
            direction: Vec3::Z,
            color: [1.; 3],
            intensity: core::f32::consts::PI,
        });
    }
    frame
}

fn material(case: Case) -> Material {
    Material {
        base_color: if case == Case::BaseLayer {
            [0.25, 0.125, 0.0625, 1.]
        } else {
            [0., 0., 0., 1.]
        },
        metallic: 0.,
        roughness: 1.,
        specular: 0.,
        clearcoat: if case == Case::ZeroAmount { 0. } else { 0.25 },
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
    let node = scene.add_root(Node::new("R84 coat-map chart")).unwrap();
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
    if perspective(case) {
        let bounds = [16, 28, 48, 36];
        push(
            &mut scene,
            &mut frame,
            mesh(case, 0, bounds),
            material(case),
            2,
        );
        push(
            &mut scene,
            &mut frame,
            mesh(case, 0, bounds),
            material(case),
            1,
        );
    } else {
        push(
            &mut scene,
            &mut frame,
            mesh(case, 0, rect(0)),
            material(case),
            2,
        );
        for panel in 0..2 {
            push(
                &mut scene,
                &mut frame,
                mesh(case, panel, rect(panel)),
                material(case),
                1,
            );
        }
    }
    let mut requests = match case {
        Case::Hidden => vec![request(0, case, 0)],
        Case::Partial => vec![request(1, case, 0)],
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
    let sources = [texture(case, false), texture(case, true)];
    frame.validate().unwrap();
    Chart {
        frame,
        sources,
        requests,
    }
}

// Independent discrete chart oracle: integer half-panel indices. No renderer
// UV, material sampler, transfer function, or map implementation is called.
fn factors(case: Case, panel: usize, quadrant: usize, mapped: bool) -> (f64, f64) {
    let a = if case == Case::ZeroAmount { 0. } else { 0.25 };
    let r = 0.5;
    if !mapped || case == Case::Hidden || (case == Case::Partial && panel == 1) {
        return (a, r);
    }
    let red_index = if matches!(case, Case::AmountFlip | Case::AmountMirror) {
        quadrant ^ 1
    } else {
        quadrant
    };
    let green_index = if matches!(
        case,
        Case::SameSource | Case::SplitCharts | Case::RetainedComplement
    ) {
        quadrant ^ 2
    } else if case == Case::RoughRepeat || (case == Case::Reversed && panel == 1) {
        quadrant ^ 1
    } else {
        quadrant
    };
    let red = if case == Case::WhiteNeutral {
        255
    } else if perspective(case) {
        [51, 224][quadrant]
    } else {
        RED[red_index]
    };
    let green = if case == Case::WhiteNeutral {
        255
    } else if case == Case::ClampFloor {
        0
    } else if perspective(case) {
        [224, 208][quadrant]
    } else {
        GREEN[green_index]
    };
    (
        if case == Case::RoughnessOnly {
            a
        } else {
            a * f64::from(red) / 255.
        },
        if case == Case::AmountOnly {
            r
        } else {
            r * f64::from(green) / 255.
        },
    )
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
        for quadrant in 0..4 {
            let x = l + (quadrant % 2) as i32 * 8;
            let y = t + (quadrant / 2) as i32 * 16;
            let (a, r) = factors(case, panel, quadrant, true);
            let mut material = material(case);
            // Independent ordinary scalar material, no new API or source texture.
            material.clearcoat = a as f32;
            material.clearcoat_roughness = r as f32;
            push(
                &mut scene,
                &mut frame,
                mesh(case, panel, [x, y, x + 8, y + 16]),
                material,
                1,
            );
        }
    }
    frame.validate().unwrap();
    frame
}

pub fn unchanged_case(case: Case) -> bool {
    matches!(
        case,
        Case::WhiteNeutral | Case::ZeroAmount | Case::Hidden | Case::NoLights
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
            let i = 64 * y + x;
            let panel = usize::from(x >= 32);
            let inside = (16..48).contains(&x)
                && if perspective(case) {
                    (28..36).contains(&y)
                } else {
                    (16..48).contains(&y) && (case != Case::Back || panel != 0)
                };
            if !inside {
                assert_eq!(target.pixels()[i], [0; 4], "{} clear ({x},{y})", name(case));
                assert_eq!(target.depth()[i].to_bits(), 1.0_f32.to_bits());
                continue;
            }
            let s = (x as f64 + 0.5 - 16.) / 32.;
            let quadrant = if perspective(case) {
                // Independent projective quotient; orthographic sampling would
                // switch at x=32 instead of the true x=36.
                usize::from(3. * s / (5. - 2. * s) >= 0.5)
            } else {
                usize::from(x % 16 >= 8) + 2 * usize::from(y >= 32)
            };
            let (amount, roughness) = factors(case, panel, quadrant, mapped);
            let roughness = roughness.clamp(0.045, 1.);
            // The fixture uses +Z normal and light. For orthographic view
            // nh=vh=1. For perspective, the halfway cosine is sqrt((1+nv)/2).
            let nv = if perspective(case) {
                let sx = (x as f64 + 0.5 - 32.) / 32.;
                let sy = (y as f64 + 0.5 - 32.) / 32.;
                1. / (1. + sx * sx + sy * sy).sqrt()
            } else {
                1.
            };
            let nh = ((1. + nv) * 0.5).sqrt();
            let ca2 = roughness.powi(4);
            let denominator = core::f64::consts::PI * (nh * nh * (ca2 - 1.) + 1.).powi(2);
            let f = 0.04 + 0.96 * (1. - nh).powi(5);
            let coat = amount * ca2 / denominator.max(1e-5) * f * 0.25 * core::f64::consts::PI;
            let base = if case == Case::BaseLayer {
                [0.25, 0.125, 0.0625]
            } else {
                [0.; 3]
            };
            let radiance = if case == Case::TwoLights {
                [1., 0.5, 1.]
            } else if case == Case::NoLights {
                [0.; 3]
            } else {
                [1.; 3]
            };
            let [r, g, b] =
                std::array::from_fn(|k| code((base[k] * (1. - amount * f) + coat) * radiance[k]));
            assert_eq!(
                target.pixels()[i],
                [r, g, b, 255],
                "{} color ({x},{y})",
                name(case)
            );
            if perspective(case) {
                let d = 0.5 + 0.4 * s;
                assert!(
                    (f64::from(target.depth()[i]) - d).abs() < 2e-7,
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
    if let Some(dir) = std::env::var_os("TRIA_R84_CLEARCOAT_MAP_RAW") {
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
