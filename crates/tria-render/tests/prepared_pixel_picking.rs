//! Conformance and memory-bound regressions for the reusable pixel index.
use std::sync::Arc;
use tria_camera::PerspectiveCamera;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, FrameError, Material, PickPrimitive, PixelPick};
use tria_scene::{Node, Scene};

fn v(x: f32, y: f32, z: f32) -> Vertex {
    Vertex {
        position: Vec3::new(x, y, z),
        normal: Vec3::Z,
        uv: [x, y],
    }
}

fn append(frame: &mut Frame, scene: &mut Scene, mesh: MeshData, material: Material, model: Mat4) {
    frame.draws.push(
        Draw::new(
            scene.add_root(Node::new("triangle")).unwrap(),
            Arc::new(mesh),
            Arc::new(material),
            model,
        )
        .unwrap(),
    );
}

fn eq_bits(a: Option<PixelPick>, b: Option<PixelPick>, p: [u32; 2]) {
    assert_eq!(a, b, "pixel {p:?}");
    if let (Some(a), Some(b)) = (a, b) {
        let values = |h: PixelPick| {
            [
                h.depth,
                h.position.x,
                h.position.y,
                h.position.z,
                h.uv[0],
                h.uv[1],
            ]
            .map(f32::to_bits)
        };
        assert_eq!(values(a), values(b), "pixel bits {p:?}");
    }
}

#[test]
fn large_triangle_fallback_cannot_change_draw_or_primitive_tie_order() {
    let size = [320, 256];
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z);
    let mut scene = Scene::new();
    // Far larger than the viewport, clipped into a fan of full-screen
    // triangles. A local triangle in the query tile ties with the earlier
    // large primitive. The cell candidates are intentionally visited first.
    let big = [v(-5., -4., 0.5), v(5., -4., 0.5), v(0., 5., 0.5)];
    let local = [v(-0.12, -0.12, 0.5), v(0.12, -0.12, 0.5), v(0., 0.12, 0.5)];
    append(
        &mut f,
        &mut scene,
        MeshData::from_vertices(
            big.into_iter().chain(local).collect(),
            vec![0, 1, 2, 3, 4, 5],
        )
        .unwrap(),
        Material::default(),
        Mat4::IDENTITY,
    );
    append(
        &mut f,
        &mut scene,
        MeshData::from_vertices(local.to_vec(), vec![0, 1, 2]).unwrap(),
        Material::default(),
        Mat4::IDENTITY,
    );
    let p = [160, 128];
    let hits = f.pixel_picker(size).unwrap();
    assert!(hits.fallback_triangle_count() > 0);
    assert!(hits.fallback_triangle_count() < hits.triangle_count());
    assert!(hits.index_reference_count() <= 16 * hits.triangle_count());
    let hit = hits.pick_pixel(p).unwrap().unwrap();
    assert_eq!(hit.draw, 0);
    assert_eq!(hit.primitive, PickPrimitive::Triangle(0));
    eq_bits(Some(hit), f.pick_pixel(p, size).unwrap(), p);
    // Every tile boundary, viewport corner, and several overlapping pixels.
    for y in (0..size[1]).step_by(15) {
        for x in (0..size[0]).step_by(15) {
            eq_bits(
                hits.pick_pixel([x, y]).unwrap(),
                f.pick_pixel([x, y], size).unwrap(),
                [x, y],
            );
        }
    }
    drop(hits);
    f.draws.reverse();
    let hits = f.pixel_picker(size).unwrap();
    let hit = hits.pick_pixel(p).unwrap().unwrap();
    assert_eq!(hit.draw, 0);
    assert_eq!(hit.primitive, PickPrimitive::Triangle(0));
    eq_bits(Some(hit), f.pick_pixel(p, size).unwrap(), p);
}

#[test]
fn clipped_perspective_triangles_and_unjittered_projection_remain_identical() {
    let size = [79, 65];
    let eye = Vec3::Z * 5.;
    let c = PerspectiveCamera::new(eye, Vec3::ZERO, Vec3::Y, 0.9, 79. / 65., 1., 10.).unwrap();
    let mut f = Frame::new_with_camera(
        c.view_matrix().unwrap(),
        c.projection_matrix().unwrap(),
        eye,
    );
    let mut scene = Scene::new();
    // Includes a vertex behind the eye, a vertex behind the near plane,
    // frustum-side clipping, reversed winding, mirrored and masked draws.
    let mesh = MeshData::from_vertices(
        vec![
            v(-0.4, 0.2, 5.4),
            v(-3., -2., 1.),
            v(1., 0.5, 2.),
            v(-0.7, -0.5, 4.6),
            v(3., -0.4, 0.),
            v(0.1, 2., 1.),
        ],
        vec![0, 1, 2, 3, 5, 4],
    )
    .unwrap();
    for (m, x, double) in [(1., 0., true), (-1., 0.3, false), (1., -0.2, false)] {
        let model =
            Mat4::from_translation(Vec3::X * x).mul_mat4(Mat4::from_scale(Vec3::new(m, 1., 1.)));
        append(
            &mut f,
            &mut scene,
            mesh.clone(),
            Material {
                double_sided: double,
                ..Default::default()
            },
            model,
        );
    }
    f.draws[2].layer_mask = 0;
    let mut before = Vec::new();
    {
        let prepared = f.pixel_picker(size).unwrap();
        for y in 0..size[1] {
            for x in 0..size[0] {
                let p = [x, y];
                let hit = prepared.pick_pixel(p).unwrap();
                eq_bits(hit, f.pick_pixel(p, size).unwrap(), p);
                before.push(hit);
            }
        }
    }
    assert!(before.iter().any(Option::is_some));
    assert!(before.iter().any(Option::is_none));
    f.apply_subpixel_jitter([0.002, -0.003]).unwrap();
    let prepared = f.pixel_picker(size).unwrap();
    for y in 0..size[1] {
        for x in 0..size[0] {
            let p = [x, y];
            eq_bits(
                prepared.pick_pixel(p).unwrap(),
                before[(y * size[0] + x) as usize],
                p,
            );
        }
    }
}

#[test]
fn empty_extreme_viewport_and_new_snapshot_are_validated() {
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z);
    let size = [1, 16_777_216];
    let prepared = f.pixel_picker(size).unwrap();
    assert_eq!(prepared.size(), size);
    assert_eq!(prepared.triangle_count(), 0);
    assert_eq!(prepared.index_reference_count(), 0);
    assert_eq!(prepared.fallback_triangle_count(), 0);
    for p in [
        [0, 0],
        [0, size[1] - 1],
        [0, size[1]],
        [1, 0],
        [u32::MAX, u32::MAX],
    ] {
        assert_eq!(prepared.pick_pixel(p).unwrap(), None);
    }
    drop(prepared);
    let mut scene = Scene::new();
    append(
        &mut f,
        &mut scene,
        MeshData::plane(2., 2.).unwrap(),
        Material::default(),
        Mat4::from_translation(Vec3::Z * 0.5),
    );
    // The adaptive grid remains bounded even with a real very tall primitive.
    let prepared = f.pixel_picker(size).unwrap();
    assert!(prepared.fallback_triangle_count() > 0);
    assert!(prepared.index_reference_count() <= 16 * prepared.triangle_count());
    for p in [
        [0, 0],
        [0, 1],
        [0, size[1] / 2],
        [0, size[1] - 1],
        [0, size[1]],
        [1, 0],
    ] {
        eq_bits(
            prepared.pick_pixel(p).unwrap(),
            f.pick_pixel(p, size).unwrap(),
            p,
        );
    }
    drop(prepared);
    f.draws.clear();
    let size = [65, 49];
    append(
        &mut f,
        &mut scene,
        MeshData::plane(0.5, 0.5).unwrap(),
        Material::default(),
        Mat4::from_translation(Vec3::Z * 0.5),
    );
    let p = [32, 24];
    assert!(
        f.pixel_picker(size)
            .unwrap()
            .pick_pixel(p)
            .unwrap()
            .is_some()
    );
    f.draws[0]
        .set_model(Mat4::from_translation(Vec3::new(0.8, 0., 0.5)))
        .unwrap();
    let rebuilt = f.pixel_picker(size).unwrap();
    assert_eq!(rebuilt.pick_pixel(p).unwrap(), None);
    let new = [58, 24];
    assert!(rebuilt.pick_pixel(new).unwrap().is_some());
    eq_bits(
        rebuilt.pick_pixel(new).unwrap(),
        f.pick_pixel(new, size).unwrap(),
        new,
    );
    drop(rebuilt);
    f.view_projection = Mat4::from_scale(Vec3::ZERO);
    assert_eq!(f.pixel_picker(size).unwrap_err(), FrameError::InvalidCamera);
}
