//! Normals at the rim of round shapes and on back faces.
use tria_camera::PerspectiveCamera;
use tria_geometry::MeshData;
use tria_math::Vec3;
use tria_render::{Material, ShadingModel, SoftwareFramebuffer, Stage};
use tria_scene::Node;

const SIZE: usize = 200;

/// Camera-space normals of a mesh at the origin, `None` where nothing is.
fn normals(mesh: MeshData, eye: Vec3) -> Vec<Option<[f32; 3]>> {
    let mut stage = Stage::default();
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(Material {
        shading_model: ShadingModel::Normal,
        double_sided: true,
        ..Default::default()
    });
    let node = stage.scene.add_root(Node::new("shape")).unwrap();
    stage.attach(node, mesh, material).unwrap();
    let camera = PerspectiveCamera::new(eye, Vec3::ZERO, Vec3::Y, 0.8, 1.0, 0.1, 50.0).unwrap();
    let frame = stage
        .frame(camera.view_projection_matrix().unwrap(), eye)
        .unwrap();
    let mut image = SoftwareFramebuffer::new(SIZE as u32, SIZE as u32).unwrap();
    image.render(&frame).unwrap();
    let decode = |c: u8| f32::from(c) / 127.5 - 1.0;
    image
        .pixels()
        .iter()
        .zip(image.depth())
        .map(|(c, depth)| (*depth < 1.0).then(|| [0, 1, 2].map(|k| decode(c[k]))))
        .collect()
}

#[test]
fn normals_at_the_rim_of_a_coarse_ball_point_outward() {
    let image = normals(MeshData::uv_sphere(1.0, 14, 8).unwrap(), Vec3::Z * 3.0);
    let mut rim = 0;
    for (i, normal) in image.iter().enumerate() {
        let Some([x, y, z]) = normal else { continue };
        if *z < 0.35 {
            let [right, up] = [i % SIZE, SIZE - 1 - i / SIZE].map(|v| v as f32 - SIZE as f32 / 2.0);
            assert!(x * right + y * up > 0.0, "pixel {i} has {normal:?}");
            rim += 1;
        }
    }
    assert!(rim > 50, "{rim} pixels at the rim");
}

#[test]
fn a_plane_faces_the_eye_from_both_sides() {
    for eye in [3.0, -3.0] {
        let image = normals(MeshData::plane(1.0, 1.0).unwrap(), Vec3::Z * eye);
        let [_, _, z] = image[SIZE * SIZE / 2 + SIZE / 2].unwrap();
        assert!(z > 0.95, "from {eye} the plane has {z}");
    }
}
