//! Authored Toon-gradient charts and independent full-attachment oracle.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, DirectionalLight, Draw, Frame, Material, NodeShadows, ShadingModel,
    SoftwareFramebuffer, Sun, Texture, TextureFilter, ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: [u32; 2] = [64, 64];
pub const SENTINEL: ([u8; 4], u32) = ([13, 31, 55, 79], 0x7fc0_2345);
const RED: [u8; 4] = [32, 224, 96, 160];
const ALTERNATE: [u8; 4] = [160, 96, 224, 32];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Case {
    Ramp,
    ReverseLight,
    Sun,
    TwoLights,
    OneTexel,
    ZeroRed,
    FullRed,
    OtherChannels,
    SourceView,
    Hidden,
    Back,
    Partial,
    Reversed,
    Budget,
    EndPositive,
    EndNegative,
    ZeroDot,
    Width256,
    NormalizedLight,
    StepsOne,
    Rotate,
    VertexTint,
    Perspective,
    NoLights,
    FourLights,
}
pub const CASES: [Case; 25] = [
    Case::Ramp,
    Case::ReverseLight,
    Case::Sun,
    Case::TwoLights,
    Case::OneTexel,
    Case::ZeroRed,
    Case::FullRed,
    Case::OtherChannels,
    Case::SourceView,
    Case::Hidden,
    Case::Back,
    Case::Partial,
    Case::Reversed,
    Case::Budget,
    Case::EndPositive,
    Case::EndNegative,
    Case::ZeroDot,
    Case::Width256,
    Case::NormalizedLight,
    Case::StepsOne,
    Case::Rotate,
    Case::VertexTint,
    Case::Perspective,
    Case::NoLights,
    Case::FourLights,
];
pub fn name(case: Case) -> &'static str {
    match case {
        Case::Ramp => "ramp",
        Case::ReverseLight => "reverse-light",
        Case::Sun => "sun",
        Case::TwoLights => "two-lights",
        Case::OneTexel => "one-texel",
        Case::ZeroRed => "zero-red",
        Case::FullRed => "full-red",
        Case::OtherChannels => "other-channels",
        Case::SourceView => "source-view",
        Case::Hidden => "hidden",
        Case::Back => "back",
        Case::Partial => "partial",
        Case::Reversed => "reversed",
        Case::Budget => "budget-256",
        Case::EndPositive => "end-positive",
        Case::EndNegative => "end-negative",
        Case::ZeroDot => "zero-dot",
        Case::Width256 => "width-256",
        Case::NormalizedLight => "normalized-light",
        Case::StepsOne => "steps-one",
        Case::Rotate => "rotate",
        Case::VertexTint => "vertex-tint",
        Case::Perspective => "perspective",
        Case::NoLights => "no-lights",
        Case::FourLights => "four-lights",
    }
}

pub struct Chart {
    pub frame: Frame,
    pub sources: [Texture; 2],
    // (original draw ordinal, independent source ordinal), before visibility filtering.
    pub requests: Vec<(usize, usize)>,
}

fn normal(case: Case, panel: usize) -> Vec3 {
    if matches!(case, Case::EndPositive | Case::EndNegative | Case::ZeroDot) {
        return Vec3::Z;
    }
    let [x, z] = [
        [-4. / 5., 3. / 5.],
        [-5. / 13., 12. / 13.],
        [5. / 13., 12. / 13.],
        [4. / 5., 3. / 5.],
    ][panel];
    Vec3::new(x, 0., z)
}

fn model(case: Case) -> Mat4 {
    if case == Case::Rotate {
        // Exact 90-degree +Z turn; the world normal's y is the authored x.
        Mat4::from_cols([
            0., 1., 0., 0., -1., 0., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.,
        ])
    } else {
        Mat4::IDENTITY
    }
}

fn quad(case: Case, panel: usize) -> MeshData {
    let left = (panel * 16) as f32;
    let right = left + 16.;
    let screen = [(left, 48.), (right, 48.), (right, 16.), (left, 16.)];
    let vertices = screen.map(|(x, y)| {
        let mut x = x / 32. - 1.;
        let mut y = 1. - y / 32.;
        if case == Case::Perspective {
            x *= 2.;
            y *= 2.;
        }
        let position = if case == Case::Rotate {
            Vec3::new(y, -x, -2.)
        } else {
            Vec3::new(x, y, -2.)
        };
        Vertex {
            position,
            normal: normal(case, panel),
            // Deliberately constant and unrelated to the signed normal/light dot.
            uv: [0.875, 0.25],
        }
    });
    let indices = if case == Case::Back && panel == 0 {
        vec![0, 2, 1, 0, 3, 2]
    } else {
        vec![0, 1, 2, 0, 2, 3]
    };
    let mut mesh = MeshData::from_vertices(vertices.to_vec(), indices).unwrap();
    if case == Case::VertexTint {
        mesh = mesh.with_colors(vec![[0.5, 1., 0.5, 1.]; 4]).unwrap();
    }
    mesh
}

fn texture(case: Case, alternate: bool) -> Texture {
    let red = if alternate {
        ALTERNATE.to_vec()
    } else {
        match case {
            Case::OneTexel => vec![137],
            Case::ZeroRed => vec![0],
            Case::FullRed => vec![255],
            Case::Width256 => {
                // Independent signed-dot coordinates select 25, 78, 177, 230.
                let mut row = vec![17; 256];
                for (index, value) in [25, 78, 177, 230].into_iter().zip(RED) {
                    row[index] = value;
                }
                row
            }
            _ => RED.to_vec(),
        }
    };
    let width = red.len() as u32;
    let rgba = red
        .into_iter()
        .enumerate()
        .flat_map(|(i, r)| {
            if case == Case::OtherChannels {
                [r, 0, 255, 0]
            } else {
                [r, (i % 4 * 71) as u8, (255 - i % 4 * 47) as u8, 255]
            }
        })
        .collect();
    Texture::new(width, 1, rgba)
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_filter(TextureFilter::Nearest)
        .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge)
        .with_secondary_uv(case == Case::SourceView)
}

pub fn directional(direction: Vec3, color: [f32; 3]) -> DirectionalLight {
    DirectionalLight {
        direction,
        color,
        intensity: core::f32::consts::PI,
    }
}

fn base_frame(case: Case) -> Frame {
    let projection = if case == Case::Perspective {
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
    let direction = match case {
        Case::ReverseLight => -Vec3::X,
        Case::EndPositive => Vec3::Z,
        Case::EndNegative => -Vec3::Z,
        Case::Rotate => Vec3::Y,
        Case::NormalizedLight => Vec3::X * 4.,
        _ => Vec3::X,
    };
    match case {
        Case::Sun => {
            frame.sun = Sun {
                direction,
                color: [core::f32::consts::PI; 3],
            };
            frame.lights.sun = Some(frame.sun);
        }
        Case::TwoLights => {
            frame
                .lights
                .directionals
                .push(directional(Vec3::X, [1., 0., 0.]));
            frame
                .lights
                .directionals
                .push(directional(-Vec3::X, [0., 1., 1.]));
        }
        Case::FourLights => {
            frame.lights.directionals = vec![directional(direction, [0.25; 3]); 4];
        }
        Case::NoLights => {}
        _ => frame
            .lights
            .directionals
            .push(directional(direction, [1.; 3])),
    }
    frame
}

fn material(case: Case) -> Material {
    Material {
        base_color: [1., 0.5, 0.25, 1.],
        metallic: 0.,
        roughness: 1.,
        specular: 0.,
        shading_model: ShadingModel::Toon {
            steps: if case == Case::StepsOne { 1 } else { 3 },
        },
        ..Default::default()
    }
}

fn push(
    scene: &mut Scene,
    frame: &mut Frame,
    mesh: MeshData,
    material: Material,
    model: Mat4,
    layer: u32,
) {
    let node = scene
        .add_root(Node::new("R83 toon gradient chart"))
        .unwrap();
    frame.draws.push(
        Draw::new(node, Arc::new(mesh), Arc::new(material), model)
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
    push(
        &mut scene,
        &mut frame,
        quad(case, 1),
        material(case),
        model(case),
        2,
    );
    for panel in 0..4 {
        push(
            &mut scene,
            &mut frame,
            quad(case, panel),
            material(case),
            model(case),
            1,
        );
    }
    let mut requests = match case {
        Case::Hidden => vec![(0, 0)],
        Case::Partial => vec![(1, 0), (3, 0)],
        Case::Reversed => vec![(4, 1), (3, 0), (2, 1), (1, 0)],
        _ => vec![(1, 0), (2, 0), (3, 0), (4, 0)],
    };
    if case == Case::Budget {
        requests.push((0, 0));
        for _ in 0..251 {
            requests.push((frame.draws.len(), 0));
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

// Independent literal selected red factors, not the production sampler or
// a reimplementation of its coordinate arithmetic. These follow the four
// mathematically signed normal/direction dot products described above.
fn gradient_factor(case: Case, panel: usize, reverse: bool) -> f64 {
    let r = match case {
        Case::OneTexel => 137,
        Case::ZeroRed => 0,
        Case::FullRed => 255,
        Case::EndPositive => 160,
        Case::EndNegative => 32,
        Case::ZeroDot => 96,
        _ => {
            let p = if reverse { 3 - panel } else { panel };
            if case == Case::Reversed && !panel.is_multiple_of(2) {
                ALTERNATE[p]
            } else {
                RED[p]
            }
        }
    };
    f64::from(r) / 255.
}

fn band(case: Case, panel: usize, reverse: bool) -> f64 {
    match case {
        Case::EndPositive => 1.,
        Case::EndNegative | Case::ZeroDot => 0.,
        _ => {
            let p = if reverse { 3 - panel } else { panel };
            if case == Case::StepsOne {
                [0., 0., 0., 1.][p]
            } else {
                [0., 0., 1. / 3., 2. / 3.][p]
            }
        }
    }
}

fn expected_linear(case: Case, panel: usize, mapped: bool) -> [f64; 3] {
    if case == Case::NoLights {
        return [0.; 3];
    }
    let mapped =
        mapped && case != Case::Hidden && (case != Case::Partial || panel.is_multiple_of(2));
    let factor = |reverse| {
        if mapped {
            gradient_factor(case, panel, reverse)
        } else {
            band(case, panel, reverse)
        }
    };
    let forward = factor(case == Case::ReverseLight);
    let backward = factor(true);
    let tint = if case == Case::VertexTint {
        [0.5, 0.5, 0.125]
    } else {
        [1., 0.5, 0.25]
    };
    let factors = if case == Case::TwoLights {
        [forward, backward, backward]
    } else {
        [forward; 3]
    };
    std::array::from_fn(|i| tint[i] * factors[i])
}

pub fn baked_reference(case: Case) -> Frame {
    let mut frame = base_frame(case);
    let mut scene = Scene::new();
    for panel in 0..4 {
        let rgb = expected_linear(case, panel, true).map(|v| v as f32);
        // Independently authored unlit tint. Remove original vertex tint to
        // avoid multiplying the already baked factor a second time.
        let mesh = quad(
            if case == Case::VertexTint {
                Case::Ramp
            } else {
                case
            },
            panel,
        );
        push(
            &mut scene,
            &mut frame,
            mesh,
            Material {
                base_color: [rgb[0], rgb[1], rgb[2], 1.],
                unlit: true,
                shading_model: ShadingModel::Unlit,
                ..Default::default()
            },
            model(case),
            1,
        );
    }
    frame.validate().unwrap();
    frame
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
            let panel = x / 16;
            let covered = (16..48).contains(&y) && (case != Case::Back || panel != 0);
            let (color, depth) = if covered {
                let [r, g, b] = expected_linear(case, panel, mapped).map(code);
                (
                    [r, g, b, 255],
                    if case == Case::Perspective {
                        0.75_f32
                    } else {
                        0.5_f32
                    },
                )
            } else {
                ([0; 4], 1.0_f32)
            };
            let i = 64 * y + x;
            assert_eq!(target.pixels()[i], color, "{} color ({x},{y})", name(case));
            assert_eq!(
                target.depth()[i].to_bits(),
                depth.to_bits(),
                "{} depth ({x},{y})",
                name(case)
            );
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
    if let Some(dir) = std::env::var_os("TRIA_R83_TOON_GRADIENT_RAW") {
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
