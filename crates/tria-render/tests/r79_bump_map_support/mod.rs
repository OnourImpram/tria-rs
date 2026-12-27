//! Independently authored scalar-height normal/lighting charts, not renderer internals.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, DirectionalLight, Draw, Frame, Material, NodeShadows, ShadingModel,
    SoftwareFramebuffer, Texture, TextureFilter, TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: [u32; 2] = [64, 64];
const CENTER: [i32; 4] = [16, 16, 48, 48];
const STRIP: [i32; 4] = [16, 28, 48, 36];
const CLEAR: [u8; 4] = [0; 4];
const FLAT: [u8; 4] = [128, 128, 255, 255];
const SENTINEL: ([u8; 4], u32) = ([11, 29, 47, 83], 0x7fc0_1234);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Case {
    XClamp,
    XRepeat,
    XMirror,
    YClamp,
    Checker,
    Negative,
    ZeroScale,
    ConstantRed,
    OtherChannels,
    RepeatOffset,
    UFlip,
    Complementary,
    RetainedComplementary,
    ConstantUv,
    TextureFlag,
    Hidden,
    Back,
    LitZ,
    LitX,
    Perspective,
    PriorNormal,
    PairReversed,
    Budget,
}

pub const CASES: [Case; 23] = [
    Case::XClamp,
    Case::XRepeat,
    Case::XMirror,
    Case::YClamp,
    Case::Checker,
    Case::Negative,
    Case::ZeroScale,
    Case::ConstantRed,
    Case::OtherChannels,
    Case::RepeatOffset,
    Case::UFlip,
    Case::Complementary,
    Case::RetainedComplementary,
    Case::ConstantUv,
    Case::TextureFlag,
    Case::Hidden,
    Case::Back,
    Case::LitZ,
    Case::LitX,
    Case::Perspective,
    Case::PriorNormal,
    Case::PairReversed,
    Case::Budget,
];

pub fn name(case: Case) -> &'static str {
    match case {
        Case::XClamp => "x-clamp",
        Case::XRepeat => "x-repeat",
        Case::XMirror => "x-mirror",
        Case::YClamp => "y-clamp",
        Case::Checker => "checker",
        Case::Negative => "negative",
        Case::ZeroScale => "zero-scale",
        Case::ConstantRed => "constant-red",
        Case::OtherChannels => "other-channels",
        Case::RepeatOffset => "repeat-offset",
        Case::UFlip => "u-flip",
        Case::Complementary => "complementary",
        Case::RetainedComplementary => "retained-complementary",
        Case::ConstantUv => "constant-uv",
        Case::TextureFlag => "texture-flag",
        Case::Hidden => "hidden",
        Case::Back => "back",
        Case::LitZ => "lit-z",
        Case::LitX => "lit-x",
        Case::Perspective => "perspective",
        Case::PriorNormal => "prior-normal",
        Case::PairReversed => "pair-reversed",
        Case::Budget => "budget-256",
    }
}

#[derive(Clone, Copy)]
pub struct Request {
    pub index: usize,
    pub complementary: bool,
    pub scale: f32,
    pub transform: TextureTransform,
}

pub struct Chart {
    pub frame: Frame,
    pub source: Texture,
    pub requests: Vec<Request>,
}

fn request(index: usize, case: Case) -> Request {
    Request {
        index,
        complementary: matches!(case, Case::Complementary | Case::RetainedComplementary),
        scale: match case {
            Case::Negative => -1.,
            Case::ZeroScale => 0.,
            _ => 1.,
        },
        transform: match case {
            Case::RepeatOffset => TextureTransform {
                offset: [1. / 32., 0.],
                ..Default::default()
            },
            Case::UFlip => TextureTransform {
                offset: [1., 0.],
                scale: [-1., 1.],
                rotation: 0.,
            },
            _ => TextureTransform::default(),
        },
    }
}

fn mesh(rect: [i32; 4], case: Case, normal: Vec3) -> MeshData {
    let [l, t, r, b] = rect;
    let points = [
        (l, b, 0., 1.),
        (r, b, 1., 1.),
        (r, t, 1., 0.),
        (l, t, 0., 0.),
    ];
    let constant_uv = matches!(
        case,
        Case::Complementary | Case::RetainedComplementary | Case::ConstantUv
    );
    let vertices = points.map(|(x, y, u, v)| Vertex {
        position: Vec3::new(x as f32 / 32. - 1., 1. - y as f32 / 32., -2.),
        normal,
        uv: if constant_uv { [0.; 2] } else { [u, v] },
    });
    let indices = if case == Case::Back {
        vec![0, 2, 1, 0, 3, 2]
    } else {
        vec![0, 1, 2, 0, 2, 3]
    };
    let mut result = MeshData::from_vertices(vertices.to_vec(), indices).unwrap();
    let authored = points.map(|(_, _, u, v)| [u, v]).to_vec();
    if case == Case::Complementary {
        result = result.with_uv1(authored).unwrap();
    } else if case == Case::RetainedComplementary {
        result = result.with_uv1(vec![[0.; 2]; 4]).unwrap();
        result.set_source_uv0(Some(authored)).unwrap();
    } else if case == Case::PriorNormal {
        result = result.with_tangents(vec![[1., 0., 0., 1.]; 4]).unwrap();
    }
    result
}

fn perspective_mesh() -> MeshData {
    // A flat slanted world plane X + 2Z = -15/4 projects to a 32x8 strip.
    // Positive homogeneous W varies from 1.5 to 2.5. Authored normal is exact
    // direction (1, 0, 2), normalized independently of the height map.
    let positions = [
        (-0.5, -0.125, 1.5, 0., 1.),
        (0.5, -0.125, 2.5, 1., 1.),
        (0.5, 0.125, 2.5, 1., 0.),
        (-0.5, 0.125, 1.5, 0., 0.),
    ];
    let n = Vec3::new(1., 0., 2.).try_normalize().unwrap();
    let vertices = positions.map(|(x, y, w, u, v)| Vertex {
        position: Vec3::new(x * w, y * w, -w),
        normal: n,
        uv: [u, v],
    });
    MeshData::from_vertices(vertices.to_vec(), vec![0, 1, 2, 0, 2, 3]).unwrap()
}

fn material(case: Case) -> Material {
    let lit = matches!(case, Case::LitX | Case::LitZ);
    let normal_texture = (case == Case::PriorNormal).then(|| {
        Arc::new(
            Texture::new(1, 1, vec![255, 128, 255, 255])
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest),
        )
    });
    Material {
        base_color: [1., 0., 0., 1.],
        shading_model: if lit {
            ShadingModel::Standard
        } else {
            ShadingModel::Normal
        },
        specular: 0.,
        roughness: 1.,
        normal_texture,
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
        .add_root(Node::new("R79 scalar height chart"))
        .unwrap();
    let draw = Draw::new(node, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY)
        .unwrap()
        .with_layer_mask(layer)
        .with_shadows(NodeShadows {
            cast: false,
            receive: false,
        });
    let index = frame.draws.len();
    frame.draws.push(draw);
    index
}

fn base_frame(case: Case) -> Frame {
    let projection = if case == Case::Perspective {
        let mut p = Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1., 1., 3.).unwrap();
        p.elements[0] = 1.;
        p.elements[5] = 1.;
        p
    } else {
        Mat4::orthographic_rh_zo(-1., 1., -1., 1., 1., 5.).unwrap()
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
    if matches!(case, Case::LitZ | Case::LitX) {
        frame.lights.directionals.push(DirectionalLight {
            direction: if case == Case::LitZ { Vec3::Z } else { Vec3::X },
            color: [1.; 3],
            intensity: std::f32::consts::PI,
        });
    }
    frame
}

fn texture(case: Case) -> Texture {
    let mut rgba = Vec::new();
    for y in 0..32_u8 {
        for x in 0..32_u8 {
            // Only red is height. The other channels are deliberately distinct
            // and may vary independently without any opacity semantics.
            let r = match case {
                Case::YClamp => (y % 2) * 255,
                Case::Checker => ((x + y) % 2) * 255,
                Case::ConstantRed => 37,
                _ => (x % 2) * 255,
            };
            let extras = if matches!(case, Case::OtherChannels | Case::ConstantRed) {
                [255 - 7 * x, 7 * y, 3 * x + 4 * y]
            } else {
                [19, 73, 255]
            };
            rgba.extend([r, extras[0], extras[1], extras[2]]);
        }
    }
    let wrap = match case {
        Case::XRepeat | Case::RepeatOffset => AddressMode::Repeat,
        Case::XMirror => AddressMode::MirrorRepeat,
        _ => AddressMode::ClampToEdge,
    };
    Texture::new(32, 32, rgba)
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_filter(TextureFilter::Nearest)
        .with_address_modes(wrap, AddressMode::ClampToEdge)
        .with_secondary_uv(case == Case::TextureFlag)
}

pub fn chart(case: Case) -> Chart {
    let mut frame = base_frame(case);
    let mut scene = Scene::new();
    let hidden = push(
        &mut scene,
        &mut frame,
        mesh(CENTER, Case::XClamp, Vec3::Z),
        material(Case::XClamp),
        2,
    );
    assert_eq!(hidden, 0);
    let visible = if case == Case::PairReversed {
        push(
            &mut scene,
            &mut frame,
            mesh([0, 16, 32, 48], case, Vec3::Z),
            material(case),
            1,
        )
    } else {
        let m = if case == Case::Perspective {
            perspective_mesh()
        } else {
            mesh(CENTER, case, Vec3::Z)
        };
        push(&mut scene, &mut frame, m, material(case), 1)
    };
    assert_eq!(visible, 1);
    let requests = match case {
        Case::PriorNormal => vec![],
        Case::Hidden => vec![request(hidden, case)],
        Case::PairReversed => {
            let right = push(
                &mut scene,
                &mut frame,
                mesh([32, 16, 64, 48], case, Vec3::Z),
                material(case),
                1,
            );
            assert_eq!(right, 2);
            vec![
                Request {
                    scale: -1.,
                    ..request(right, case)
                },
                request(visible, case),
            ]
        }
        Case::Budget => {
            let mut ids = vec![request(visible, case), request(hidden, case)];
            for _ in 0..254 {
                ids.push(request(frame.draws.len(), case));
                frame.draws.push(frame.draws[hidden].clone());
            }
            ids.reverse();
            ids
        }
        _ => vec![request(visible, case)],
    };
    if case == Case::Budget {
        assert_eq!(requests.len(), 256);
    }
    // Consume every frozen request field even in the independently compiled
    // legacy target. Exact API absence is tested separately.
    for r in &requests {
        let draw = &frame.draws[r.index];
        assert!(r.scale.is_finite() && (-1.0..=1.0).contains(&r.scale));
        assert!(
            r.transform
                .apply([0.25, 0.75])
                .iter()
                .all(|f| f.is_finite())
        );
        assert!(!r.complementary || draw.mesh.secondary_sampling_uv().is_some());
    }
    let source = texture(case);
    assert_eq!(source.color_space(), ColorSpace::Linear);
    assert_eq!(source.filter(), TextureFilter::Nearest);
    assert_eq!(source.mip_levels(), 1);
    assert_eq!((source.width(), source.height()), (32, 32));
    assert_eq!(source.uses_secondary_uv(), case == Case::TextureFlag);
    frame.validate().unwrap();
    Chart {
        frame,
        source,
        requests,
    }
}

// Independent baked normals control: no bump binding or normal map. Each
// one-pixel column has its own authored constant normal from +/- X height
// steps on the literal rect, so ordinary Standard rendering is the reference.
pub fn baked_reference(case: Case) -> Frame {
    assert!(matches!(case, Case::LitX | Case::LitZ));
    let mut frame = base_frame(case);
    let mut scene = Scene::new();
    for i in 0..32 {
        let dx = if i == 31 {
            0.
        } else if i & 1 == 0 {
            1.
        } else {
            -1.
        };
        let n = Vec3::new(-dx, 0., 1.).try_normalize().unwrap();
        push(
            &mut scene,
            &mut frame,
            mesh([16 + i, 16, 17 + i, 48], case, n),
            material(case),
            1,
        );
    }
    frame.validate().unwrap();
    frame
}

fn inside(x: i32, y: i32, rect: [i32; 4]) -> bool {
    let [l, t, r, b] = rect;
    (l..r).contains(&x) && (t..b).contains(&y)
}

fn step_height(case: Case, mut u: i32, v: i32) -> f64 {
    if case == Case::UFlip {
        u = 31 - u;
    }
    if case == Case::RepeatOffset {
        u += 1;
    }
    u = if matches!(case, Case::XRepeat | Case::RepeatOffset) {
        u.rem_euclid(32)
    } else {
        u.clamp(0, 31)
    };
    let v = v.clamp(0, 31);
    let p = match case {
        Case::YClamp => v.rem_euclid(2),
        Case::Checker => (u + v).rem_euclid(2),
        Case::ConstantRed | Case::ConstantUv => return 37. / 255.,
        _ => u.rem_euclid(2),
    };
    f64::from(p)
}

fn normalize(n: [f64; 3]) -> [f64; 3] {
    let l = n.iter().map(|x| x * x).sum::<f64>().sqrt();
    n.map(|x| x / l)
}

fn code(n: [f64; 3]) -> [u8; 4] {
    let [r, g, b] = n.map(|v| ((v * 0.5 + 0.5).clamp(0., 1.) * 255.).round() as u8);
    [r, g, b, 255]
}

fn red(v: f64) -> [u8; 4] {
    let srgb = if v <= 0.0031308 {
        12.92 * v
    } else {
        1.055 * v.powf(1. / 2.4) - 0.055
    };
    [(srgb.clamp(0., 1.) * 255.).round() as u8, 0, 0, 255]
}

fn perspective_normal(x: i32, y: i32, bump: bool) -> [f64; 3] {
    let root5 = 5_f64.sqrt();
    let n = [1. / root5, 0., 2. / root5];
    if !bump {
        return n;
    }
    let s = f64::from(2 * x + 1 - 32) / 64.;
    let next = s + 1. / 32.;
    let y_ndc = (31.5 - f64::from(y)) / 32.;
    let world = |u: f64| {
        let w = 7.5 / (5. - 2. * u);
        [(u - 0.5) * w, y_ndc * w, -w]
    };
    let height = |u: f64| {
        let texel = (32. * (3. * u / (5. - 2. * u))).floor().clamp(0., 31.) as i32;
        f64::from(texel.rem_euclid(2))
    };
    let dh = height(next) - height(s);
    if dh == 0. {
        return n;
    }
    let p = world(s);
    let q = world(next);
    let sx = normalize(std::array::from_fn(|k| q[k] - p[k]));
    // Sy = -Y for this world plane. Its cross with N is exact direction
    // (-2,0,1)/sqrt(5), and det is negative for the top-left sample axes.
    let r = [-2. / root5, 0., 1. / root5];
    let det = sx.iter().zip(r).map(|(a, b)| a * b).sum::<f64>();
    assert!(det < 0.);
    normalize(std::array::from_fn(|k| det.abs() * n[k] + dh * r[k]))
}

fn expected(case: Case, bump: bool, x: i32, y: i32) -> ([u8; 4], f32) {
    let rect = if case == Case::Perspective {
        STRIP
    } else if case == Case::PairReversed {
        [0, 16, 64, 48]
    } else {
        CENTER
    };
    if !inside(x, y, rect) || case == Case::Back {
        return (CLEAR, 1.);
    }
    if case == Case::Perspective {
        let s = f64::from(2 * x + 1 - 32) / 64.;
        return (code(perspective_normal(x, y, bump)), (0.5 + 0.4 * s) as f32);
    }
    if case == Case::PriorNormal {
        return ([218, 128, 218, 255], 0.25);
    }
    let active = bump && !matches!(case, Case::Hidden | Case::ZeroScale);
    let mut u = x - 16;
    let v = y - 16;
    let mut scale = if case == Case::Negative { -1. } else { 1. };
    if case == Case::PairReversed {
        u = x.rem_euclid(32);
        if x >= 32 {
            scale = -1.;
        }
    }
    let n = if active {
        let h = step_height(case, u, v);
        let dx = scale * (step_height(case, u + 1, v) - h);
        let dy = scale * (step_height(case, u, v + 1) - h);
        normalize([-dx, dy, 1.])
    } else {
        [0., 0., 1.]
    };
    let color = match case {
        Case::LitX => red(n[0].max(0.)),
        Case::LitZ => red(n[2].max(0.)),
        _ => code(n),
    };
    (color, 0.25)
}

pub fn check(target: &SoftwareFramebuffer, case: Case, bump: bool) {
    for y in 0..64 {
        for x in 0..64 {
            let i = (64 * y + x) as usize;
            let (color, depth) = expected(case, bump, x, y);
            assert_eq!(target.pixels()[i], color, "{} color ({x},{y})", name(case));
            if case == Case::Perspective && depth != 1. {
                assert!(
                    (target.depth()[i] - depth).abs() <= 2e-7,
                    "perspective depth ({x},{y})"
                );
            } else {
                assert_eq!(
                    target.depth()[i].to_bits(),
                    depth.to_bits(),
                    "{} depth ({x},{y})",
                    name(case)
                );
            }
        }
    }
    if case == Case::XClamp && !bump {
        assert_eq!(target.pixels()[20 * 64 + 20], FLAT);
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
    if let Some(dir) = std::env::var_os("TRIA_R79_BUMP_MAP_RAW") {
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
