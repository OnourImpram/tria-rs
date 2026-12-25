//! Independent R4 counterexamples, also applicable as R5 acceptance tests.
use std::sync::Arc;
use tria_camera::PerspectiveCamera;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, Draw, Frame, Material, PointStyle, SizeUnit, SoftwareFramebuffer, Texture,
    TextureFilter,
};
use tria_scene::{Node, Scene};
fn add(f: &mut Frame, m: MeshData) {
    let node = Scene::new().add_root(Node::new("fixture")).unwrap();
    f.draws.push(
        Draw::new(
            node,
            Arc::new(m),
            Arc::new(Material {
                unlit: true,
                double_sided: true,
                ..Default::default()
            }),
            Mat4::IDENTITY,
        )
        .unwrap(),
    );
}
fn triangle(xy: [[f32; 2]; 3], z: f32) -> MeshData {
    MeshData::from_vertices(
        xy.map(|[x, y]| Vertex {
            position: Vec3::new(x, y, z),
            normal: Vec3::Z,
            uv: [0., 0.],
        })
        .to_vec(),
        vec![0, 1, 2],
    )
    .unwrap()
}
#[test]
fn far_plane_with_strict_less_must_remain_clear() {
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z);
    add(
        &mut f,
        triangle([[-0.92, -0.63], [0.85, -0.41], [0.13, 0.91]], 1.),
    );
    let mut image = SoftwareFramebuffer::new(53, 37).unwrap();
    image.render_with_workers(&f, 1).unwrap();
    assert!(image.depth().iter().all(|&d| d == 1.0));
    for y in 0..37 {
        for x in 0..53 {
            assert!(f.pick_pixel([x, y], [53, 37]).unwrap().is_none(), "{x},{y}");
        }
    }
    // The same silhouette inside the frustum must be covered, with exactly
    // constant depth. A second coplanar draw never wins a strict-LESS tie.
    f.draws.clear();
    let mesh = triangle([[-0.92, -0.63], [0.85, -0.41], [0.13, 0.91]], 0.5);
    add(&mut f, mesh.clone());
    add(&mut f, mesh);
    image.render_with_workers(&f, 1).unwrap();
    let mut covered = 0;
    for y in 0..37 {
        for x in 0..53 {
            let d = image.depth()[(y * 53 + x) as usize];
            if d < 1.0 {
                covered += 1;
                assert_eq!(d, 0.5);
                let hit = f.pick_pixel([x, y], [53, 37]).unwrap().unwrap();
                assert_eq!(hit.depth, d);
                assert_eq!(hit.draw, 0);
            }
        }
    }
    assert_eq!(covered, 613);
}
#[test]
fn negative_repeat_just_below_zero_selects_last_not_first() {
    let t = Texture::new(2, 1, vec![255, 0, 0, 255, 0, 255, 0, 255])
        .unwrap()
        .with_filter(TextureFilter::Nearest)
        .with_address_modes(AddressMode::Repeat, AddressMode::Repeat);
    for u in [-1e-3f32, -1e-8, -f32::EPSILON / 8., -f32::from_bits(1)] {
        assert_eq!(t.sample([u, 0.5]), [0., 1., 0., 1.], "u={u}");
    }
    for u in [0.0, 1e-8, f32::from_bits(1), 1.0, -1.0] {
        assert_eq!(t.sample([u, 0.5]), [1., 0., 0., 1.], "u={u}");
    }
    let mirrored = t
        .clone()
        .with_address_modes(AddressMode::MirrorRepeat, AddressMode::Repeat);
    let clamp = t.with_address_modes(AddressMode::ClampToEdge, AddressMode::Repeat);
    // Rounding just below a half-integer boundary used to make the mirror
    // coordinate 0.5 even when the correct texel was on its left.
    let left = f32::from_bits(0.5_f32.to_bits() - 1);
    for u in [left, -left] {
        assert_eq!(mirrored.sample([u, 0.5]), [1., 0., 0., 1.], "u={u}");
    }
    assert_eq!(mirrored.sample([1.0, 0.5]), [0., 1., 0., 1.]);
    assert_eq!(clamp.sample([-1e-8, 0.5]), [1., 0., 0., 1.]);
}
#[test]
fn picking_is_translation_equivariant_at_large_world_offsets() {
    let test = |dx: f32, flat: bool, combined: bool| {
        let eye = Vec3::new(dx, 0., 0.);
        let cam = PerspectiveCamera::new(eye, eye - Vec3::Z, Vec3::Y, 1., 1., 0.1, 2000.).unwrap();
        let mut f = if combined {
            Frame::new(cam.view_projection_matrix().unwrap(), eye)
        } else {
            Frame::new_with_camera(
                cam.view_matrix().unwrap(),
                cam.projection_matrix().unwrap(),
                eye,
            )
        };
        if flat {
            add(
                &mut f,
                MeshData::from_points(
                    vec![Vertex {
                        position: Vec3::new(dx, 0., -1000.),
                        normal: Vec3::Z,
                        uv: [0., 0.],
                    }],
                    vec![0],
                )
                .unwrap(),
            );
            let mut m = (*f.draws[0].material).clone();
            m.point = Some(PointStyle {
                size: [8.0, 8.0],
                units: SizeUnit::Pixels,
                ..Default::default()
            });
            f.draws[0].material = Arc::new(m);
        } else {
            add(
                &mut f,
                triangle(
                    [[dx - 1300., -1300.], [dx + 1300., -1300.], [dx, 1300.]],
                    -1000.,
                ),
            );
        }
        let [x, y] = [32, 32];
        let mut im = SoftwareFramebuffer::new(65, 65).unwrap();
        im.render_with_workers(&f, 1).unwrap();
        let hit = f.pick_pixel([x, y], [65, 65]).unwrap().unwrap();
        assert_eq!(hit.depth, im.depth()[(65 * y + x) as usize]);
        let ray = cam.ray_from_ndc(0., 0.).unwrap();
        let expected = ray.at((-1000. - ray.origin().z) / ray.direction().z);
        assert!(
            (hit.position - expected).length() < 0.01,
            "flat={flat} combined={combined} offset={dx}: center pick {:?}; analytic plane intersection {expected:?}",
            hit.position
        );
        hit.position - eye
    };
    for flat in [false, true] {
        for combined in [false, true] {
            let baseline = test(0., flat, combined);
            for dx in [-10000., 10000.] {
                let rel = test(dx, flat, combined);
                assert!(
                    (rel - baseline).length() < 0.01,
                    "flat={flat} combined={combined} offset={dx}: {rel:?} != {baseline:?}"
                );
            }
        }
    }
}
