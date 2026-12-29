//! R93 independent authored-geometry oracle and full attachment recording.
use std::sync::Arc;
use tria_geometry::{MeshData, Ray, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, Draw, Frame, Material, NodeShadows, ShadingModel, SoftwareFramebuffer,
    Texture, TextureFilter, TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: [u32; 2] = [64, 64];
pub const CASES: [&str; 25] = [
    "front",
    "zero-red",
    "negative",
    "bias-only",
    "neutral-signed",
    "lateral",
    "scale-model",
    "vertex-chart",
    "decoys",
    "complementary",
    "retained-complement",
    "flip",
    "quarter-turn",
    "repeat",
    "negative-tiny-repeat",
    "negative-tiny-mirror",
    "clamp",
    "shared-ordinal",
    "hidden",
    "perspective",
    "streams",
    "two-requests",
    "limit-requests",
    "standard",
    "physical",
];
pub const INDEX: usize = 1;
const UV: [[f32; 2]; 4] = [[0.25, 0.75], [0.75, 0.75], [0.75, 0.25], [0.25, 0.25]];
const INDICES: [u32; 6] = [0, 1, 2, 0, 2, 3];

#[derive(Clone, Copy)]
struct Shape {
    half: [f32; 2],
    center: f32,
    lateral: bool,
}
fn shape(c: &str) -> Shape {
    let (half, center) = match c {
        "scale-model" => ([0.25, 0.5], 0.),
        "perspective" => ([1.75; 2], 0.),
        "shared-ordinal" | "two-requests" => ([0.25; 2], -0.5),
        _ => ([0.5; 2], 0.),
    };
    Shape {
        half,
        center,
        lateral: matches!(
            c,
            "lateral" | "scale-model" | "shared-ordinal" | "two-requests"
        ),
    }
}
pub fn make_mesh(c: &str, distances: [f32; 4]) -> MeshData {
    let sh = shape(c);
    let [hx, hy] = sh.half;
    let xy = [[-hx, -hy], [hx, -hy], [hx, hy], [-hx, hy]];
    let mut vertices = Vec::new();
    let normal = if sh.lateral {
        Vec3::new(2., -0., 0.)
    } else {
        Vec3::new(-0., 0., 2.)
    };
    for (i, [x, y]) in xy.into_iter().enumerate() {
        let uv = match c {
            "complementary" | "retained-complement" => [0.25; 2],
            "negative-tiny-repeat" | "negative-tiny-mirror" => [-1. / 1073741824., 0.25],
            "clamp" => [2., -1.],
            _ => UV[i],
        };
        // These are literal independently authored positions. No texture
        // sampling, vector normalization or displacement implementation here.
        let z = if c == "neutral-signed" && i == 0 {
            -0.
        } else {
            0.
        };
        let (x, z) = if distances[i] == 0. {
            (x + sh.center, z)
        } else if sh.lateral {
            (x + sh.center + distances[i], z)
        } else {
            (x + sh.center, distances[i])
        };
        vertices.push(Vertex {
            position: Vec3::new(x, y, z),
            normal,
            uv,
        });
    }
    let mut mesh = MeshData::from_vertices(vertices, INDICES.to_vec()).unwrap();
    let complementary = UV.map(|[u, v]| [1. - u, v]).to_vec();
    match c {
        "complementary" => mesh.set_uv1(Some(complementary)).unwrap(),
        "retained-complement" => {
            mesh.set_uv1(Some(vec![[0.25; 2]; 4])).unwrap();
            mesh.set_source_uv0(Some(complementary)).unwrap();
        }
        "streams" => {
            mesh.set_uv1(Some(complementary)).unwrap();
            mesh.set_source_uv0(Some(UV.to_vec())).unwrap();
            mesh.set_tangents(Some(vec![[1., -0., 0., -1.]; 4]))
                .unwrap();
            mesh.set_colors(Some(vec![[1., -0., 0., 1.]; 4])).unwrap();
        }
        _ => {}
    }
    mesh
}
fn camera(c: &str) -> Frame {
    let p = if c == "perspective" {
        let mut p = Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1., 2., 6.).unwrap();
        p.elements[0] = 1.;
        p.elements[5] = 1.;
        p
    } else {
        Mat4::orthographic_rh_zo(-1., 1., -1., 1., 2., 6.).unwrap()
    };
    let mut f = Frame::new_with_camera(
        Mat4::from_translation(Vec3::new(0., 0., -4.)),
        p,
        Vec3::new(0., 0., 4.),
    );
    f.clear = [0., 0., 0., 1.];
    f.ambient = [0.; 3];
    f.sun.color = [0.; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.layer_mask = 1;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = 0.;
    f
}
fn material(color: [f32; 4]) -> Arc<Material> {
    Arc::new(Material {
        base_color: color,
        unlit: true,
        shading_model: ShadingModel::Unlit,
        ..Default::default()
    })
}
fn draw(
    scene: &mut Scene,
    mesh: Arc<MeshData>,
    mat: Arc<Material>,
    model: Mat4,
    layer: u32,
) -> Draw {
    Draw::new(
        scene
            .add_root(Node::new("R93 explicit displacement"))
            .unwrap(),
        mesh,
        mat,
        model,
    )
    .unwrap()
    .with_layer_mask(layer)
    .with_shadows(NodeShadows {
        cast: false,
        receive: false,
    })
}
pub struct Chart {
    pub frame: Frame,
    pub baked: Frame,
    pub source: Texture,
    pub selected: Vec<usize>,
    pub complementary: bool,
    pub transform: TextureTransform,
    pub scale: f32,
    pub bias: f32,
    pub sample_red: [u8; 4],
    pub distances: [f32; 4],
}
pub fn source(red: [u8; 4]) -> Texture {
    let rgba = red
        .into_iter()
        .enumerate()
        .flat_map(|(i, r)| {
            [
                r,
                [251, 7, 133, 19][i],
                [19, 201, 71, 255][i],
                [0, 23, 177, 255][i],
            ]
        })
        .collect();
    Texture::new(2, 2, rgba)
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_filter(TextureFilter::Nearest)
        .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge)
}
pub fn chart(c: &str) -> Chart {
    let patterned = matches!(
        c,
        "vertex-chart"
            | "decoys"
            | "complementary"
            | "retained-complement"
            | "flip"
            | "quarter-turn"
            | "repeat"
            | "negative-tiny-repeat"
            | "negative-tiny-mirror"
            | "clamp"
            | "bias-only"
    );
    let red = if patterned {
        [0, 85, 170, 255]
    } else if matches!(c, "zero-red" | "limit-requests") {
        [0; 4]
    } else {
        [255; 4]
    };
    let mut texture = source(red);
    if c == "decoys" {
        texture = Texture::new(2, 2, red.into_iter().flat_map(|r| [r, 0, 255, 0]).collect())
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Nearest)
            .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge)
            .with_secondary_uv(true);
    }
    texture = match c {
        "repeat" | "negative-tiny-repeat" => {
            texture.with_address_modes(AddressMode::Repeat, AddressMode::Repeat)
        }
        "negative-tiny-mirror" => {
            texture.with_address_modes(AddressMode::MirrorRepeat, AddressMode::ClampToEdge)
        }
        _ => texture,
    };
    let transform = match c {
        "flip" => TextureTransform {
            scale: [-1., 1.],
            offset: [1., 0.],
            ..Default::default()
        },
        "quarter-turn" => TextureTransform {
            offset: [1., 0.],
            rotation: core::f32::consts::FRAC_PI_2,
            ..Default::default()
        },
        "repeat" => TextureTransform {
            offset: [1., -1.],
            ..Default::default()
        },
        _ => TextureTransform::default(),
    };
    let (scale, bias) = match c {
        "negative" => (-0.5, 0.),
        "bias-only" => (0., 0.5),
        "neutral-signed" => (-0., -0.),
        "lateral" | "scale-model" | "shared-ordinal" | "two-requests" | "streams" => (0.25, 0.),
        _ if patterned => (0.75, 0.),
        _ => (0.5, 0.),
    };
    let sample_red = match c {
        "complementary" | "retained-complement" | "flip" => [255, 170, 0, 85],
        "quarter-turn" => [0, 170, 255, 85],
        "negative-tiny-repeat" | "clamp" => [85; 4],
        "negative-tiny-mirror" => [0; 4],
        _ if patterned => [170, 255, 85, 0],
        _ => red,
    };
    // Frozen literal baked geometry, not derived from the sampled byte or factors.
    let distances = match c {
        "zero-red" | "neutral-signed" | "negative-tiny-mirror" | "limit-requests" => [0.; 4],
        "negative" => [-0.5; 4],
        "lateral"
        | "scale-model"
        | "shared-ordinal"
        | "two-requests"
        | "streams"
        | "negative-tiny-repeat"
        | "clamp" => [0.25; 4],
        "vertex-chart" | "decoys" | "repeat" => [0.5, 0.75, 0.25, 0.],
        "complementary" | "retained-complement" | "flip" => [0.75, 0.5, 0., 0.25],
        "quarter-turn" => [0., 0.5, 0.75, 0.25],
        _ => [0.5; 4],
    };
    let mut f = camera(c);
    let mut scene = Scene::new();
    let mesh = Arc::new(make_mesh(c, [0.; 4]));
    let mat = if matches!(c, "standard" | "physical") {
        Arc::new(Material {
            base_color: [0., 0., 0., 1.],
            emissive: [1., 0., 0.],
            specular: 0.,
            shading_model: if c == "standard" {
                ShadingModel::Standard
            } else {
                ShadingModel::Physical
            },
            ..Default::default()
        })
    } else {
        material([1., 0., 0., 1.])
    };
    let model = if c == "scale-model" {
        Mat4::from_scale(Vec3::new(2., 1., 1.))
    } else {
        Mat4::IDENTITY
    };
    f.draws
        .push(draw(&mut scene, mesh.clone(), mat.clone(), model, 0));
    f.draws
        .push(draw(&mut scene, mesh.clone(), mat.clone(), model, 1));
    if matches!(
        c,
        "front" | "zero-red" | "negative" | "bias-only" | "neutral-signed"
    ) {
        let blue = Arc::new(make_mesh("front", [0.25; 4]));
        f.draws.push(draw(
            &mut scene,
            blue,
            material([0., 0., 1., 1.]),
            Mat4::IDENTITY,
            1,
        ));
    } else if matches!(c, "shared-ordinal" | "two-requests") {
        f.draws.push(draw(
            &mut scene,
            mesh.clone(),
            mat,
            Mat4::from_translation(Vec3::X),
            1,
        ));
    }
    let mut selected = match c {
        "hidden" => vec![0],
        "two-requests" => vec![2, 1],
        _ => vec![INDEX],
    };
    if c == "limit-requests" {
        selected.push(0);
        for _ in 0..254 {
            selected.push(f.draws.len());
            let hidden = f.draws[0].clone();
            f.draws.push(hidden);
        }
    }
    let mut baked = f.clone();
    if distances.iter().any(|&d| d != 0.) {
        for &i in &selected {
            baked.draws[i].mesh = Arc::new(make_mesh(c, distances));
        }
    }
    f.validate().unwrap();
    baked.validate().unwrap();
    Chart {
        frame: f,
        baked,
        source: texture,
        selected,
        complementary: matches!(c, "complementary" | "retained-complement"),
        transform,
        scale,
        bias,
        sample_red,
        distances,
    }
}
pub fn source_reference(c: &Chart) {
    assert_eq!(c.source.color_space(), ColorSpace::Linear);
    assert_eq!(c.source.filter(), TextureFilter::Nearest);
    assert_eq!([c.source.width(), c.source.height()], [2, 2]);
    for &i in &c.selected {
        let m = &c.frame.draws[i].mesh;
        for (j, v) in m.vertices().iter().enumerate() {
            let uv = if c.complementary {
                m.secondary_sampling_uv().unwrap()[j]
            } else {
                v.uv
            };
            let r = c.source.sample(c.transform.apply(uv))[0];
            assert_eq!((f64::from(r) * 255.).round() as u8, c.sample_red[j]);
            assert_eq!(
                (f64::from(c.sample_red[j]) / 255. * f64::from(c.scale) + f64::from(c.bias)) as f32,
                c.distances[j]
            );
        }
    }
}
pub fn ordinary(f: &Frame, workers: usize) -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    t.render_with_workers(f, workers).unwrap();
    t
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
pub fn draw_geometry(f: &Frame) -> Vec<u8> {
    let mut out = Vec::new();
    fn word(out: &mut Vec<u8>, v: u32) {
        out.extend_from_slice(&v.to_le_bytes());
    }
    fn floats(out: &mut Vec<u8>, vals: impl IntoIterator<Item = f32>) {
        for v in vals {
            word(out, v.to_bits());
        }
    }
    fn stream<const N: usize>(out: &mut Vec<u8>, values: Option<&[[f32; N]]>) {
        word(out, values.map_or(0, |v| v.len() as u32));
        if let Some(values) = values {
            for &row in values {
                floats(out, row);
            }
        }
    }
    word(&mut out, f.draws.len() as u32);
    word(&mut out, f.layer_mask);
    for d in &f.draws {
        word(&mut out, d.layer_mask);
        floats(&mut out, d.model.elements);
        word(&mut out, d.mesh.vertices().len() as u32);
        for v in d.mesh.vertices() {
            floats(&mut out, v.position.to_array());
            floats(&mut out, v.normal.to_array());
            floats(&mut out, v.uv);
        }
        word(&mut out, d.mesh.indices().len() as u32);
        for &i in d.mesh.indices() {
            word(&mut out, i);
        }
        stream(&mut out, d.mesh.tangents());
        stream(&mut out, d.mesh.uv1());
        stream(&mut out, d.mesh.source_uv0());
        stream(&mut out, d.mesh.colors());
    }
    out
}
pub fn record(name: &str, w: usize, f: &Frame, t: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R93_DISPLACEMENT_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let depth: Vec<u8> = t
            .depth()
            .iter()
            .flat_map(|v| v.to_bits().to_le_bytes())
            .collect();
        std::fs::write(dir.join(format!("{name}-w{w}.rgba")), t.rgba8()).unwrap();
        std::fs::write(dir.join(format!("{name}-w{w}.depth")), depth).unwrap();
        std::fs::write(dir.join(format!("{name}-w{w}.geom")), draw_geometry(f)).unwrap();
    }
}
pub fn ray() -> Ray {
    Ray::new(Vec3::new(0.015625, -0.015625, 4.), -Vec3::Z).unwrap()
}
pub fn check_geometry(a: &Frame, b: &Frame) {
    assert_eq!(draw_geometry(a), draw_geometry(b));
    assert_eq!(
        a.triangle_world_bounds().unwrap(),
        b.triangle_world_bounds().unwrap()
    );
    assert_eq!(
        a.pick_pixel([32, 32], SIZE).unwrap(),
        b.pick_pixel([32, 32], SIZE).unwrap()
    );
    let include = |_: usize, d: &Draw| d.layer_mask & 1 != 0;
    assert_eq!(
        a.pick_filtered(ray(), include),
        b.pick_filtered(ray(), include)
    );
    for (x, y) in a.draws.iter().zip(&b.draws) {
        assert_eq!(x.node, y.node);
        assert_eq!(x.model, y.model);
        assert_eq!(x.prev_model, y.prev_model);
        assert_eq!(x.normal, y.normal);
        assert_eq!(x.shadows, y.shadows);
        assert_eq!(x.selected, y.selected);
        assert_eq!(x.skin_index, y.skin_index);
        assert_eq!(x.morph_weights, y.morph_weights);
        assert!(Arc::ptr_eq(&x.material, &y.material));
    }
    assert_eq!(a.view_projection, b.view_projection);
    assert_eq!(a.view, b.view);
    assert_eq!(a.projection, b.projection);
    assert_eq!(a.unjittered_projection, b.unjittered_projection);
    assert_eq!(a.prev_view_projection, b.prev_view_projection);
    assert_eq!(a.eye, b.eye);
    assert_eq!(a.post_process, b.post_process);
    assert_eq!(a.clear, b.clear);
    assert_eq!(a.layer_mask, b.layer_mask);
}
pub fn front_witness(f: &Frame, t: &SoftwareFramebuffer, moved: bool) {
    let (draw, z, depth, rgba) = if moved {
        (1, 0.5, 0.375, [255, 0, 0, 255])
    } else {
        (2, 0.25, 0.4375, [0, 0, 255, 255])
    };
    let pixel = f.pick_pixel([32, 32], SIZE).unwrap().unwrap();
    assert_eq!(pixel.draw, draw);
    assert!((pixel.depth - depth).abs() < 1e-6);
    let hit = f
        .pick_filtered(ray(), |_, d| d.layer_mask & 1 != 0)
        .unwrap();
    assert_eq!(hit.draw, draw);
    assert_eq!(hit.position.z, z);
    assert_eq!(hit.distance, 4. - z);
    assert_eq!(t.pixels()[32 * 64 + 32], rgba);
    let bounds = f
        .triangle_world_bounds_filtered(|i, _| i == INDEX)
        .unwrap()
        .unwrap();
    let expected = if moved { 0.5 } else { 0. };
    assert_eq!(bounds.min(), Vec3::new(-0.5, -0.5, expected));
    assert_eq!(bounds.max(), Vec3::new(0.5, 0.5, expected));
}
