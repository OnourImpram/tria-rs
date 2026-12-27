//! Independent authored object-space normal charts and full-attachment oracle.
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
const LEFT: [i32; 4] = [8, 16, 32, 48];
const RIGHT: [i32; 4] = [32, 16, 56, 48];
const CLEAR: [u8; 4] = [0; 4];
const PALETTE: [[u8; 3]; 4] = [
    [255, 64, 224],
    [224, 32, 224],
    [32, 224, 224],
    [240, 64, 240],
];
const SENTINEL: ([u8; 4], u32) = ([13, 31, 55, 79], 0x7fc0_2345);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Case {
    Identity,
    Nonuniform,
    Rotate,
    AuthoredHandPositive,
    AuthoredHandNegative,
    ConstantUv,
    AlphaZero,
    MaterialScaleZero,
    MaterialScaleNegative,
    SourceViewFlag,
    Complementary,
    RetainedComplementary,
    UFlip,
    RepeatOffset,
    MirrorOffset,
    Hidden,
    Back,
    LitZ,
    LitX,
    Perspective,
    PerspectiveComplementary,
    PriorTangent,
    PairReversed,
    Budget,
}

pub const CASES: [Case; 24] = [
    Case::Identity,
    Case::Nonuniform,
    Case::Rotate,
    Case::AuthoredHandPositive,
    Case::AuthoredHandNegative,
    Case::ConstantUv,
    Case::AlphaZero,
    Case::MaterialScaleZero,
    Case::MaterialScaleNegative,
    Case::SourceViewFlag,
    Case::Complementary,
    Case::RetainedComplementary,
    Case::UFlip,
    Case::RepeatOffset,
    Case::MirrorOffset,
    Case::Hidden,
    Case::Back,
    Case::LitZ,
    Case::LitX,
    Case::Perspective,
    Case::PerspectiveComplementary,
    Case::PriorTangent,
    Case::PairReversed,
    Case::Budget,
];

pub fn name(case: Case) -> &'static str {
    match case {
        Case::Identity => "identity",
        Case::Nonuniform => "nonuniform",
        Case::Rotate => "rotate",
        Case::AuthoredHandPositive => "authored-hand-positive",
        Case::AuthoredHandNegative => "authored-hand-negative",
        Case::ConstantUv => "constant-uv",
        Case::AlphaZero => "alpha-zero",
        Case::MaterialScaleZero => "material-scale-zero",
        Case::MaterialScaleNegative => "material-scale-negative",
        Case::SourceViewFlag => "source-view-flag",
        Case::Complementary => "complementary",
        Case::RetainedComplementary => "retained-complementary",
        Case::UFlip => "u-flip",
        Case::RepeatOffset => "repeat-offset",
        Case::MirrorOffset => "mirror-offset",
        Case::Hidden => "hidden",
        Case::Back => "back",
        Case::LitZ => "lit-z",
        Case::LitX => "lit-x",
        Case::Perspective => "perspective",
        Case::PerspectiveComplementary => "perspective-complementary",
        Case::PriorTangent => "prior-tangent",
        Case::PairReversed => "pair-reversed",
        Case::Budget => "budget-256",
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

#[derive(Clone, Copy)]
enum Model {
    Identity,
    Nonuniform,
    Rotate,
}

impl Model {
    fn matrix(self) -> Mat4 {
        match self {
            Self::Identity => Mat4::IDENTITY,
            Self::Nonuniform => Mat4::from_scale(Vec3::new(2., 1., 1.)),
            Self::Rotate => Mat4::from_cols([
                0., 1., 0., 0., -1., 0., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.,
            ]),
        }
    }

    fn local_position(self, world: Vec3) -> Vec3 {
        match self {
            Self::Identity => world,
            Self::Nonuniform => Vec3::new(world.x / 2., world.y, world.z),
            Self::Rotate => Vec3::new(world.y, -world.x, world.z),
        }
    }

    // Independent inverse transpose, not any renderer matrix helper.
    fn world_normal(self, [x, y, z]: [f64; 3]) -> [f64; 3] {
        unit(match self {
            Self::Identity => [x, y, z],
            Self::Nonuniform => [x / 2., y, z],
            Self::Rotate => [-y, x, z],
        })
    }
}

fn model_for(case: Case, right: bool) -> Model {
    match case {
        Case::Nonuniform => Model::Nonuniform,
        Case::Rotate => Model::Rotate,
        Case::PairReversed if right => Model::Rotate,
        _ => Model::Identity,
    }
}

fn perspective(case: Case) -> bool {
    matches!(case, Case::Perspective | Case::PerspectiveComplementary)
}

fn request(index: usize, case: Case) -> Request {
    Request {
        index,
        complementary: matches!(
            case,
            Case::Complementary | Case::RetainedComplementary | Case::PerspectiveComplementary
        ),
        transform: match case {
            Case::UFlip => TextureTransform {
                offset: [1., 0.],
                scale: [-1., 1.],
                rotation: 0.,
            },
            Case::RepeatOffset => TextureTransform {
                offset: [0.5, 0.],
                ..Default::default()
            },
            Case::MirrorOffset => TextureTransform {
                offset: [1., 0.],
                ..Default::default()
            },
            _ => TextureTransform::default(),
        },
    }
}

fn authored_normal(case: Case) -> Vec3 {
    if matches!(
        case,
        Case::AuthoredHandPositive | Case::AuthoredHandNegative
    ) {
        Vec3::new(0., 1., 2.).try_normalize().unwrap()
    } else {
        Vec3::Z
    }
}

fn quad(rect: [i32; 4], case: Case, model: Model, normal: Vec3) -> MeshData {
    let [l, t, r, b] = rect;
    let points = [
        (l, b, 0., 1.),
        (r, b, 1., 1.),
        (r, t, 1., 0.),
        (l, t, 0., 0.),
    ];
    let vertices = points.map(|(x, y, u, v)| Vertex {
        position: model.local_position(Vec3::new(x as f32 / 32. - 1., 1. - y as f32 / 32., -2.)),
        normal,
        uv: match case {
            Case::Complementary | Case::RetainedComplementary => [0.25, 0.25],
            Case::ConstantUv => [0.25, 0.75],
            _ => [u, v],
        },
    });
    let indices = if case == Case::Back {
        vec![0, 2, 1, 0, 3, 2]
    } else {
        vec![0, 1, 2, 0, 2, 3]
    };
    let mut mesh = MeshData::from_vertices(vertices.to_vec(), indices).unwrap();
    let secondary = points.map(|(_, _, u, v)| [u, v]).to_vec();
    if case == Case::Complementary {
        mesh = mesh.with_uv1(secondary).unwrap();
    } else if case == Case::RetainedComplementary {
        mesh = mesh.with_uv1(vec![[0.25, 0.25]; 4]).unwrap();
        mesh.set_source_uv0(Some(secondary)).unwrap();
    }
    if matches!(
        case,
        Case::AuthoredHandPositive | Case::AuthoredHandNegative | Case::PriorTangent
    ) {
        let hand = if case == Case::AuthoredHandNegative {
            -1.
        } else {
            1.
        };
        mesh = mesh.with_tangents(vec![[1., 0., 0., hand]; 4]).unwrap();
    }
    mesh
}

fn perspective_quad(case: Case) -> MeshData {
    // W = 1.5 .. 2.5; X + 2Z = -15/4. Screen rect 32x8.
    // Both source rows are identical, isolating the independent perspective U quotient.
    let points = [
        (-0.5, -0.125, 1.5, 0., 1.),
        (0.5, -0.125, 2.5, 1., 1.),
        (0.5, 0.125, 2.5, 1., 0.),
        (-0.5, 0.125, 1.5, 0., 0.),
    ];
    let vertices = points.map(|(x, y, w, u, v)| Vertex {
        position: Vec3::new(x * w, y * w, -w),
        normal: Vec3::Z,
        uv: if case == Case::PerspectiveComplementary {
            [0.25, 0.25]
        } else {
            [u, v]
        },
    });
    let mut mesh = MeshData::from_vertices(vertices.to_vec(), vec![0, 1, 2, 0, 2, 3]).unwrap();
    if case == Case::PerspectiveComplementary {
        mesh = mesh
            .with_uv1(points.map(|(_, _, _, u, v)| [u, v]).to_vec())
            .unwrap();
    }
    mesh
}

fn texture(case: Case) -> Texture {
    let colors = if perspective(case) {
        [PALETTE[0], PALETTE[1], PALETTE[0], PALETTE[1]]
    } else {
        PALETTE
    };
    let alpha = if case == Case::AlphaZero { 0 } else { 255 };
    let rgba = colors
        .into_iter()
        .flat_map(|[r, g, b]| [r, g, b, alpha])
        .collect();
    let wrap = match case {
        Case::RepeatOffset => AddressMode::Repeat,
        Case::MirrorOffset => AddressMode::MirrorRepeat,
        _ => AddressMode::ClampToEdge,
    };
    Texture::new(2, 2, rgba)
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_filter(TextureFilter::Nearest)
        .with_address_modes(wrap, AddressMode::ClampToEdge)
        .with_secondary_uv(case == Case::SourceViewFlag)
}

fn material(case: Case) -> Material {
    let normal_texture = (case == Case::PriorTangent).then(|| {
        Arc::new(
            Texture::new(1, 1, vec![255, 128, 255, 255])
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest),
        )
    });
    Material {
        base_color: [1., 0., 0., 1.],
        shading_model: if matches!(case, Case::LitZ | Case::LitX) {
            ShadingModel::Standard
        } else {
            ShadingModel::Normal
        },
        metallic: 0.,
        roughness: 1.,
        specular: 0.,
        normal_texture,
        normal_scale: match case {
            Case::MaterialScaleZero => 0.,
            Case::MaterialScaleNegative => -1.,
            _ => 1.,
        },
        ..Default::default()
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
    if matches!(case, Case::LitZ | Case::LitX) {
        frame.lights.directionals.push(DirectionalLight {
            direction: if case == Case::LitZ { Vec3::Z } else { Vec3::X },
            color: [1.; 3],
            intensity: core::f32::consts::PI,
        });
    }
    frame
}

fn push(
    scene: &mut Scene,
    frame: &mut Frame,
    mesh: MeshData,
    material: Material,
    model: Model,
    layer: u32,
) -> usize {
    let node = scene
        .add_root(Node::new("R82 object normal chart"))
        .unwrap();
    let index = frame.draws.len();
    frame.draws.push(
        Draw::new(node, Arc::new(mesh), Arc::new(material), model.matrix())
            .unwrap()
            .with_layer_mask(layer)
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            }),
    );
    index
}

pub fn chart(case: Case) -> Chart {
    let mut frame = base_frame(case);
    let mut scene = Scene::new();
    let hidden = push(
        &mut scene,
        &mut frame,
        quad(CENTER, Case::Identity, Model::Identity, Vec3::Z),
        material(Case::Identity),
        Model::Identity,
        2,
    );
    assert_eq!(hidden, 0);
    let model = model_for(case, false);
    let rect = if case == Case::PairReversed {
        LEFT
    } else {
        CENTER
    };
    let mesh = if perspective(case) {
        perspective_quad(case)
    } else {
        quad(rect, case, model, authored_normal(case))
    };
    let visible = push(&mut scene, &mut frame, mesh, material(case), model, 1);
    assert_eq!(visible, 1);
    let requests = match case {
        Case::PriorTangent => vec![],
        Case::Hidden => vec![request(hidden, case)],
        Case::PairReversed => {
            let r = push(
                &mut scene,
                &mut frame,
                quad(RIGHT, case, Model::Rotate, Vec3::Z),
                material(case),
                Model::Rotate,
                1,
            );
            assert_eq!(r, 2);
            vec![request(r, case), request(visible, case)]
        }
        Case::Budget => {
            let mut rs = vec![request(visible, case), request(hidden, case)];
            for _ in 0..254 {
                rs.push(request(frame.draws.len(), case));
                frame.draws.push(frame.draws[hidden].clone());
            }
            rs.reverse();
            rs
        }
        _ => vec![request(visible, case)],
    };
    for req in &requests {
        let draw = &frame.draws[req.index];
        assert!(!req.complementary || draw.mesh.secondary_sampling_uv().is_some());
        assert!(
            req.transform
                .apply([0.25, 0.75])
                .iter()
                .all(|x| x.is_finite())
        );
    }
    let source = texture(case);
    assert_eq!(
        (source.width(), source.height(), source.mip_levels()),
        (2, 2, 1)
    );
    assert_eq!(source.color_space(), ColorSpace::Linear);
    assert_eq!(source.filter(), TextureFilter::Nearest);
    assert_eq!(source.uses_secondary_uv(), case == Case::SourceViewFlag);
    frame.validate().unwrap();
    Chart {
        frame,
        source,
        requests,
    }
}

fn unit(n: [f64; 3]) -> [f64; 3] {
    let len = n.iter().map(|v| v * v).sum::<f64>().sqrt();
    n.map(|v| v / len)
}

fn decoded(i: usize, model: Model) -> [f64; 3] {
    model.world_normal(PALETTE[i].map(|x| 2. * f64::from(x) / 255. - 1.))
}

fn normal_code(n: [f64; 3]) -> [u8; 4] {
    let [r, g, b] = n.map(|x| ((x * 0.5 + 0.5).clamp(0., 1.) * 255.).round() as u8);
    [r, g, b, 255]
}

fn lit_code(v: f64) -> [u8; 4] {
    let v = v.max(0.);
    let srgb = if v <= 0.0031308 {
        12.92 * v
    } else {
        1.055 * v.powf(1. / 2.4) - 0.055
    };
    [(srgb.clamp(0., 1.) * 255.).round() as u8, 0, 0, 255]
}

fn contains(rect: [i32; 4], x: i32, y: i32) -> bool {
    (rect[0]..rect[2]).contains(&x) && (rect[1]..rect[3]).contains(&y)
}

// Analytic texel selection from literal screen rectangles, not a production sampler.
fn index(case: Case, rect: [i32; 4], x: i32, y: i32) -> usize {
    if case == Case::ConstantUv {
        return 2;
    }
    let right = 2 * x + 1 >= rect[0] + rect[2];
    let bottom = 2 * y + 1 >= rect[1] + rect[3];
    let right = if matches!(case, Case::UFlip | Case::RepeatOffset | Case::MirrorOffset) {
        !right
    } else {
        right
    };
    usize::from(bottom) * 2 + usize::from(right)
}

fn mapped_code(case: Case, n: [f64; 3]) -> [u8; 4] {
    match case {
        Case::LitZ => lit_code(n[2]),
        Case::LitX => lit_code(n[0]),
        _ => normal_code(n),
    }
}

// Independent no-map meshes, each quadrant authored with the decoded world normal.
// This is never used to implement the proposed API.
pub fn baked_reference(case: Case) -> Frame {
    assert!(has_baked_reference(case));
    let mut frame = base_frame(case);
    let mut scene = Scene::new();
    let rects: &[[i32; 4]] = if case == Case::PairReversed {
        &[LEFT, RIGHT]
    } else {
        &[CENTER]
    };
    for &rect in rects {
        let [l, t, r, b] = rect;
        let mx = (l + r) / 2;
        let my = (t + b) / 2;
        let model = model_for(case, rect == RIGHT);
        for q in [
            [l, t, mx, my],
            [mx, t, r, my],
            [l, my, mx, b],
            [mx, my, r, b],
        ] {
            let [nx, ny, nz] = decoded(index(case, rect, q[0], q[1]), model).map(|x| x as f32);
            push(
                &mut scene,
                &mut frame,
                quad(q, Case::Identity, Model::Identity, Vec3::new(nx, ny, nz)),
                material(case),
                Model::Identity,
                1,
            );
        }
    }
    frame.validate().unwrap();
    frame
}

pub fn has_baked_reference(case: Case) -> bool {
    !perspective(case) && !matches!(case, Case::Hidden | Case::Back | Case::PriorTangent)
}

fn expected(case: Case, mapped: bool, x: i32, y: i32) -> ([u8; 4], f32) {
    let rect = if perspective(case) {
        STRIP
    } else if case == Case::PairReversed {
        if x < 32 { LEFT } else { RIGHT }
    } else {
        CENTER
    };
    if !contains(rect, x, y) || case == Case::Back {
        return (CLEAR, 1.);
    }
    if perspective(case) {
        let s = f64::from(2 * x + 1 - 32) / 64.;
        let u = 3. * s / (5. - 2. * s);
        let n = if mapped {
            decoded(usize::from(u >= 0.5), Model::Identity)
        } else {
            [0., 0., 1.]
        };
        return (normal_code(n), (0.5 + 0.4 * s) as f32);
    }
    if case == Case::PriorTangent {
        return ([218, 128, 218, 255], 0.5);
    }
    let normal = if mapped && case != Case::Hidden {
        decoded(index(case, rect, x, y), model_for(case, rect == RIGHT))
    } else if matches!(
        case,
        Case::AuthoredHandPositive | Case::AuthoredHandNegative
    ) {
        unit([0., 1., 2.])
    } else {
        [0., 0., 1.]
    };
    (mapped_code(case, normal), 0.5)
}

pub fn check(target: &SoftwareFramebuffer, case: Case, mapped: bool) {
    for y in 0..64 {
        for x in 0..64 {
            let i = (64 * y + x) as usize;
            let (color, depth) = expected(case, mapped, x, y);
            assert_eq!(target.pixels()[i], color, "{} color ({x},{y})", name(case));
            if perspective(case) && depth != 1. {
                assert!(
                    (target.depth()[i] - depth).abs() <= 2e-7,
                    "{} depth ({x},{y})",
                    name(case)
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
pub fn record(name: &str, worker: usize, target: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R82_OBJECT_NORMAL_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let depth: Vec<u8> = target
            .depth()
            .iter()
            .flat_map(|d| d.to_bits().to_le_bytes())
            .collect();
        std::fs::write(dir.join(format!("{name}-w{worker}.rgba")), target.rgba8()).unwrap();
        std::fs::write(dir.join(format!("{name}-w{worker}.depth")), depth).unwrap();
    }
}
