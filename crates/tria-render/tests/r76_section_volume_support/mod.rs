//! Independently authored native section-volume charts, shared by the old
//! positive and proposed explicit multi-plane capability. No new API here.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, CpuDrawClipPlane, Draw, Frame, Material, NodeShadows,
    SoftwareFramebuffer, Texture, TextureFilter, ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: [u32; 2] = [64, 64];
pub const DRAW: usize = 2;
pub const VARYING_DRAW: usize = 1;
const RED: [u8; 4] = [255, 0, 0, 255];
const BLUE: [u8; 4] = [0, 0, 255, 255];
const MAGENTA: [u8; 4] = [255, 0, 255, 255];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const PALETTE: [[u8; 4]; 4] = [
    RED,
    [0, 255, 0, 255],
    [0, 255, 255, 255],
    [255, 255, 0, 255],
];
const SENTINEL: ([u8; 4], u32) = ([11, 29, 47, 83], 0x7fc0_1234);

#[derive(Clone, Copy, Debug)]
pub enum Shape {
    Full,
    Right,
    All,
    Any,
    Three,
    Empty,
}

pub fn shape_name(shape: Shape) -> &'static str {
    match shape {
        Shape::Full => "full",
        Shape::Right => "right",
        Shape::All => "all",
        Shape::Any => "any",
        Shape::Three => "three",
        Shape::Empty => "empty",
    }
}

pub fn red_count(shape: Shape) -> usize {
    match shape {
        Shape::Full => 1024,
        Shape::Right => 512,
        Shape::All => 256,
        Shape::Any => 768,
        Shape::Three => 36,
        Shape::Empty => 0,
    }
}

fn solid(rgb: [f32; 3]) -> Material {
    Material {
        unlit: true,
        double_sided: true,
        base_color: [rgb[0], rgb[1], rgb[2], 1.],
        ..Default::default()
    }
}

fn polygon(parts: &[&[[f32; 2]]], z: f32) -> MeshData {
    let mut vertices = Vec::new();
    let mut indices = Vec::new();
    for &points in parts {
        let base = vertices.len() as u32;
        for &[x, y] in points {
            vertices.push(Vertex {
                position: Vec3::new(x, y, z),
                normal: Vec3::Z,
                uv: [x + 0.5, 0.5 - y],
            });
        }
        for j in 1..points.len() as u32 - 1 {
            indices.extend([base, base + j, base + j + 1]);
        }
    }
    MeshData::from_vertices(vertices, indices).unwrap()
}

fn square(l: f32, b: f32, r: f32, t: f32) -> [[f32; 2]; 4] {
    [[l, b], [r, b], [r, t], [l, t]]
}

fn add(
    scene: &mut Scene,
    frame: &mut Frame,
    mesh: MeshData,
    material: Material,
    model: Mat4,
    layer: u32,
    selected: bool,
) {
    let id = scene.add_root(Node::new("R76 section chart")).unwrap();
    let mut draw = Draw::new(id, Arc::new(mesh), Arc::new(material), model)
        .unwrap()
        .with_shadows(NodeShadows {
            cast: false,
            receive: false,
        });
    draw.layer_mask = layer;
    draw.selected = selected;
    frame.draws.push(draw);
}

pub fn chart(shape: Shape, selected: bool, shifted: bool) -> Frame {
    let projection = Mat4::orthographic_rh_zo(-1., 1., -1., 1., 1., 5.).unwrap();
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    frame.layer_mask = 1;
    frame.clear = [0., 0., 0., 1.];
    frame.ambient = [0.; 3];
    frame.sun.color = [0.; 3];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.post_process.outline_width = if selected { 2. } else { 0. };
    frame.post_process.outline_color = [1., 0.5, 0., 1.];
    assert_eq!(
        frame.view_projection.transform_vec4([0., 0., -2., 1.]),
        [0., 0., 0.25, 1.]
    );
    assert_eq!(
        frame.view_projection.transform_vec4([0., 0., -4., 1.]),
        [0., 0., 0.75, 1.]
    );
    let mut scene = Scene::new();
    // Hidden ordinal zero would cover the whole target if accidental layer/
    // filtered-index lookup were used. Far blue ordinal one is never cut.
    let entire = square(-1., -1., 1., 1.);
    add(
        &mut scene,
        &mut frame,
        polygon(&[&entire], -1.5),
        solid([0., 1., 0.]),
        Mat4::IDENTITY,
        2,
        false,
    );
    add(
        &mut scene,
        &mut frame,
        polygon(&[&entire], -4.),
        solid([0., 0., 1.]),
        Mat4::IDENTITY,
        1,
        false,
    );
    let all = square(-0.5, -0.5, 0.5, 0.5);
    let right = square(0., -0.5, 0.5, 0.5);
    let tr = square(0., 0., 0.5, 0.5);
    let tl = square(-0.5, 0., 0., 0.5);
    let br = square(0., -0.5, 0.5, 0.);
    // Direct authored intersection vertices. No clipping algorithm or product
    // plane implementation is used. The diagonal is between pixel centers.
    let tri = [[0., 0.], [17. / 64., 0.], [0., 17. / 64.]];
    let parts: Vec<&[[f32; 2]]> = match shape {
        Shape::Full => vec![&all],
        Shape::Right => vec![&right],
        Shape::All => vec![&tr],
        Shape::Any => vec![&tr, &tl, &br],
        Shape::Three => vec![&tri],
        Shape::Empty => Vec::new(),
    };
    if !parts.is_empty() {
        assert_eq!(frame.draws.len(), DRAW);
        let model = Mat4::from_translation(Vec3::new(if shifted { 0.25 } else { 0. }, 0., 0.));
        add(
            &mut scene,
            &mut frame,
            polygon(&parts, -2.),
            solid([1., 0., 0.]),
            model,
            1,
            selected,
        );
    }
    let badge = square(-0.875, 0.625, -0.625, 0.875);
    add(
        &mut scene,
        &mut frame,
        polygon(&[&badge], -2.),
        solid([1., 0., 1.]),
        Mat4::IDENTITY,
        1,
        false,
    );
    frame
}

// Pixel-center rational inequalities separate from the manually authored
// triangles. X*64 = 2*x+1-64 (shifted by +16), Y*64 = 63-2*y.
pub fn chart_literal(shape: Shape, shifted: bool, x: u32, y: u32) -> ([u8; 4], f32) {
    if (4..12).contains(&x) && (4..12).contains(&y) {
        return (MAGENTA, 0.25);
    }
    let xn = 2 * x as i32 + 1 - 64 - if shifted { 16 } else { 0 };
    let yn = 63 - 2 * y as i32;
    let inside = (-32..32).contains(&xn) && (-32..32).contains(&yn);
    let keep = match shape {
        Shape::Full => true,
        Shape::Right => xn >= 0,
        Shape::All => xn >= 0 && yn >= 0,
        Shape::Any => xn >= 0 || yn >= 0,
        Shape::Three => xn >= 0 && yn >= 0 && xn + yn <= 17,
        Shape::Empty => false,
    };
    if inside && keep {
        (RED, 0.25)
    } else {
        (BLUE, 0.75)
    }
}

pub fn check_chart(fb: &SoftwareFramebuffer, shape: Shape, selected: bool, shifted: bool) {
    let name = shape_name(shape);
    let mut count = 0;
    let mut outline = 0;
    for y in 0..64 {
        for x in 0..64 {
            let i = (y * 64 + x) as usize;
            let (rgba, depth) = chart_literal(shape, shifted, x, y);
            assert_eq!(
                fb.depth()[i].to_bits(),
                depth.to_bits(),
                "{name} depth ({x},{y})"
            );
            count += usize::from(rgba == RED);
            if !selected || !(12..60).contains(&x) || !(12..52).contains(&y) {
                assert_eq!(fb.pixels()[i], rgba, "{name} RGBA ({x},{y})");
            } else if fb.pixels()[i] != rgba {
                outline += 1;
            }
        }
    }
    assert_eq!(count, red_count(shape));
    if selected {
        assert!(outline > 0, "selected outline nonvacuous");
    }
}

pub fn ordinary(frame: &Frame, workers: usize) -> SoftwareFramebuffer {
    let mut target = SoftwareFramebuffer::new(64, 64).unwrap();
    target.render_with_workers(frame, workers).unwrap();
    target
}

pub fn old_plane(draw_index: usize, shifted: bool) -> CpuDrawClipPlane {
    CpuDrawClipPlane {
        draw_index,
        normal: Vec3::X,
        constant: if shifted { -0.25 } else { 0. },
    }
}

pub fn single(
    frame: &Frame,
    draw_index: usize,
    shifted: bool,
    workers: usize,
) -> SoftwareFramebuffer {
    let mut target = SoftwareFramebuffer::new(64, 64).unwrap();
    target
        .render_with_world_clipping(frame, &[old_plane(draw_index, shifted)], workers)
        .unwrap();
    target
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
    let mut target = SoftwareFramebuffer::new(64, 64).unwrap();
    target.clear(SENTINEL.0, f32::from_bits(SENTINEL.1));
    target
}

pub fn unchanged(target: &SoftwareFramebuffer) {
    assert!(target.pixels().iter().all(|x| *x == SENTINEL.0));
    assert!(target.depth().iter().all(|x| x.to_bits() == SENTINEL.1));
}

pub fn record(name: &str, worker: usize, fb: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R76_SECTION_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let depth: Vec<u8> = fb
            .depth()
            .iter()
            .flat_map(|v| v.to_bits().to_le_bytes())
            .collect();
        std::fs::write(dir.join(format!("{name}-w{worker}.rgba")), fb.rgba8()).unwrap();
        std::fs::write(dir.join(format!("{name}-w{worker}.depth")), depth).unwrap();
    }
}

pub fn varying_frame() -> Frame {
    let mut projection = Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1., 1., 3.).unwrap();
    projection.elements[0] = 1.;
    projection.elements[5] = 1.;
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    frame.layer_mask = 1;
    frame.clear = [0., 0., 0., 1.];
    frame.post_process.tone_map = ToneMapMode::Linear;
    let xy = square(-0.5, -0.5, 0.5, 0.5);
    let mut scene = Scene::new();
    add(
        &mut scene,
        &mut frame,
        polygon(&[&xy], -1.5),
        solid([0., 1., 0.]),
        Mat4::IDENTITY,
        2,
        false,
    );
    // Same projected coverage, unequal positive W=1.5 and 2.5; analytic
    // perspective U and depth independent of the new volume implementation.
    let vertices = [
        (-0.5, -0.5, 1.5, 0., 1.),
        (0.5, -0.5, 2.5, 1., 1.),
        (0.5, 0.5, 2.5, 1., 0.),
        (-0.5, 0.5, 1.5, 0., 0.),
    ]
    .into_iter()
    .map(|(x, y, w, u, v)| Vertex {
        position: Vec3::new(x * w, y * w, -w),
        normal: Vec3::Z,
        uv: [u, v],
    })
    .collect();
    let texture = Texture::new(4, 1, PALETTE.into_iter().flatten().collect())
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_filter(TextureFilter::Nearest)
        .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge);
    let material = Material {
        unlit: true,
        double_sided: true,
        texture: Some(Arc::new(texture)),
        ..Default::default()
    };
    assert_eq!(frame.draws.len(), VARYING_DRAW);
    add(
        &mut scene,
        &mut frame,
        MeshData::from_vertices(vertices, vec![0, 1, 2, 0, 2, 3]).unwrap(),
        material,
        Mat4::IDENTITY,
        1,
        false,
    );
    frame
}

pub fn varying_kept(shape: Shape, x: u32, y: u32) -> bool {
    (16..48).contains(&x)
        && (16..48).contains(&y)
        && match shape {
            Shape::Full => true,
            Shape::Right => x >= 32,
            Shape::All => x >= 32 && y < 32,
            Shape::Any => x >= 32 || y < 32,
            _ => unreachable!("varying mask only tests projected signs"),
        }
}

pub fn check_varying(fb: &SoftwareFramebuffer, old: &SoftwareFramebuffer, shape: Shape) {
    let mut count = 0;
    for y in 0..64 {
        for x in 0..64 {
            let i = (y * 64 + x) as usize;
            if varying_kept(shape, x, y) {
                let s = (x as f64 + 0.5 - 16.) / 32.;
                let u = 3. * s / (5. - 2. * s);
                let texel = (u * 4.).floor() as usize;
                let ideal = 0.5 + (f64::from(0.9_f32) - 0.5) * s;
                assert_eq!(fb.pixels()[i], PALETTE[texel]);
                assert!((f64::from(fb.depth()[i]) - ideal).abs() <= 2e-7);
                assert_eq!(fb.pixels()[i], old.pixels()[i]);
                assert_eq!(fb.depth()[i].to_bits(), old.depth()[i].to_bits());
                count += 1;
            } else {
                assert_eq!(fb.pixels()[i], BLACK);
                assert_eq!(fb.depth()[i], 1.);
            }
        }
    }
    assert_eq!(count, red_count(shape));
}
