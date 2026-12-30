//! Shared authored static workload used by public fixtures and the private
//! old ScreenMesh observation. No new renderer API is used.
use super::render_api::{Draw, Frame, Material, NodeShadows, ShadingModel, ToneMapMode};
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_scene::{Node, Scene};

pub const SIZE: u32 = 64;
pub const GRID_VERTICES: usize = 65 * 65;
pub const GRID_TRIANGLES: usize = 64 * 64 * 2;

pub fn camera(perspective: bool) -> Frame {
    let eye = Vec3::Z * 4.;
    let projection = if perspective {
        let mut p = Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1., 2., 6.).unwrap();
        // Exact represented focal lengths, independent of transcendental rounding.
        p.elements[0] = 1.;
        p.elements[5] = 1.;
        p
    } else {
        Mat4::orthographic_rh_zo(-1., 1., -1., 1., 2., 6.).unwrap()
    };
    let mut f = Frame::new_with_camera(Mat4::from_translation(-eye), projection, eye);
    f.clear = [0., 0., 0., 1.];
    f.ambient = [0.; 3];
    f.sun.color = [0.; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.environment = None;
    f.csm = None;
    f.layer_mask = 1;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = 0.;
    f
}
pub fn vertex(position: Vec3) -> Vertex {
    Vertex {
        position,
        normal: Vec3::Z,
        uv: [0.; 2],
    }
}
pub fn grid() -> MeshData {
    let verts = (0..=64)
        .flat_map(|y| {
            (0..=64).map(move |x| {
                let u = if x == 0 || x == 64 {
                    x as f32
                } else {
                    x as f32 + 0.25
                };
                let v = if y == 0 || y == 64 {
                    y as f32
                } else {
                    y as f32 + 0.375
                };
                vertex(Vec3::new(u / 64. - 0.5, v / 64. - 0.5, 0.))
            })
        })
        .collect();
    let mut indices = Vec::with_capacity(GRID_TRIANGLES * 3);
    for y in 0..64_u32 {
        for x in 0..64_u32 {
            let i = y * 65 + x;
            indices.extend([i, i + 1, i + 66, i, i + 66, i + 65]);
        }
    }
    let m = MeshData::from_vertices(verts, indices).unwrap();
    assert_eq!(m.vertices().len(), GRID_VERTICES);
    assert_eq!(m.triangle_count(), GRID_TRIANGLES);
    m
}
pub fn material(rgb: [f32; 3]) -> Arc<Material> {
    Arc::new(Material {
        base_color: [rgb[0], rgb[1], rgb[2], 1.],
        shading_model: ShadingModel::Unlit,
        ..Default::default()
    })
}
pub fn draw(scene: &mut Scene, mesh: &Arc<MeshData>, mat: &Arc<Material>, model: Mat4) -> Draw {
    Draw::new(
        scene.add_root(Node::new("R98 original draw")).unwrap(),
        mesh.clone(),
        mat.clone(),
        model,
    )
    .unwrap()
    .with_shadows(NodeShadows {
        cast: false,
        receive: false,
    })
}
pub fn dense_frame(perspective: bool) -> Frame {
    let mut f = camera(perspective);
    let mut scene = Scene::new();
    let mesh = Arc::new(grid());
    let red = material([1., 0., 0.]);
    let blue = material([0., 0., 1.]);
    let scale = if perspective { 4. } else { 1. };
    let basis = Mat4::from_scale(Vec3::new(scale, scale, 1.));
    f.draws.push(draw(&mut scene, &mesh, &red, basis));
    let side = if perspective { 16. } else { 4. };
    let offsets = [
        Vec3::new(-side, 0., 0.),
        Vec3::new(side, 0., 0.),
        Vec3::new(0., -side, 0.),
        Vec3::new(0., side, 0.),
        Vec3::new(0., 0., 3.),
        Vec3::new(0., 0., -4.),
    ];
    for offset in offsets {
        for _ in 0..4 {
            f.draws.push(draw(
                &mut scene,
                &mesh,
                &blue,
                Mat4::from_translation(offset) * basis,
            ));
        }
    }
    // Later coplanar draw is a real tie-order witness, not a removed instance.
    f.draws.push(draw(&mut scene, &mesh, &blue, basis));
    // Layer- and fully-masked exclusions did not enter the old main batch.
    f.draws
        .push(draw(&mut scene, &mesh, &red, basis).with_layer_mask(0));
    let masked = Arc::new(Material {
        alpha_cutoff: Some(2.),
        ..(*red).clone()
    });
    f.draws.push(draw(&mut scene, &mesh, &masked, basis));
    f.validate().unwrap();
    assert_eq!(f.draws.len(), 28);
    assert!(f.draws.iter().all(|d| Arc::ptr_eq(&d.mesh, &mesh)));
    f
}
