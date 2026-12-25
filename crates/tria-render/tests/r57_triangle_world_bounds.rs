//! R57 exact selected indexed triangle envelope on immutable current CPU pose.
use std::sync::Arc;
use tria_camera::{CameraRig, PerspectiveCamera};
use tria_geometry::{Aabb, MeshData, MorphTarget, Ray, Vertex};
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{Draw, Frame, FrameError, Material, NodeShadows, SkinPalette, Stage};
use tria_scene::{Node, NodeId, Scene, Transform};

fn vertex(position: Vec3) -> Vertex {
    Vertex {
        position,
        normal: Vec3::Z,
        uv: [0.; 2],
    }
}
fn mesh(points: &[Vec3], indices: &[u32]) -> MeshData {
    MeshData::from_vertices(
        points.iter().copied().map(vertex).collect(),
        indices.to_vec(),
    )
    .unwrap()
}
fn box_of(min: Vec3, max: Vec3) -> Aabb {
    Aabb::new(min, max).unwrap()
}
fn assert_box(actual: Aabb, expected: Aabb) {
    for (a, e) in actual
        .min()
        .to_array()
        .into_iter()
        .chain(actual.max().to_array())
        .zip(
            expected
                .min()
                .to_array()
                .into_iter()
                .chain(expected.max().to_array()),
        )
    {
        assert!(
            (f64::from(a) - f64::from(e)).abs() < 2e-6,
            "actual {actual:?}, expected {expected:?}"
        );
    }
}
fn triangle() -> MeshData {
    mesh(&[Vec3::ZERO, Vec3::X * 0.25, Vec3::Y * 0.25], &[0, 1, 2])
}
fn make_draw(node: NodeId, mesh: MeshData, model: Mat4) -> Draw {
    Draw::new(node, Arc::new(mesh), Arc::new(Material::default()), model).unwrap()
}

#[test]
fn tight_rotated_indexed_triangle_excludes_box_corner_and_unreferenced_vertex() {
    let node = Scene::new().add_root(Node::new("same name")).unwrap();
    let q = Quat::from_axis_angle(Vec3::Z, std::f32::consts::FRAC_PI_4).unwrap();
    let model = Mat4::from_quat(q).unwrap();
    let verts = [Vec3::ZERO, Vec3::X * 2., Vec3::Y, Vec3::ONE * 100.];
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    frame.draws.push(
        make_draw(node, mesh(&verts, &[0, 1, 2, 2, 1, 0, 0, 1, 2]), model).with_selected(true),
    );
    let c = std::f64::consts::FRAC_1_SQRT_2 as f32;
    let expected = box_of(Vec3::new(-c, 0., 0.), Vec3::new(2. * c, 2. * c, 0.));
    let bounds = frame.triangle_world_bounds().unwrap().unwrap();
    assert_box(bounds, expected);
    assert_box(
        frame
            .triangle_world_bounds_filtered(|i, d| i == 0 && d.selected)
            .unwrap()
            .unwrap(),
        expected,
    );
    assert_eq!(
        frame.triangle_world_bounds_filtered(|_, _| false).unwrap(),
        None
    );
    assert_eq!(
        frame.draws[0].mesh.bounds().unwrap().max(),
        Vec3::ONE * 100.
    );
    assert_eq!(frame.draws[0].mesh.indices(), &[0, 1, 2, 2, 1, 0, 0, 1, 2]);
    let r = Ray::new(Vec3::new(0., 0.25, 1.), -Vec3::Z).unwrap();
    let pick = frame.pick(r).unwrap();
    assert!(bounds.contains(pick.position));
    assert_eq!(frame.picker().unwrap().pick(r), Some(pick));
    println!(
        "R57_INDEXED_ROTATED min_x={:.6} max_y={:.6} unused_excluded=true index_order=true pick_inside=true",
        bounds.min().x,
        bounds.max().y
    );
}

#[test]
fn distinct_shared_morph_then_skin_and_tiny_weight_poses_are_exact() {
    let mut scene = Scene::new();
    let ids = [0, 1, 2, 3].map(|_| scene.add_root(Node::new("instance")).unwrap());
    let source = Arc::new(
        mesh(
            &[Vec3::ZERO, Vec3::X * 0.25, Vec3::Y * 0.25, Vec3::ONE * 16.],
            &[0, 1, 2],
        )
        .with_morph_targets(vec![
            MorphTarget {
                position_deltas: vec![[0.25, 0., 0.]; 4],
                ..Default::default()
            },
            MorphTarget {
                position_deltas: vec![[1024., 0., 0.]; 4],
                ..Default::default()
            },
        ])
        .unwrap()
        .with_skinning(vec![[0; 4]; 4], vec![[1., 0., 0., 0.]; 4])
        .unwrap(),
    );
    let material = Arc::new(Material::default());
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    frame.skin_palettes.push(SkinPalette::new(vec![
        Mat4::from_translation(Vec3::Y * 0.5).mul_mat4(Mat4::from_scale(Vec3::new(2., 1., 1.))),
    ]));
    frame
        .skin_palettes
        .push(SkinPalette::new(vec![Mat4::from_translation(Vec3::new(
            -1., -0.5, 0.,
        ))]));
    let models = [
        Mat4::IDENTITY,
        Mat4::from_translation(Vec3::new(3., 0., 0.25))
            .mul_mat4(Mat4::from_scale(Vec3::new(-1., 1., 1.))),
        Mat4::from_translation(Vec3::X * 5.),
        Mat4::from_translation(Vec3::X * 8.),
    ];
    let poses = [
        (None, vec![0., 0.]),
        (Some(0), vec![1., 0.]),
        (Some(1), vec![-1., 0.]),
        (None, vec![0., 1. / 1024.]),
    ];
    for i in 0..4 {
        let mut d = Draw::new(ids[i], source.clone(), material.clone(), models[i]).unwrap();
        d.skin_index = poses[i].0;
        d.morph_weights = poses[i].1.clone();
        frame.draws.push(d);
    }
    // Independent dyadic extrema: morph then skin then signed/translated model.
    let expected = [
        box_of(Vec3::ZERO, Vec3::new(0.25, 0.25, 0.)),
        box_of(Vec3::new(2., 0.5, 0.25), Vec3::new(2.5, 0.75, 0.25)),
        box_of(Vec3::new(3.75, -0.5, 0.), Vec3::new(4., -0.25, 0.)),
        box_of(Vec3::new(9., 0., 0.), Vec3::new(9.25, 0.25, 0.)),
    ];
    for (i, wanted) in expected.into_iter().enumerate() {
        assert_eq!(
            frame
                .triangle_world_bounds_filtered(|index, d| index == i && d.node == ids[i])
                .unwrap(),
            Some(wanted)
        );
    }
    let union = expected.into_iter().reduce(Aabb::union).unwrap();
    assert_eq!(frame.triangle_world_bounds().unwrap(), Some(union));
    let snapshot = frame.clone();
    frame.draws[1].morph_weights = vec![0.];
    let changed = box_of(Vec3::new(2.5, 0.5, 0.25), Vec3::new(3., 0.75, 0.25));
    assert_eq!(
        frame.triangle_world_bounds_filtered(|i, _| i == 1).unwrap(),
        Some(changed)
    );
    assert_eq!(
        snapshot
            .triangle_world_bounds_filtered(|i, _| i == 1)
            .unwrap(),
        Some(expected[1])
    );
    let r = Ray::new(Vec3::new(2.375, 0.5625, 1.), -Vec3::Z).unwrap();
    let hit = snapshot.pick_filtered(r, |i, _| i == 1).unwrap();
    assert_eq!(
        snapshot.picker().unwrap().pick_filtered(r, |i, _| i == 1),
        Some(hit)
    );
    assert!(expected[1].contains(hit.position));
    println!(
        "R57_POSED_SHARED instances=4 dyadic_extrema=exact changed_snapshot_isolated=true scaled_morph_pre_skin=true tiny_weight=true prepared_pick_inside=true"
    );
}

fn node_at(t: Vec3) -> Node {
    let mut n = Node::new("duplicate name");
    *n.transform_mut() = Transform::new(t, Quat::IDENTITY, Vec3::ONE);
    n
}
#[test]
fn stage_selection_visibility_culling_and_camera_focus_follow_retained_snapshot() {
    let mut stage = Stage::default();
    let root = stage
        .scene
        .add_root(node_at(Vec3::new(0.125, 0., 0.25)))
        .unwrap();
    let child = stage
        .scene
        .add_child(root, node_at(Vec3::new(0.125, 0.125, 0.)))
        .unwrap();
    let off = stage.scene.add_child(root, node_at(Vec3::X * 12.)).unwrap();
    let hidden = stage.scene.add_child(root, node_at(Vec3::X * 20.)).unwrap();
    let hidden_child = stage.scene.add_child(hidden, node_at(Vec3::X)).unwrap();
    stage.scene.node_mut(hidden).unwrap().set_visible(false);
    let inactive = stage.scene.add_child(root, node_at(Vec3::X * 30.)).unwrap();
    let other = stage.scene.add_root(node_at(Vec3::X * -8.)).unwrap();
    let mesh_id = stage.meshes.insert(triangle());
    let second = stage.meshes.insert(mesh(
        &[Vec3::Y * 0.5, Vec3::new(0.25, 0.5, 0.), Vec3::Y * 0.75],
        &[0, 1, 2],
    ));
    let transparent = stage.materials.insert(Material {
        base_color: [1., 1., 1., 0.],
        blend: true,
        ..Default::default()
    });
    let opaque = stage.materials.insert(Material::default());
    for id in [child, off, hidden_child, inactive, other] {
        stage
            .attach(id, mesh_id, if id == child { transparent } else { opaque })
            .unwrap();
        stage
            .set_node_shadows(
                id,
                NodeShadows {
                    cast: false,
                    receive: true,
                },
            )
            .unwrap();
    }
    stage.attach(child, second, transparent).unwrap();
    stage.set_node_layer_mask(inactive, 2);
    stage.layer_mask = 1;
    stage.set_node_selected(root, true).unwrap();
    let all = stage.extract(Mat4::IDENTITY, Vec3::Z, false).unwrap();
    assert_eq!(all.draws.len(), 4);
    assert_eq!(all.draws.iter().filter(|d| d.selected).count(), 3);
    let b = all
        .triangle_world_bounds_filtered(|_, d| d.selected)
        .unwrap()
        .unwrap();
    let wanted = box_of(Vec3::new(0.25, 0., 0.25), Vec3::new(12.375, 0.875, 0.25));
    assert_eq!(b, wanted);
    assert_eq!(all.triangle_world_bounds().unwrap().unwrap().min().x, -8.);
    let culled = stage.extract(Mat4::IDENTITY, Vec3::Z, true).unwrap();
    assert_eq!(culled.draws.len(), 2);
    assert!(culled.draws.iter().all(|d| d.selected && d.node == child));
    let cb = culled
        .triangle_world_bounds_filtered(|_, d| d.selected)
        .unwrap()
        .unwrap();
    assert_eq!(
        cb,
        box_of(Vec3::new(0.25, 0.125, 0.25), Vec3::new(0.5, 0.875, 0.25))
    );
    let vp =
        PerspectiveCamera::new(Vec3::Z * 5., Vec3::ZERO, Vec3::Y, 1., 16. / 9., 0.1, 100.).unwrap();
    let mut rig = CameraRig::new(vp);
    rig.frame_aabb(b, Vec3::new(1., 0.5, 2.), 1.25).unwrap();
    let vp = rig.camera.view_projection_matrix().unwrap();
    for x in [b.min().x, b.max().x] {
        for y in [b.min().y, b.max().y] {
            for z in [b.min().z, b.max().z] {
                let [cx, cy, cz, cw] = vp.transform_vec4([x, y, z, 1.]);
                assert!(cw > 0. && cx.abs() < cw && cy.abs() < cw && cz >= 0. && cz <= cw);
            }
        }
    }
    *stage.scene.node_mut(child).unwrap().transform_mut() = Transform::IDENTITY;
    stage.set_node_selected(root, false).unwrap();
    assert_eq!(
        stage
            .extract(Mat4::IDENTITY, Vec3::Z, false)
            .unwrap()
            .triangle_world_bounds_filtered(|_, d| d.selected)
            .unwrap(),
        None
    );
    assert_eq!(
        all.triangle_world_bounds_filtered(|_, d| d.selected)
            .unwrap(),
        Some(b)
    );
    println!(
        "R57_STAGE_SELECTION retained_all=4 selected=3 culled=2 camera_corners=8 old_snapshot_exact=true inherited_hidden_and_inactive_excluded=true"
    );
}

#[test]
fn nontriangle_inactive_empty_and_shadow_only_draws_are_not_measured() {
    let node = Scene::new().add_root(Node::new("one")).unwrap();
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    frame.layer_mask = 1;
    let far = Mat4::from_translation(Vec3::ONE * 100.);
    frame
        .draws
        .push(make_draw(node, triangle(), far).with_layer_mask(2));
    frame.draws.push(make_draw(
        node,
        MeshData::from_lines([vertex(Vec3::ZERO), vertex(Vec3::ONE)].to_vec(), vec![0, 1]).unwrap(),
        far,
    ));
    frame.draws.push(make_draw(
        node,
        MeshData::from_points(vec![vertex(Vec3::ZERO)], vec![0]).unwrap(),
        far,
    ));
    frame
        .draws
        .push(make_draw(node, mesh(&[Vec3::ONE], &[]), far));
    frame.shadow_casters.push(make_draw(node, triangle(), far));
    frame.caster_bounds = Some(box_of(Vec3::ONE * -100., Vec3::ONE * 100.));
    assert_eq!(frame.triangle_world_bounds().unwrap(), None);
    let origin = Vec3::new(0.25, 0.5, 0.75);
    frame
        .draws
        .push(make_draw(node, mesh(&[origin], &[0, 0, 0]), Mat4::IDENTITY));
    let bounds = box_of(origin, origin);
    assert_eq!(frame.triangle_world_bounds().unwrap(), Some(bounds));
    assert_eq!(
        frame.triangle_world_bounds_filtered(|i, _| i == 4).unwrap(),
        Some(bounds)
    );
    assert_eq!(
        frame.triangle_world_bounds_filtered(|i, _| i < 4).unwrap(),
        None
    );
    println!(
        "R57_TRIANGLE_SCOPE nontriangle=2 empty=1 inactive=1 shadow_only=1 caster_bounds=1 degenerate_point=true original_index=4"
    );
}

#[test]
fn validation_and_referenced_position_overflow_are_explicit_not_partial() {
    let mut scene = Scene::new();
    let ids = [0, 1, 2, 3].map(|_| scene.add_root(Node::new("overflow")).unwrap());
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    frame
        .draws
        .push(make_draw(ids[0], triangle(), Mat4::IDENTITY));
    let safe = box_of(Vec3::ZERO, Vec3::new(0.25, 0.25, 0.));
    let over = mesh(&[Vec3::ZERO, Vec3::X * 0.25, Vec3::Y * 0.25], &[0, 1, 2])
        .with_morph_targets(vec![MorphTarget {
            position_deltas: vec![[f32::MAX, 0., 0.]; 3],
            ..Default::default()
        }])
        .unwrap();
    frame
        .draws
        .push(make_draw(ids[1], over, Mat4::IDENTITY).with_morph_weights(vec![2.]));
    assert!(frame.validate().is_ok());
    assert!(matches!(
        frame.triangle_world_bounds(),
        Err(FrameError::InvalidBatch)
    ));
    assert_eq!(
        frame.triangle_world_bounds_filtered(|i, _| i == 0).unwrap(),
        Some(safe)
    );
    let world_over = mesh(&[Vec3::X * f32::MAX, Vec3::Y, Vec3::Z], &[0, 1, 2]);
    frame.draws.push(make_draw(
        ids[2],
        world_over,
        Mat4::from_scale(Vec3::new(2., 1., 1.)),
    ));
    assert!(frame.validate().is_ok());
    assert!(
        matches!(frame.triangle_world_bounds_filtered(|i,_|i!=1),Err(FrameError::Transform(n)) if n==ids[2])
    );
    assert_eq!(
        frame.triangle_world_bounds_filtered(|i, _| i == 0).unwrap(),
        Some(safe)
    );
    // Deforming an unused vertex can overflow without affecting any indexed geometry.
    let unused = mesh(
        &[Vec3::ZERO, Vec3::X * 0.25, Vec3::Y * 0.25, Vec3::ONE],
        &[0, 1, 2],
    )
    .with_morph_targets(vec![MorphTarget {
        position_deltas: vec![[0.; 3], [0.; 3], [0.; 3], [f32::MAX, 0., 0.]],
        ..Default::default()
    }])
    .unwrap();
    frame
        .draws
        .push(make_draw(ids[3], unused, Mat4::IDENTITY).with_morph_weights(vec![2.]));
    assert_eq!(
        frame.triangle_world_bounds_filtered(|i, _| i == 3).unwrap(),
        Some(safe)
    );
    frame.draws[1].skin_index = Some(123);
    assert!(matches!(frame.validate(),Err(FrameError::StaleResource(n)) if n==ids[1]));
    assert!(
        matches!(frame.triangle_world_bounds_filtered(|i,_|i==0),Err(FrameError::StaleResource(n)) if n==ids[1])
    );
    println!(
        "R57_VALIDATION morph_overflow=typed world_overflow=typed excluded_overflow=skipped unused_overflow=ignored stale_whole_frame=typed no_partial=true"
    );
}
