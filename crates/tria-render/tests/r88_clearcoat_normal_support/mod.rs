//! Deterministic independent clearcoat-layer normals, full native CPU color/depth witnesses.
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
    [255, 128, 255, 0],
    [0, 128, 255, 255],
    [128, 255, 255, 17],
    [128, 0, 255, 37],
    [191, 191, 255, 201],
    [128, 128, 255, 127],
];
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Case {
    Pattern,
    AlphaDecoy,
    Horizon,
    LowerZ,
    BasePositive,
    DualX,
    DualY,
    DualHand,
    ScaleNegativeX,
    ScaleZero,
    ScaleBoundary,
    CoatQuarter,
    ZeroCoat,
    Complementary,
    RetainedComplement,
    SourceView,
    Flip,
    Wrap,
    NegativeTiny,
    Perspective,
    PerspectiveComplement,
    SharedOrdinal,
    Hidden,
    Back,
    Budget,
    ModelQuarter,
    ModelScale,
    SunDirectionals,
    NoLight,
    Physical,
}
pub const CASES: [Case; 30] = [
    Case::Pattern,
    Case::AlphaDecoy,
    Case::Horizon,
    Case::LowerZ,
    Case::BasePositive,
    Case::DualX,
    Case::DualY,
    Case::DualHand,
    Case::ScaleNegativeX,
    Case::ScaleZero,
    Case::ScaleBoundary,
    Case::CoatQuarter,
    Case::ZeroCoat,
    Case::Complementary,
    Case::RetainedComplement,
    Case::SourceView,
    Case::Flip,
    Case::Wrap,
    Case::NegativeTiny,
    Case::Perspective,
    Case::PerspectiveComplement,
    Case::SharedOrdinal,
    Case::Hidden,
    Case::Back,
    Case::Budget,
    Case::ModelQuarter,
    Case::ModelScale,
    Case::SunDirectionals,
    Case::NoLight,
    Case::Physical,
];
pub fn name(case: Case) -> &'static str {
    match case {
        Case::Pattern => "pattern",
        Case::AlphaDecoy => "alpha-decoy",
        Case::Horizon => "horizon",
        Case::LowerZ => "lower-z",
        Case::BasePositive => "base-positive",
        Case::DualX => "dual-x",
        Case::DualY => "dual-y",
        Case::DualHand => "dual-hand",
        Case::ScaleNegativeX => "scale-negative-x",
        Case::ScaleZero => "scale-zero",
        Case::ScaleBoundary => "scale-boundary",
        Case::CoatQuarter => "coat-quarter",
        Case::ZeroCoat => "zero-coat",
        Case::Complementary => "complementary",
        Case::RetainedComplement => "retained-complement",
        Case::SourceView => "source-view",
        Case::Flip => "flip",
        Case::Wrap => "wrap",
        Case::NegativeTiny => "negative-tiny",
        Case::Perspective => "perspective",
        Case::PerspectiveComplement => "perspective-complement",
        Case::SharedOrdinal => "shared-ordinal",
        Case::Hidden => "hidden",
        Case::Back => "back",
        Case::Budget => "budget",
        Case::ModelQuarter => "model-quarter",
        Case::ModelScale => "model-scale",
        Case::SunDirectionals => "sun-directionals",
        Case::NoLight => "no-light",
        Case::Physical => "physical",
    }
}
#[derive(Clone, Copy)]
pub struct Request {
    pub index: usize,
    pub complementary: bool,
    pub transform: TextureTransform,
    pub scale: [f32; 2],
}
pub struct Chart {
    pub frame: Frame,
    pub source: Texture,
    pub requests: Vec<Request>,
}
pub fn perspective(case: Case) -> bool {
    matches!(case, Case::Perspective | Case::PerspectiveComplement)
}
fn dual(case: Case) -> bool {
    matches!(case, Case::DualX | Case::DualY | Case::DualHand)
}
fn colored(case: Case) -> bool {
    dual(case) || matches!(case, Case::BasePositive | Case::ZeroCoat)
}
pub fn unchanged_case(case: Case) -> bool {
    matches!(
        case,
        Case::DualHand | Case::ScaleZero | Case::ZeroCoat | Case::Hidden | Case::NoLight
    )
}
pub fn has_baked_reference(case: Case) -> bool {
    // A lower-hemisphere coat normal cannot be represented by an ordinary
    // authored face normal (the old renderer orients its base normal).
    !perspective(case) && !colored(case) && case != Case::LowerZ
}
fn rect(panel: usize) -> [i32; 4] {
    [8 + panel as i32 * 24, 20, 32 + panel as i32 * 24, 44]
}
fn mesh(case: Case, panel: usize, bounds: [i32; 4], world_normal: Vec3) -> MeshData {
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
        let w = if u == 0. { 1.5 } else { 2.5 };
        let position = if perspective(case) {
            Vec3::new(sx * w, sy * w, -w)
        } else if case == Case::ModelQuarter {
            Vec3::new(sy, -sx, -2.)
        } else if case == Case::ModelScale {
            Vec3::new(sx * 0.5, sy * 2., -2.)
        } else {
            Vec3::new(sx, sy, -2.)
        };
        let normal = if case == Case::ModelQuarter {
            Vec3::new(world_normal.y, -world_normal.x, world_normal.z)
        } else if case == Case::ModelScale {
            Vec3::new(world_normal.x * 2., world_normal.y * 0.5, world_normal.z)
        } else {
            world_normal
        };
        Vertex {
            position,
            normal,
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
    let hand = if case == Case::DualHand { -1. } else { 1. };
    let mut m = MeshData::from_vertices(vertices.to_vec(), indices)
        .unwrap()
        .with_tangents(vec![[1., 0., 0., hand]; 4])
        .unwrap();
    let complement = rows
        .map(|(_, _, u, v)| {
            if case == Case::PerspectiveComplement {
                [u, v]
            } else {
                [u, 1. - v]
            }
        })
        .to_vec();
    if matches!(case, Case::Complementary | Case::PerspectiveComplement) {
        m = m.with_uv1(complement).unwrap();
    } else if case == Case::RetainedComplement {
        m = m.with_uv1(vec![[0.25; 2]; 4]).unwrap();
        m.set_source_uv0(Some(complement)).unwrap();
    }
    m
}
fn model(case: Case) -> Mat4 {
    match case {
        Case::ModelQuarter => Mat4::from_cols([
            0., 1., 0., 0., -1., 0., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.,
        ]),
        Case::ModelScale => Mat4::from_scale(Vec3::new(2., 0.5, 1.)),
        _ => Mat4::IDENTITY,
    }
}
fn dimensions(case: Case) -> [u32; 2] {
    if perspective(case) { [2, 1] } else { [3, 2] }
}
fn texel(case: Case, i: usize) -> [u8; 4] {
    if dual(case) {
        return [128, 255, 255, 37];
    }
    if perspective(case) {
        return [[255, 128, 255, 0], [0, 128, 255, 255]][i];
    }
    let mut t = PALETTE[i];
    match case {
        Case::AlphaDecoy => t[3] = 255 - t[3],
        Case::LowerZ => t[2] = 0,
        _ => {}
    }
    t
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
fn xy_scale(case: Case) -> [f32; 2] {
    match case {
        Case::ScaleNegativeX => [-1., 1.],
        Case::ScaleZero => [0., 0.],
        Case::ScaleBoundary => [8., -8.],
        _ => [1., 1.],
    }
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
            Case::Wrap => TextureTransform {
                offset: [1., 0.5],
                ..Default::default()
            },
            _ => TextureTransform::default(),
        },
        scale: xy_scale(case),
    }
}
fn light_direction(case: Case) -> [f64; 3] {
    match case {
        Case::Horizon | Case::DualX => [1., 0., 0.],
        Case::DualY | Case::DualHand | Case::ModelQuarter => [0., 1., 0.],
        Case::LowerZ => [0., 0., 1.],
        _ => [4. / 5., 0., 3. / 5.],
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
    let [x, y, z] = light_direction(case).map(|k| k as f32);
    let direction = Vec3::new(x, y, z);
    let pi = core::f32::consts::PI;
    if case == Case::SunDirectionals {
        f.sun = Sun {
            direction,
            color: [pi * 0.25, pi * 0.5, pi * 0.125],
        };
        f.lights.sun = Some(f.sun);
        f.lights.directionals.push(DirectionalLight {
            direction,
            color: [0.5, 0.125, 0.25],
            intensity: pi,
        });
        f.lights.directionals.push(DirectionalLight {
            direction,
            color: [0.25, 0.125, 0.125],
            intensity: pi,
        });
    } else if case != Case::NoLight {
        f.lights.directionals.push(DirectionalLight {
            direction,
            color: [1.; 3],
            intensity: if perspective(case) {
                pi * (297. / 256.)
            } else {
                pi
            },
        });
    }
    f
}
fn material(case: Case) -> Material {
    let normal_texture = dual(case).then(|| {
        Arc::new(
            Texture::new(1, 1, vec![255, 128, 255, 17])
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest),
        )
    });
    Material {
        base_color: if colored(case) {
            [0.25, 0.125, 0.0625, 1.]
        } else {
            [0., 0., 0., 1.]
        },
        metallic: 0.,
        roughness: 0.5,
        specular: 0.,
        normal_texture,
        normal_scale: 1.,
        clearcoat: if case == Case::ZeroCoat {
            0.
        } else if case == Case::CoatQuarter {
            0.25
        } else {
            1.
        },
        clearcoat_roughness: if case == Case::CoatQuarter { 0.75 } else { 0.5 },
        shading_model: if case == Case::Physical {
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
        .add_root(Node::new("R88 independent coat chart"))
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
        mesh(case, 0, bounds, Vec3::Z),
        material(case),
        2,
        m,
    );
    push(
        &mut scene,
        &mut frame,
        mesh(case, 0, bounds, Vec3::Z),
        material(case),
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
                mesh(case, 1, rect(1), Vec3::Z),
                material(case),
                1,
                m,
            );
        }
    }
    let mut requests = match case {
        Case::Hidden => vec![request(0, case)],
        Case::SharedOrdinal => vec![request(1, case)],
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
// Independent signed data and perspective UV oracle, not the production sampler.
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
        Case::Wrap => [u + 1., v + 0.5],
        _ => [u, v],
    }
}
fn tex_index(value: f64, n: u32, mode: AddressMode) -> usize {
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
fn dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}
fn unit(v: [f64; 3]) -> [f64; 3] {
    let n = dot(v, v).sqrt();
    v.map(|x| x / n)
}
fn mapped_normal(case: Case, bytes: [u8; 4], scale: [f32; 2]) -> [f64; 3] {
    let [r, g, b, _] = bytes;
    let x = (2. * f64::from(r) - 255.) * f64::from(scale[0]);
    let y = (2. * f64::from(g) - 255.)
        * f64::from(scale[1])
        * if case == Case::DualHand { -1. } else { 1. };
    let z = 2. * f64::from(b) - 255.;
    unit(if case == Case::ModelQuarter {
        [-y, x, z]
    } else {
        [x, y, z]
    })
}
fn base_normal(case: Case) -> [f64; 3] {
    if dual(case) {
        mapped_normal(case, [255, 128, 255, 17], [1.; 2])
    } else {
        [0., 0., 1.]
    }
}
fn coat_normal(case: Case, panel: usize, x: f64, y: f64, mapped: bool) -> [f64; 3] {
    if !mapped
        || matches!(case, Case::Hidden | Case::ZeroCoat)
        || case == Case::SharedOrdinal && panel == 1
    {
        return base_normal(case);
    }
    let [u, v] = uv(case, panel, x, y);
    let [w, h] = dimensions(case);
    let [ax, ay] = address(case);
    let t = texel(case, tex_index(u, w, ax) + w as usize * tex_index(v, h, ay));
    mapped_normal(case, t, xy_scale(case))
}
pub fn baked_reference(case: Case) -> Frame {
    assert!(has_baked_reference(case));
    let mut frame = base_frame(case);
    let mut scene = Scene::new();
    // Black base and zero ordinary specular mean the existing scalar coat
    // alone is a legitimate independent geometric normal reference.
    for panel in 0..2 {
        let [l, t, _, _] = rect(panel);
        for row in 0..6 {
            for col in 0..6 {
                let x = l + col * 4;
                let y = t + row * 4;
                let [nx, ny, nz] =
                    coat_normal(case, panel, f64::from(x) + 2., f64::from(y) + 2., true)
                        .map(|v| v as f32);
                push(
                    &mut scene,
                    &mut frame,
                    mesh(case, panel, [x, y, x + 4, y + 4], Vec3::new(nx, ny, nz)),
                    material(case),
                    1,
                    model(case),
                );
            }
        }
    }
    frame.validate().unwrap();
    frame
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
    let base_n = base_normal(case);
    let coat_n = coat_normal(case, panel, x, y, mapped);
    let v = if perspective(case) {
        unit([1. - x / 32., y / 32. - 1., 1.])
    } else {
        [0., 0., 1.]
    };
    let l = light_direction(case);
    let h = unit(std::array::from_fn(|i| v[i] + l[i]));
    let f = 0.04 + 0.96 * (1. - dot(v, h).clamp(0., 1.)).powi(5);
    let amount = if case == Case::ZeroCoat {
        0.
    } else if case == Case::CoatQuarter {
        0.25
    } else {
        1.
    };
    let a2 = if case == Case::CoatQuarter {
        81. / 256.
    } else {
        1. / 16.
    };
    let nh = dot(coat_n, h).clamp(0., 1.);
    let d = a2 / (core::f64::consts::PI * (1. + (a2 - 1.) * nh * nh).powi(2)).max(1e-5);
    let coat = amount * d * f * 0.25 * dot(coat_n, l).clamp(0., 1.);
    let light = if case == Case::SunDirectionals {
        [1., 0.75, 0.5]
    } else if perspective(case) {
        [297. / 256.; 3]
    } else {
        [1.; 3]
    };
    let albedo = if colored(case) {
        [0.25, 0.125, 0.0625]
    } else {
        [0.; 3]
    };
    std::array::from_fn(|k| {
        let base =
            albedo[k] / core::f64::consts::PI * (1. - amount * f) * dot(base_n, l).clamp(0., 1.);
        code((base + coat) * f64::from(core::f32::consts::PI) * light[k])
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
                    && !(case == Case::Back && panel == 0)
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
    if let Some(path) = std::env::var_os("TRIA_R88_CLEARCOAT_NORMAL_RAW") {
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
