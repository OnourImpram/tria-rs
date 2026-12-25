//! Wide lines, dashes, sized points and sprites in the pictures of the CPU renderer.
use std::sync::Arc;

use tria_geometry::{MeshData, Topology, Vertex};
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{
    AddressMode, Fog, LineStyle, Material, PointStyle, SizeUnit, SoftwareFramebuffer, Stage,
    Texture, TextureFilter,
};
use tria_scene::{Node, NodeId};

const SIZE: u32 = 80;
const BLUE: [u8; 4] = [0, 0, 255, 255];
const BLACK: [u8; 4] = [0, 0, 0, 255];

fn mesh(points: &[[f32; 3]], indices: Vec<u32>, topology: Topology) -> MeshData {
    let vertex = |p: &[f32; 3]| Vertex {
        position: Vec3::from_array(*p),
        normal: Vec3::ZERO,
        uv: [0.0; 2],
    };
    let vertices = points.iter().map(vertex).collect();
    MeshData::from_vertices_with_topology(vertices, indices, topology).unwrap()
}

/// One line through all points.
fn polyline(points: &[[f32; 3]]) -> MeshData {
    let segments = 1..points.len() as u32;
    let indices = segments.flat_map(|i| [i - 1, i]).collect();
    mesh(points, indices, Topology::LineList)
}

fn dot() -> MeshData {
    mesh(&[[0.0; 3]], vec![0], Topology::PointList)
}

fn add(stage: &mut Stage, mesh: MeshData, material: Material, at: Vec3) -> NodeId {
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(material);
    let mut node = Node::new("object");
    node.transform_mut().set_translation(at);
    let node = stage.scene.add_root(node).unwrap();
    stage.attach(node, mesh, material).unwrap();
    node
}

struct Picture(SoftwareFramebuffer);

impl Picture {
    /// 8 by 8 world units in 80 by 80 pixels, seen along -Z.
    fn new(stage: &Stage) -> Self {
        Self::culled(stage, true, Vec3::ZERO)
    }

    fn culled(stage: &Stage, cull: bool, target: Vec3) -> Self {
        let eye = target + Vec3::Z * 10.0;
        let view = Mat4::look_at_rh(eye, target, Vec3::Y).unwrap();
        let projection = Mat4::orthographic_rh_zo(-4.0, 4.0, -4.0, 4.0, 0.1, 40.0).unwrap();
        let mut frame = stage
            .extract_with_camera(view, projection, eye, cull)
            .unwrap();
        frame.clear = [0.0, 0.0, 0.0, 1.0];
        let mut image = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
        image.render(&frame).unwrap();
        Self(image)
    }

    /// Pixel that shows a world position.
    fn at(&self, x: f32, y: f32) -> [u8; 4] {
        let pixel = |v: f32| ((v + 4.0) * 10.0) as usize;
        self.0.pixels()[pixel(-y) * SIZE as usize + pixel(x)]
    }

    fn count(&self, color: [u8; 4]) -> usize {
        self.0.pixels().iter().filter(|p| **p == color).count()
    }
}

fn blue_line(style: LineStyle) -> Material {
    Material {
        base_color: [0.0, 0.0, 1.0, 1.0],
        line: Some(style),
        ..Default::default()
    }
}

fn wide(width: f32) -> LineStyle {
    LineStyle {
        width,
        ..Default::default()
    }
}

#[test]
fn a_wide_line_covers_its_width_and_no_light_or_fog_changes_it() {
    let mut stage = Stage::default();
    stage.lights.fog = Fog::Exp2 {
        color: [1.0; 3],
        density: 9.0,
    };
    let line = polyline(&[[-2.0, 0.0, 0.0], [2.0, 0.0, 0.0]]);
    add(&mut stage, line, blue_line(wide(6.0)), Vec3::ZERO);
    let picture = Picture::new(&stage);
    // 40 pixels long and 6 wide.
    assert_eq!(picture.count(BLUE), 240);
    assert_eq!(picture.count(BLACK), 80 * 80 - 240);
    assert_eq!(picture.at(0.0, 0.25), BLUE);
    assert_eq!(picture.at(0.0, 0.35), BLACK);
}

#[test]
fn a_solid_polyline_has_no_gap_and_a_glassy_one_no_seam() {
    // A coil with many short segments and all directions.
    let coil: Vec<[f32; 3]> = (0..=90)
        .map(|i| {
            let (turn, radius) = (i as f32 * 0.2, 1.0 + i as f32 * 0.025);
            [turn.cos() * radius, turn.sin() * radius, 0.0]
        })
        .collect();
    let mut stage = Stage::default();
    let glass = Material {
        base_color: [0.0, 0.0, 1.0, 0.5],
        ..blue_line(wide(1.5))
    };
    let node = add(&mut stage, polyline(&coil), glass, Vec3::ZERO);
    let picture = Picture::new(&stage);
    // Blue 0.5 over black is 188. A pixel that two segments cover would be 0.75 or 225.
    let half = picture.count([0, 0, 188, 255]);
    assert_eq!(half + picture.count(BLACK), 80 * 80);
    // 18 radians at a mean radius of 21 pixels are 382 pixels, 1.5 wide.
    assert!((540..=600).contains(&half), "{half}");
    // Every pixel along the line itself is covered. The first one may lie before the start.
    let line = add(
        &mut stage,
        polyline(&coil),
        blue_line(wide(3.0)),
        Vec3::ZERO,
    );
    let picture = Picture::new(&stage);
    for pair in coil.windows(2) {
        for step in 1..=8 {
            let t = step as f32 / 8.0;
            let [x, y] = [0, 1].map(|k| pair[0][k] * (1.0 - t) + pair[1][k] * t);
            assert_ne!(picture.at(x, y), BLACK, "hole at ({x}, {y})");
        }
    }
    stage.detach(node);
    stage.detach(line);
}

#[test]
fn corners_of_a_box_are_filled() {
    // Twelve edges, not one line: some corners are mitered and some round.
    let edges = MeshData::cuboid(4.0, 4.0, 4.0).unwrap().edges(0.1).unwrap();
    let mut stage = Stage::default();
    add(&mut stage, edges, blue_line(wide(9.0)), Vec3::ZERO);
    let picture = Picture::new(&stage);
    // A round corner reaches 0.45 from (2, 2) and a mitered one 0.45 along both axes.
    for (x, y) in [(1.0, 1.0), (-1.0, 1.0), (1.0, -1.0), (-1.0, -1.0)] {
        assert_eq!(picture.at(x * 2.28, y * 2.28), BLUE);
        assert_eq!(picture.at(x * 2.53, y * 2.53), BLACK);
    }
}

#[test]
fn dashes_and_gaps_have_their_length() {
    let mut stage = Stage::default();
    let dashed = LineStyle {
        dash: 1.0,
        gap: 0.5,
        ..wide(2.0)
    };
    let line = polyline(&[[-3.0, 0.0, 0.0], [3.0, 0.0, 0.0]]);
    add(&mut stage, line, blue_line(dashed), Vec3::ZERO);
    let picture = Picture::new(&stage);
    // Four dashes of 10 by 2 pixels.
    assert_eq!(picture.count(BLUE), 80);
    for (x, color) in [(-2.5, BLUE), (-1.75, BLACK), (-1.0, BLUE), (2.75, BLACK)] {
        assert_eq!(picture.at(x, 0.05), color, "at {x}");
    }
}

/// Red, green in the upper and blue, white in the lower row.
fn quarters() -> Arc<Texture> {
    let rows = [
        [255, 0, 0, 255],
        [0, 255, 0, 255],
        [0, 0, 255, 255],
        [255, 255, 255, 0],
    ];
    let large = (0..64).map(|i| rows[(i / 32) * 2 + (i % 8) / 4]);
    let pixels = large.flatten().collect();
    let clamp = AddressMode::ClampToEdge;
    Arc::new(
        Texture::new(8, 8, pixels)
            .unwrap()
            .with_address_modes(clamp, clamp),
    )
}

#[test]
fn a_sprite_faces_the_camera_upright_and_cuts_out_its_holes() {
    let sprite = |style| Material {
        texture: Some(quarters()),
        alpha_cutoff: Some(0.5),
        point: Some(style),
        ..Default::default()
    };
    let mut stage = Stage::default();
    let style = PointStyle {
        size: [1.0, 2.0],
        ..Default::default()
    };
    let node = add(&mut stage, dot(), sprite(style), Vec3::ZERO);
    // Turned away and tilted. Only the scale matters: 2 by 2 units.
    let turn = Quat::from_axis_angle(Vec3::new(1.0, 2.0, 3.0), 2.0).unwrap();
    let mut root = stage.scene.node_mut(node).unwrap();
    let transform = root.transform_mut();
    transform.set_rotation(turn);
    transform.set_scale(Vec3::new(2.0, 1.0, 1.0));
    let picture = Picture::new(&stage);
    assert_eq!(picture.at(-0.7, 0.7), [255, 0, 0, 255]);
    assert_eq!(picture.at(0.7, 0.7), [0, 255, 0, 255]);
    assert_eq!(picture.at(-0.7, -0.7), BLUE);
    assert_eq!(picture.at(0.7, -0.7), BLACK, "the hole");
    assert_eq!(picture.at(-1.05, 0.0), BLACK);
}

#[test]
fn points_have_a_size_in_pixels_or_in_the_world() {
    let row: Vec<[f32; 3]> = (0..4).map(|i| [i as f32 - 1.5, 0.0, 0.0]).collect();
    let cloud = || mesh(&row, vec![0, 1, 2, 3], Topology::PointList);
    for (units, size, side) in [(SizeUnit::Pixels, 5.0, 5), (SizeUnit::World, 0.4, 4)] {
        let mut stage = Stage::default();
        let material = Material {
            base_color: [0.0, 0.0, 1.0, 1.0],
            point: Some(PointStyle {
                size: [size; 2],
                units,
                ..Default::default()
            }),
            ..Default::default()
        };
        add(&mut stage, cloud(), material, Vec3::new(0.05, 0.05, 0.0));
        let blue = Picture::new(&stage).count(BLUE);
        assert_eq!(blue, 4 * side * side, "{units:?}");
    }
}

#[test]
fn what_reaches_into_the_view_is_not_culled() {
    let mut stage = Stage::default();
    let line = [[-9.0, 0.0, 0.0], [9.0, 0.0, 0.0]];
    for (y, units, width) in [(4.2, SizeUnit::World, 1.0), (-4.2, SizeUnit::Pixels, 10.0)] {
        let style = LineStyle {
            units,
            ..wide(width)
        };
        add(&mut stage, polyline(&line), blue_line(style), Vec3::Y * y);
    }
    let sprite = Material {
        point: Some(PointStyle {
            size: [3.0; 2],
            anchor: [0.0, 0.5],
            ..Default::default()
        }),
        ..Default::default()
    };
    add(&mut stage, dot(), sprite, Vec3::new(-5.0, 0.0, 0.0));
    let culled = Picture::culled(&stage, true, Vec3::ZERO);
    assert_eq!(culled.0, Picture::culled(&stage, false, Vec3::ZERO).0);
    assert_eq!(culled.at(0.0, 3.9), BLUE);
    assert_eq!(culled.at(0.0, -3.9), BLUE);
    assert_eq!(culled.at(-3.0, 0.0), [255; 4]);
    // Far away the world sized ones are left out.
    let eye = Vec3::Z * 10.0;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let narrow = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.1, 40.0).unwrap();
    let frame = stage.extract_with_camera(view, narrow, eye, true).unwrap();
    assert_eq!(frame.draws.len(), 1);
}

#[test]
fn styles_change_only_the_meshes_they_are_for() {
    let styled = Material {
        line: Some(wide(9.0)),
        point: Some(PointStyle::default()),
        ..Default::default()
    };
    let shot = |mesh: MeshData, material: Material| {
        let mut stage = Stage::default();
        add(&mut stage, mesh, material, Vec3::ZERO);
        Picture::new(&stage).0
    };
    let ball = || MeshData::uv_sphere(1.0, 12, 8).unwrap();
    assert_eq!(shot(ball(), styled), shot(ball(), Material::default()));
}

#[test]
fn lines_and_points_of_one_pixel_glow_like_wide_ones() {
    let glowing = Material {
        base_color: [0.0, 0.0, 1.0, 1.0],
        emissive: [0.5, 0.0, 0.0],
        emissive_strength: 2.0,
        unlit: true,
        ..Default::default()
    };
    for shape in [polyline(&[[-2.0, 0.05, 0.0], [2.0, 0.05, 0.0]]), dot()] {
        let mut stage = Stage::default();
        // Alpha of a corner means nothing for a material that does not blend.
        let count = shape.vertices().len();
        let shape = shape
            .with_colors(vec![[1.0, 1.0, 1.0, 0.5]; count])
            .unwrap();
        add(&mut stage, shape, glowing.clone(), Vec3::new(0.0, 0.0, 0.0));
        let Picture(image) = Picture::new(&stage);
        let drawn = |p: &&[u8; 4]| **p != BLACK;
        let colors: Vec<_> = image.pixels().iter().filter(drawn).collect();
        assert!(!colors.is_empty());
        assert!(
            colors.iter().all(|c| **c == [255, 0, 255, 255]),
            "{colors:?}"
        );
    }
}

#[test]
fn nearest_pixel_art_has_no_interpolated_colors() {
    let base = Texture::new(2, 1, vec![255, 0, 0, 255, 0, 255, 0, 255]).unwrap();
    let picture = |filter| {
        let mut stage = Stage::default();
        add(
            &mut stage,
            MeshData::plane(4.0, 4.0).unwrap(),
            Material {
                texture: Some(Arc::new(base.clone().with_filter(filter))),
                unlit: true,
                ..Default::default()
            },
            Vec3::ZERO,
        );
        Picture::new(&stage)
    };
    let nearest = picture(TextureFilter::Nearest);
    assert_eq!(nearest.count([255, 0, 0, 255]), 800);
    assert_eq!(nearest.count([0, 255, 0, 255]), 800);
    let linear = picture(TextureFilter::Linear);
    let mixed = linear.at(-0.05, 0.05);
    assert!(mixed[0] > 100 && mixed[1] > 100);
}
