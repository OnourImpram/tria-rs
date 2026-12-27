//! Independently authored CPU straight-alpha blend charts; no product helper is used.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    Draw, Frame, Material, NodeShadows, ShadingModel, SoftwareFramebuffer, Texture, TextureFilter,
    ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: [u32; 2] = [64, 64];
const CENTER: [i32; 4] = [16, 16, 48, 48];
const FULL: [i32; 4] = [0, 0, 64, 64];
const LEFT: [i32; 4] = [8, 16, 36, 40];
const RIGHT: [i32; 4] = [28, 24, 56, 48];
const INNER: [i32; 4] = [24, 24, 40, 40];
const BLUE: [f32; 4] = [0., 0., 0.25, 1.];
const RED: [f32; 4] = [1., 0., 0., 0.5];
const GREEN: [f32; 4] = [0., 1., 0., 0.5];
const SENTINEL: ([u8; 4], u32) = ([11, 29, 47, 83], 0x7fc0_1234);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Case {
    Single,
    BeforeOpaque,
    Overlap,
    OverlapReverse,
    RequestReverse,
    FractionalClear,
    AlphaOnly,
    ZeroAlpha,
    FullAlpha,
    Back,
    DoubleBack,
    EqualDepth,
    Behind,
    Hidden,
    MixedOrdinary,
    TextureAlpha,
    TextureRepeat,
    Perspective,
    Budget,
    Saturation,
    NativeUnlit,
}
pub const CASES: [Case; 21] = [
    Case::Single,
    Case::BeforeOpaque,
    Case::Overlap,
    Case::OverlapReverse,
    Case::RequestReverse,
    Case::FractionalClear,
    Case::AlphaOnly,
    Case::ZeroAlpha,
    Case::FullAlpha,
    Case::Back,
    Case::DoubleBack,
    Case::EqualDepth,
    Case::Behind,
    Case::Hidden,
    Case::MixedOrdinary,
    Case::TextureAlpha,
    Case::TextureRepeat,
    Case::Perspective,
    Case::Budget,
    Case::Saturation,
    Case::NativeUnlit,
];
pub fn name(case: Case) -> &'static str {
    match case {
        Case::Single => "single",
        Case::BeforeOpaque => "before-opaque",
        Case::Overlap => "overlap",
        Case::OverlapReverse => "overlap-reverse",
        Case::RequestReverse => "request-reverse",
        Case::FractionalClear => "fractional-clear",
        Case::AlphaOnly => "alpha-only",
        Case::ZeroAlpha => "zero-alpha",
        Case::FullAlpha => "full-alpha",
        Case::Back => "back",
        Case::DoubleBack => "double-back",
        Case::EqualDepth => "equal-depth",
        Case::Behind => "behind",
        Case::Hidden => "hidden",
        Case::MixedOrdinary => "mixed-ordinary",
        Case::TextureAlpha => "texture-alpha",
        Case::TextureRepeat => "texture-repeat",
        Case::Perspective => "perspective",
        Case::Budget => "budget-256",
        Case::Saturation => "late-clamp",
        Case::NativeUnlit => "native-unlit",
    }
}

fn mesh(rect: [i32; 4], z: f32, reverse: bool) -> MeshData {
    let [l, t, r, b] = rect;
    let points = [
        (l, b, 0., 1.),
        (r, b, 1., 1.),
        (r, t, 1., 0.),
        (l, t, 0., 0.),
    ];
    let vertices = points.map(|(x, y, u, v)| Vertex {
        position: Vec3::new(x as f32 / 32. - 1., 1. - y as f32 / 32., z),
        normal: Vec3::Z,
        uv: [u, v],
    });
    let indices = if reverse {
        vec![0, 2, 1, 0, 3, 2]
    } else {
        vec![0, 1, 2, 0, 2, 3]
    };
    MeshData::from_vertices(vertices.to_vec(), indices).unwrap()
}

fn perspective_mesh() -> MeshData {
    let corners = [
        (-0.5, -0.5, 1.5),
        (0.5, -0.5, 2.5),
        (0.5, 0.5, 2.5),
        (-0.5, 0.5, 1.5),
    ];
    let vertices = corners.map(|(x, y, w)| Vertex {
        position: Vec3::new(x * w, y * w, -w),
        normal: Vec3::Z,
        uv: [0., 0.],
    });
    MeshData::from_vertices(vertices.to_vec(), vec![0, 1, 2, 0, 2, 3])
        .unwrap()
        .with_colors(vec![
            [1., 1., 1., 0.25],
            [1., 1., 1., 0.75],
            [1., 1., 1., 0.75],
            [1., 1., 1., 0.25],
        ])
        .unwrap()
}

fn material(color: [f32; 4], blend: bool) -> Material {
    Material {
        base_color: color,
        blend,
        unlit: true,
        ..Default::default()
    }
}
fn push(
    scene: &mut Scene,
    frame: &mut Frame,
    mesh: MeshData,
    material: Material,
    layer: u32,
) -> usize {
    let node = scene
        .add_root(Node::new("R78 authored blend chart"))
        .unwrap();
    let draw = Draw::new(node, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY)
        .unwrap()
        .with_shadows(NodeShadows {
            cast: false,
            receive: false,
        })
        .with_layer_mask(layer);
    let ordinal = frame.draws.len();
    frame.draws.push(draw);
    ordinal
}

pub fn chart(case: Case) -> (Frame, Vec<usize>) {
    let projection = if case == Case::Perspective {
        let mut p = Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1., 1., 3.).unwrap();
        p.elements[0] = 1.;
        p.elements[5] = 1.;
        p
    } else {
        Mat4::orthographic_rh_zo(-1., 1., -1., 1., 1., 5.).unwrap()
    };
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    frame.layer_mask = 1;
    frame.clear = [0.; 4];
    frame.ambient = [0.; 3];
    frame.sun.color = [0.; 3];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.post_process.outline_width = 0.;
    let mut scene = Scene::new();
    let hidden = push(
        &mut scene,
        &mut frame,
        mesh(FULL, -1.5, false),
        material([1., 1., 0., 0.5], true),
        2,
    );
    assert_eq!(hidden, 0);
    let blue = |s: &mut Scene, f: &mut Frame, z| {
        push(s, f, mesh(FULL, z, false), material(BLUE, false), 1)
    };
    let red =
        |s: &mut Scene, f: &mut Frame| push(s, f, mesh(CENTER, -2., false), material(RED, true), 1);
    let requests = match case {
        Case::BeforeOpaque => {
            let r = red(&mut scene, &mut frame);
            blue(&mut scene, &mut frame, -4.);
            vec![r]
        }
        Case::FractionalClear | Case::AlphaOnly | Case::Perspective => {
            frame.clear = if case == Case::AlphaOnly {
                [0., 0., 0., 0.25]
            } else {
                [0., 0., 0.25, 0.25]
            };
            let i = match case {
                Case::Perspective => push(
                    &mut scene,
                    &mut frame,
                    perspective_mesh(),
                    material([1., 0., 0., 1.], true),
                    1,
                ),
                Case::AlphaOnly => push(
                    &mut scene,
                    &mut frame,
                    mesh(CENTER, -2., false),
                    material([0., 0., 0., 0.5], true),
                    1,
                ),
                _ => red(&mut scene, &mut frame),
            };
            vec![i]
        }
        Case::Overlap | Case::OverlapReverse | Case::RequestReverse => {
            blue(&mut scene, &mut frame, -4.);
            let left = |s: &mut Scene, f: &mut Frame| {
                push(s, f, mesh(LEFT, -2., false), material(RED, true), 1)
            };
            let right = |s: &mut Scene, f: &mut Frame| {
                push(s, f, mesh(RIGHT, -2., false), material(GREEN, true), 1)
            };
            if case == Case::OverlapReverse {
                vec![right(&mut scene, &mut frame), left(&mut scene, &mut frame)]
            } else {
                let l = left(&mut scene, &mut frame);
                let r = right(&mut scene, &mut frame);
                if case == Case::RequestReverse {
                    vec![r, l]
                } else {
                    vec![l, r]
                }
            }
        }
        Case::Hidden => {
            blue(&mut scene, &mut frame, -4.);
            red(&mut scene, &mut frame);
            vec![hidden]
        }
        Case::Saturation => {
            // An intermediate HDR sum above one must not be clamped before a
            // later, ordinary unbound black source-over draw multiplies it.
            push(
                &mut scene,
                &mut frame,
                mesh(FULL, -4., false),
                material([0.5, 0., 0., 1.], false),
                1,
            );
            let a = red(&mut scene, &mut frame);
            let b = red(&mut scene, &mut frame);
            push(
                &mut scene,
                &mut frame,
                mesh(CENTER, -2., false),
                material([0., 0., 0., 0.5], true),
                1,
            );
            vec![a, b]
        }
        Case::MixedOrdinary => {
            blue(&mut scene, &mut frame, -4.);
            let r = red(&mut scene, &mut frame);
            push(
                &mut scene,
                &mut frame,
                mesh(INNER, -1.5, false),
                material(GREEN, true),
                1,
            );
            vec![r]
        }
        Case::Budget => {
            blue(&mut scene, &mut frame, -4.);
            let r = red(&mut scene, &mut frame);
            let mut ids = vec![hidden, r];
            for _ in 0..254 {
                ids.push(frame.draws.len());
                frame.draws.push(frame.draws[hidden].clone());
            }
            assert_eq!(ids.len(), 256);
            ids.reverse();
            ids
        }
        _ => {
            blue(
                &mut scene,
                &mut frame,
                if case == Case::EqualDepth { -2. } else { -4. },
            );
            let mut mat = material(RED, true);
            match case {
                Case::ZeroAlpha => mat.base_color[3] = 0.,
                Case::FullAlpha => mat.base_color[3] = 1.,
                Case::Back | Case::DoubleBack => mat.double_sided = case == Case::DoubleBack,
                Case::TextureAlpha | Case::TextureRepeat => {
                    mat.texture = Some(Arc::new(
                        Texture::new(2, 1, vec![255, 255, 255, 0, 255, 255, 255, 255])
                            .unwrap()
                            .with_filter(TextureFilter::Nearest),
                    ));
                    if case == Case::TextureRepeat {
                        mat.base_color_uv.offset = [0.5, 0.];
                    }
                }
                Case::NativeUnlit => {
                    mat.unlit = false;
                    mat.shading_model = ShadingModel::Unlit;
                }
                _ => {}
            }
            let back = matches!(case, Case::Back | Case::DoubleBack);
            let z = if case == Case::Behind { -4.5 } else { -2. };
            vec![push(&mut scene, &mut frame, mesh(CENTER, z, back), mat, 1)]
        }
    };
    frame.validate().unwrap();
    (frame, requests)
}

fn rgba(linear: [f64; 4]) -> [u8; 4] {
    let encode = |v: f64| {
        let s = if v <= 0.0031308 {
            12.92 * v
        } else {
            1.055 * v.powf(1. / 2.4) - 0.055
        };
        (s.clamp(0., 1.) * 255.).round() as u8
    };
    [
        encode(linear[0]),
        encode(linear[1]),
        encode(linear[2]),
        (linear[3].clamp(0., 1.) * 255.).round() as u8,
    ]
}
fn covered(x: i32, y: i32, rect: [i32; 4]) -> bool {
    let [l, t, r, b] = rect;
    (l..r).contains(&x) && (t..b).contains(&y)
}
fn old_or<T>(additive: bool, old: T, new: T) -> T {
    if additive { new } else { old }
}
fn expected(case: Case, additive: bool, x: i32, y: i32) -> ([u8; 4], f32) {
    let center = covered(x, y, CENTER);
    let blue = [0., 0., 0.25, 1.];
    let single = old_or(additive, [0.5, 0., 0.125, 1.], [0.5, 0., 0.25, 1.]);
    let (color, depth) = match case {
        Case::BeforeOpaque | Case::Back | Case::Behind | Case::EqualDepth => {
            (blue, if case == Case::EqualDepth { 0.25 } else { 0.75 })
        }
        Case::ZeroAlpha => (blue, 0.75),
        Case::Hidden => (if center { [0.5, 0., 0.125, 1.] } else { blue }, 0.75),
        Case::Overlap | Case::OverlapReverse | Case::RequestReverse => {
            let left = covered(x, y, LEFT);
            let right = covered(x, y, RIGHT);
            let c = match (left, right) {
                (true, true) => old_or(
                    additive,
                    if case == Case::OverlapReverse {
                        [0.5, 0.25, 0.0625, 1.]
                    } else {
                        [0.25, 0.5, 0.0625, 1.]
                    },
                    [0.5, 0.5, 0.25, 1.],
                ),
                (true, false) => single,
                (false, true) => old_or(additive, [0., 0.5, 0.125, 1.], [0., 0.5, 0.25, 1.]),
                _ => blue,
            };
            (c, 0.75)
        }
        Case::FractionalClear => (
            if center {
                old_or(additive, [0.5, 0., 0.125, 0.625], [0.5, 0., 0.25, 0.75])
            } else {
                [0., 0., 0.25, 0.25]
            },
            1.,
        ),
        Case::AlphaOnly => (
            [
                0.,
                0.,
                0.,
                if center {
                    old_or(additive, 0.625, 0.75)
                } else {
                    0.25
                },
            ],
            1.,
        ),
        Case::FullAlpha => (
            if center {
                old_or(additive, [1., 0., 0., 1.], [1., 0., 0.25, 1.])
            } else {
                blue
            },
            0.75,
        ),
        Case::MixedOrdinary => (
            if covered(x, y, INNER) {
                old_or(additive, [0.25, 0.5, 0.0625, 1.], [0.25, 0.5, 0.125, 1.])
            } else if center {
                single
            } else {
                blue
            },
            0.75,
        ),
        Case::TextureAlpha | Case::TextureRepeat => {
            let active = center
                && if case == Case::TextureAlpha {
                    x >= 32
                } else {
                    x < 32
                };
            (if active { single } else { blue }, 0.75)
        }
        Case::Perspective => {
            // Screen center's rational local x. Perspective interpolation
            // between W=1.5 and 2.5 yields u=3s/(5-2s).
            let s = f64::from(2 * x + 1 - 32) / 64.;
            let a = 0.25 + 0.5 * (3. * s / (5. - 2. * s));
            (
                if center {
                    old_or(
                        additive,
                        [a, 0., 0.25 * (1. - a), a + 0.25 * (1. - a)],
                        [a, 0., 0.25, a + 0.25],
                    )
                } else {
                    [0., 0., 0.25, 0.25]
                },
                1.,
            )
        }
        Case::Saturation => (
            [
                if center {
                    old_or(additive, 0.4375, 0.75)
                } else {
                    0.5
                },
                0.,
                0.,
                1.,
            ],
            0.75,
        ),
        Case::Single | Case::DoubleBack | Case::Budget | Case::NativeUnlit => {
            (if center { single } else { blue }, 0.75)
        }
    };
    (rgba(color), depth)
}

pub fn check(fb: &SoftwareFramebuffer, case: Case, additive: bool) {
    for y in 0..64 {
        for x in 0..64 {
            let i = (64 * y + x) as usize;
            let (color, depth) = expected(case, additive, x, y);
            assert_eq!(fb.pixels()[i], color, "{} color ({x},{y})", name(case));
            assert_eq!(
                fb.depth()[i].to_bits(),
                depth.to_bits(),
                "{} depth ({x},{y})",
                name(case)
            );
        }
    }
}
pub fn ordinary(frame: &Frame, workers: usize) -> SoftwareFramebuffer {
    let mut fb = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    fb.render_with_workers(frame, workers).unwrap();
    fb
}
pub fn exact(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert_eq!(a.pixels(), b.pixels());
    assert!(
        a.depth()
            .iter()
            .zip(b.depth())
            .all(|(x, y)| x.to_bits() == y.to_bits())
    );
}
pub fn sentinel() -> SoftwareFramebuffer {
    let mut fb = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    fb.clear(SENTINEL.0, f32::from_bits(SENTINEL.1));
    fb
}
pub fn unchanged(fb: &SoftwareFramebuffer) {
    assert!(fb.pixels().iter().all(|c| *c == SENTINEL.0));
    assert!(fb.depth().iter().all(|d| d.to_bits() == SENTINEL.1));
}
pub fn record(name: &str, worker: usize, fb: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R78_ADDITIVE_MESH_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let depth: Vec<u8> = fb
            .depth()
            .iter()
            .flat_map(|d| d.to_bits().to_le_bytes())
            .collect();
        std::fs::write(dir.join(format!("{name}-w{worker}.rgba")), fb.rgba8()).unwrap();
        std::fs::write(dir.join(format!("{name}-w{worker}.depth")), depth).unwrap();
    }
}
