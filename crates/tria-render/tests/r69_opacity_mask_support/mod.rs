//! Shared independent pixel/depth witnesses for the separate CPU opacity-map draft.
use std::path::PathBuf;
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, Draw, Frame, Material, NodeShadows, SoftwareFramebuffer, Texture,
    TextureFilter, TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: u32 = 64;
const RED: [u8; 4] = [255, 0, 0, 255];
const BLUE: [u8; 4] = [0, 0, 255, 255];

#[derive(Clone, Copy)]
pub struct Case {
    pub name: &'static str,
    pub green: [u8; 2],
    pub filter: TextureFilter,
    pub shift: bool,
    pub complementary: bool,
    pub factor: f32,
    pub vertex_alpha: f32,
    pub base_alpha: Option<[u8; 2]>,
    pub cutoff: f32,
    pub legacy: [bool; 2],
    pub desired: [bool; 2],
}

const BINARY: Case = Case {
    name: "green-decoy-binary",
    green: [0, 255],
    filter: TextureFilter::Nearest,
    shift: false,
    complementary: false,
    factor: 1.,
    vertex_alpha: 1.,
    base_alpha: None,
    cutoff: 0.5,
    legacy: [true, true],
    desired: [false, true],
};

pub const CASES: [Case; 10] = [
    BINARY,
    Case {
        name: "green-127-128",
        green: [127, 128],
        ..BINARY
    },
    Case {
        name: "repeat-shift",
        shift: true,
        desired: [true, false],
        ..BINARY
    },
    Case {
        name: "retained-source-uv0",
        complementary: true,
        desired: [true, false],
        ..BINARY
    },
    Case {
        name: "bilinear-crossing",
        filter: TextureFilter::Linear,
        ..BINARY
    },
    Case {
        // Left: 1/2 * 1/2 * 1 * 0 = 0. Right:
        // 1/2 * 1/2 * (128/255) * 1 < .2.
        name: "base-vertex-factor-intersection",
        factor: 0.5,
        vertex_alpha: 0.5,
        base_alpha: Some([255, 128]),
        cutoff: 0.2,
        legacy: [true, false],
        desired: [false, false],
        ..BINARY
    },
    Case {
        // Green 255 times factor .5 equals the cutoff, which remains inclusive.
        name: "inclusive-cutoff",
        factor: 0.5,
        ..BINARY
    },
    Case {
        name: "cutoff-zero",
        green: [0, 0],
        cutoff: 0.,
        legacy: [true, true],
        desired: [true, true],
        ..BINARY
    },
    Case {
        name: "white-green-noop",
        green: [255, 255],
        desired: [true, true],
        ..BINARY
    },
    Case {
        name: "base-alpha-retained",
        green: [255, 255],
        base_alpha: Some([0, 255]),
        legacy: [false, true],
        desired: [false, true],
        ..BINARY
    },
];

pub fn source(case: Case) -> Texture {
    // Red, blue and alpha all carry the wrong channel signal. Only green
    // is the requested opacity, independently of the base material RGB.
    Texture::new(
        2,
        1,
        vec![255, case.green[0], 255, 255, 0, case.green[1], 0, 0],
    )
    .unwrap()
    .with_color_space(ColorSpace::Linear)
    .with_filter(case.filter)
    .with_address_modes(
        if case.shift {
            AddressMode::Repeat
        } else {
            AddressMode::ClampToEdge
        },
        AddressMode::ClampToEdge,
    )
}

pub fn transform(case: Case) -> TextureTransform {
    TextureTransform {
        offset: [if case.shift { 0.5 } else { 0. }, 0.],
        ..Default::default()
    }
}

fn quad(rect: [f32; 4], z: f32, alpha: f32, complementary: bool) -> Arc<MeshData> {
    let [l, b, r, t] = rect;
    let uv = [[0., 1.], [1., 1.], [1., 0.], [0., 0.]];
    let mut mesh = MeshData::from_vertices(
        [[l, b], [r, b], [r, t], [l, t]]
            .into_iter()
            .zip(uv)
            .map(|([x, y], uv)| Vertex {
                position: Vec3::new(x, y, z),
                normal: Vec3::Z,
                uv,
            })
            .collect(),
        vec![0, 1, 2, 0, 2, 3],
    )
    .unwrap();
    mesh.set_colors(Some(vec![[1., 1., 1., alpha]; 4])).unwrap();
    if complementary {
        // Authored primary may be UV1: retained source UV0 explicitly
        // reverses U and takes precedence over an independently stored UV1.
        mesh.set_uv1(Some(uv.to_vec())).unwrap();
        mesh.set_source_uv0(Some(uv.map(|[u, v]| [1. - u, v]).to_vec()))
            .unwrap();
    }
    Arc::new(mesh)
}

fn solid(color: [f32; 4]) -> Material {
    Material {
        base_color: color,
        unlit: true,
        ..Default::default()
    }
}

fn add(scene: &mut Scene, frame: &mut Frame, mesh: Arc<MeshData>, material: Material, mask: u32) {
    let id = scene.add_root(Node::new("R69 opacity map")).unwrap();
    frame.draws.push(
        Draw::new(id, mesh, Arc::new(material), Mat4::IDENTITY)
            .unwrap()
            .with_layer_mask(mask)
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            }),
    );
}

fn background() -> (Scene, Frame) {
    let mut scene = Scene::new();
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.);
    frame.clear = [0., 0., 0., 1.];
    frame.ambient = [0.; 3];
    frame.sun.color = [0.; 3];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.post_process.outline_width = 0.;
    // Deliberately earlier hidden ordinal. Requests refer to original row 2.
    add(
        &mut scene,
        &mut frame,
        quad([-1., -1., 1., 1.], 0.1, 1., false),
        solid([0., 1., 0., 1.]),
        0,
    );
    add(
        &mut scene,
        &mut frame,
        quad([-1., -1., 1., 1.], 0.75, 1., false),
        solid([0., 0., 1., 1.]),
        u32::MAX,
    );
    (scene, frame)
}

pub fn frame(case: Case) -> Frame {
    let (mut scene, mut frame) = background();
    let mut material = solid([1., 0., 0., case.factor]);
    material.alpha_cutoff = Some(case.cutoff);
    material.texture = case.base_alpha.map(|a| {
        Arc::new(
            Texture::new(2, 1, vec![255, 255, 255, a[0], 255, 255, 255, a[1]])
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest)
                .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge),
        )
    });
    add(
        &mut scene,
        &mut frame,
        quad(
            [-0.5, -0.5, 0.5, 0.5],
            0.25,
            case.vertex_alpha,
            case.complementary,
        ),
        material,
        u32::MAX,
    );
    assert_eq!(frame.draws.len(), 3);
    frame
}

pub fn reference(visible: [bool; 2]) -> Frame {
    let (mut scene, mut frame) = background();
    // Independently authored smaller opaque world quads, no UV mask API.
    for (half, show) in visible.into_iter().enumerate() {
        if show {
            let x = if half == 0 { -0.5 } else { 0. };
            add(
                &mut scene,
                &mut frame,
                quad([x, -0.5, x + 0.5, 0.5], 0.25, 1., false),
                solid([1., 0., 0., 1.]),
                u32::MAX,
            );
        }
    }
    frame
}

pub fn expected(visible: [bool; 2]) -> (Vec<u8>, Vec<u8>) {
    let mut rgba = Vec::new();
    let mut depth = Vec::new();
    for y in 0..SIZE {
        for x in 0..SIZE {
            let red = (16..48).contains(&y)
                && ((visible[0] && (16..32).contains(&x)) || (visible[1] && (32..48).contains(&x)));
            rgba.extend_from_slice(if red { &RED } else { &BLUE });
            depth.extend_from_slice(
                &(if red { 0.25_f32 } else { 0.75_f32 })
                    .to_bits()
                    .to_le_bytes(),
            );
        }
    }
    (rgba, depth)
}

pub fn buffers(fb: &SoftwareFramebuffer) -> (Vec<u8>, Vec<u8>) {
    (
        fb.pixels().as_flattened().to_vec(),
        fb.depth()
            .iter()
            .flat_map(|v| v.to_bits().to_le_bytes())
            .collect(),
    )
}

pub fn capture(fb: &SoftwareFramebuffer, name: &str, visible: [bool; 2]) {
    let actual = buffers(fb);
    assert_eq!(
        actual,
        expected(visible),
        "complete analytic RGBA/depth {name}"
    );
    if let Some(root) = std::env::var_os("TRIA_R69_OPACITY_MASK_RAW_DIR").map(PathBuf::from) {
        std::fs::create_dir_all(&root).unwrap();
        std::fs::write(root.join(format!("{name}.rgba")), actual.0).unwrap();
        std::fs::write(root.join(format!("{name}.depth")), actual.1).unwrap();
    }
}

pub fn rendered(frame: &Frame, workers: usize) -> SoftwareFramebuffer {
    let mut fb = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    fb.render_with_workers(frame, workers).unwrap();
    fb
}

pub fn red_count(visible: [bool; 2]) -> usize {
    visible.into_iter().filter(|v| *v).count() * 512
}

pub fn desired_difference(case: Case) -> usize {
    case.legacy
        .into_iter()
        .zip(case.desired)
        .filter(|(a, b)| a != b)
        .count()
        * 512
}
