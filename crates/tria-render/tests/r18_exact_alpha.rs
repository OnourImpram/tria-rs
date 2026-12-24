//! Equality at a mask threshold is an exact mathematical decision even when
//! the vertex barycentric weights or bilinear texture weights are rounded.
use std::sync::Arc;

use tria_geometry::{MeshData, Topology, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{AddressMode, ColorSpace, Draw, Frame, Material, SoftwareFramebuffer, Texture};
use tria_scene::{Node, Scene};

const SIZE: [u32; 2] = [192, 144];

fn triangle(positions: [[f32; 3]; 3], alpha: Option<[f32; 3]>) -> Arc<MeshData> {
    let mut mesh = MeshData::from_vertices_with_topology(
        positions
            .into_iter()
            .zip([[0., 0.], [1., 0.], [0.5, 1.]])
            .map(|(position, uv)| Vertex {
                position: Vec3::from_array(position),
                normal: Vec3::Z,
                uv,
            })
            .collect(),
        vec![0, 1, 2],
        Topology::TriangleList,
    )
    .unwrap();
    if let Some(alpha) = alpha {
        mesh.set_colors(Some(alpha.map(|a| [1., 1., 1., a]).to_vec()))
            .unwrap();
    }
    Arc::new(mesh)
}

fn render(
    mesh: &Arc<MeshData>,
    projection: Mat4,
    cutoff: f32,
    factor: f32,
    texture: Option<Arc<Texture>>,
) -> SoftwareFramebuffer {
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    frame.clear = [0.; 4];
    let node = Scene::new().add_root(Node::new("triangle")).unwrap();
    frame.draws.push(
        Draw::new(
            node,
            mesh.clone(),
            Arc::new(Material {
                base_color: [1., 0., 0., factor],
                alpha_cutoff: Some(cutoff),
                unlit: true,
                double_sided: true,
                texture,
                ..Default::default()
            }),
            Mat4::IDENTITY,
        )
        .unwrap(),
    );
    let mut fb = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    fb.render(&frame).unwrap();
    fb
}

fn covered(fb: &SoftwareFramebuffer) -> usize {
    fb.depth().iter().filter(|&&d| d < 1.).count()
}

fn perspective() -> Mat4 {
    Mat4::perspective_rh_zo(0.9, SIZE[0] as f32 / SIZE[1] as f32, 0.5, 10.).unwrap()
}

#[test]
fn constant_vertex_alpha_and_tint_pass_equality_not_next_up_in_any_projection() {
    let geometry = [
        (
            Mat4::IDENTITY,
            [[-0.7, -0.6, 0.2], [0.7, -0.6, 0.2], [0., 0.7, 0.2]],
        ),
        (
            perspective(),
            [[-0.7, -0.6, -2.], [0.7, -0.6, -2.], [0., 0.7, -2.]],
        ),
        (
            perspective(),
            [[-0.7, -0.6, -2.], [0.7, -0.6, -1.], [0., 0.7, -1.5]],
        ),
        // Near-plane crossing, and then a side-plane crossing.
        (
            perspective(),
            [[-0.7, -0.6, -2.], [0.7, -0.6, -2.], [0., 0.7, -0.2]],
        ),
        (
            perspective(),
            [[-2., -0.6, -2.], [1.9, -0.6, -2.], [0., 0.7, -1.5]],
        ),
    ];
    for (projection, positions) in geometry {
        for constant in [1.0_f32, 0.5, 128. / 255.] {
            // No COLOR_0, authored constant vertex alpha, and a fractional
            // tint all have the same mathematically constant effective alpha.
            for (vertex, factor) in [(None, constant), (Some([constant; 3]), 1.)] {
                let mesh = triangle(positions, vertex);
                let lower = render(&mesh, projection, constant / 2., factor, None);
                let equal = render(&mesh, projection, constant, factor, None);
                let strictly_above = render(&mesh, projection, constant.next_up(), factor, None);
                assert!(covered(&lower) > 100);
                assert!(
                    lower == equal,
                    "constant {constant:?}, vertex {vertex:?}, positions {positions:?}, lower {}, equal {}",
                    covered(&lower),
                    covered(&equal),
                );
                assert_eq!(covered(&strictly_above), 0, "not an epsilon comparison");
            }
        }
    }
}

fn image(alphas: [u8; 4]) -> Texture {
    Texture::new(
        2,
        2,
        alphas
            .into_iter()
            .flat_map(|a| [255, 255, 255, a])
            .collect(),
    )
    .unwrap()
}

#[test]
fn bilinear_sampling_preserves_constant_contributing_alpha_in_any_wrap_or_color_space() {
    for alpha in [0_u8, 1, 127, 128, 254, 255] {
        for space in [ColorSpace::Srgb, ColorSpace::Linear] {
            for mode in [
                AddressMode::Repeat,
                AddressMode::MirrorRepeat,
                AddressMode::ClampToEdge,
            ] {
                let texture = image([alpha; 4])
                    .with_color_space(space)
                    .with_address_modes(mode, mode);
                for y in -15..=19 {
                    for x in -17..=23 {
                        let uv = [x as f32 / 31., y as f32 / 29.];
                        assert_eq!(
                            texture.sample(uv)[3],
                            f32::from(alpha) / 255.,
                            "alpha {alpha}, mode {mode:?}, space {space:?}, uv {uv:?}",
                        );
                    }
                }
            }
        }
    }
    // A zero-weight tap with a different alpha does not change the sample.
    let mixed = image([128, 128, 0, 255])
        .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge);
    assert_eq!(mixed.sample([0.63, 0.25])[3], 128. / 255.);

    // When the contributing alphas differ, preserve the existing bilinear
    // operation (including its exact f32 summation order).
    let alphas = [0_u8, 128, 254, 255];
    let mixed =
        image(alphas).with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge);
    for uv in [[0.32_f32, 0.61_f32], [0.69, 0.37], [0.5, 0.5]] {
        let [fx, fy] = uv.map(|x| x * 2. - 0.5);
        let mut previous = 0.;
        for (dx, wx) in [(0, 1. - fx), (1, fx)] {
            for (dy, wy) in [(0, 1. - fy), (1, fy)] {
                previous += wx * wy * (f32::from(alphas[dy * 2 + dx]) / 255.);
            }
        }
        assert_eq!(mixed.sample(uv)[3], previous);
    }
}

#[test]
fn constant_texture_mask_is_pixel_exact_including_fractional_and_near_opaque_texels() {
    let mesh = triangle([[-0.7, -0.6, -2.], [0.7, -0.6, -2.], [0., 0.7, -0.2]], None);
    let projection = perspective();
    for alpha in [128_u8, 254, 255] {
        let exact = f32::from(alpha) / 255.;
        let texture = Arc::new(image([alpha; 4]));
        let lower = render(&mesh, projection, exact / 2., 1., Some(texture.clone()));
        let equal = render(&mesh, projection, exact, 1., Some(texture.clone()));
        let above = render(&mesh, projection, exact.next_up(), 1., Some(texture));
        assert!(covered(&lower) > 100);
        assert!(
            lower == equal,
            "texture {alpha}: lower {}, equal {}",
            covered(&lower),
            covered(&equal)
        );
        assert_eq!(covered(&above), 0);
    }
    let near_opaque = Arc::new(image([254; 4]));
    assert_eq!(
        covered(&render(&mesh, projection, 1., 1., Some(near_opaque))),
        0
    );
}

#[test]
fn true_alpha_gradient_still_produces_cutouts() {
    let positions = [[-0.7, -0.6, -2.], [0.7, -0.6, -1.], [0., 0.7, -1.5]];
    let mesh = triangle(positions, Some([0., 1., 0.5]));
    // Measured in this same perspective camera, 192×144, before this change.
    for (cutoff, expected) in [(0., 9674), (0.25, 9066), (0.5, 6307), (0.75, 1975), (1., 0)] {
        assert_eq!(
            covered(&render(&mesh, perspective(), cutoff, 1., None)),
            expected
        );
    }
}
