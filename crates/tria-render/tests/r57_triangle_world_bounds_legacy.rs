//! R57 positive legacy controls: stored-vertex and caster bounds are
//! intentionally conservative; prepared pose picking is already correct.
use std::sync::Arc;

use tria_geometry::{MeshData, MorphTarget, Ray, Vertex};
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{Draw, Frame, Material, NodeShadows, SkinPalette};
use tria_scene::{Node, Scene};

fn vertex(position: Vec3) -> Vertex {
    Vertex {
        position,
        normal: Vec3::Z,
        uv: [0.; 2],
    }
}

#[test]
fn legacy_rotated_local_box_and_unused_vertices_are_conservative() {
    let points = [Vec3::ZERO, Vec3::new(2., 0., 0.), Vec3::Y];
    let mesh = MeshData::from_vertices(points.map(vertex).to_vec(), vec![0, 1, 2]).unwrap();
    let q = Quat::from_axis_angle(Vec3::Z, std::f32::consts::FRAC_PI_4).unwrap();
    let model = Mat4::from_quat(q).unwrap();
    let c = 1.0_f64 / 2.0_f64.sqrt();
    let old = mesh.bounds().unwrap().transformed(model).unwrap();
    assert!((f64::from(old.max().y) - 3. * c).abs() < 1e-6);
    let independent_triangle_max_y = 2. * c;
    assert!(f64::from(old.max().y) - independent_triangle_max_y > 0.7);
    let mesh_with_unused = MeshData::from_vertices(
        points
            .into_iter()
            .chain([Vec3::ONE * 100.])
            .map(vertex)
            .collect(),
        vec![0, 1, 2],
    )
    .unwrap();
    assert_eq!(mesh_with_unused.bounds().unwrap().max(), Vec3::ONE * 100.);
    let mut scene = Scene::new();
    let selected = scene.add_root(Node::new("selected")).unwrap();
    let caster = scene.add_root(Node::new("unrelated caster")).unwrap();
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    let m = Arc::new(Material::default());
    frame.draws.push(
        Draw::new(selected, Arc::new(mesh_with_unused), m.clone(), model)
            .unwrap()
            .with_selected(true)
            .with_shadows(NodeShadows {
                cast: false,
                receive: true,
            }),
    );
    frame.draws.push(
        Draw::new(
            caster,
            Arc::new(mesh),
            m,
            Mat4::from_translation(Vec3::X * 10.),
        )
        .unwrap(),
    );
    assert_eq!(frame.shadow_bounds().unwrap().min().x, 10.);
    let ray = Ray::new(Vec3::new(0., 0.25, 1.), -Vec3::Z).unwrap();
    let hit = frame.pick(ray).unwrap();
    assert_eq!(hit.node, selected);
    assert_eq!(frame.picker().unwrap().pick(ray), Some(hit));
    println!(
        "R57_LEGACY_BOX old_y={:.6} triangle_y={:.6} unused_max=100 caster_min_x=10 pose_pick=true",
        old.max().y,
        independent_triangle_max_y
    );
}

#[test]
fn legacy_cpu_pose_pick_matches_independent_morph_then_skin_geometry() {
    let mesh = MeshData::from_vertices(
        [Vec3::ZERO, Vec3::X * 0.25, Vec3::Y * 0.25]
            .map(vertex)
            .to_vec(),
        vec![0, 1, 2],
    )
    .unwrap()
    .with_morph_targets(vec![MorphTarget {
        position_deltas: vec![[0.25, 0., 0.]; 3],
        ..Default::default()
    }])
    .unwrap()
    .with_skinning(vec![[0; 4]; 3], vec![[1., 0., 0., 0.]; 3])
    .unwrap();
    let node = Scene::new().add_root(Node::new("posed")).unwrap();
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    frame
        .skin_palettes
        .push(SkinPalette::new(vec![Mat4::from_scale(Vec3::new(
            2., 1., 1.,
        ))]));
    frame.draws.push(
        Draw::new(
            node,
            Arc::new(mesh),
            Arc::new(Material::default()),
            Mat4::IDENTITY,
        )
        .unwrap()
        .with_skin(0)
        .with_morph_weights(vec![1.]),
    );
    let inside = Ray::new(Vec3::new(0.625, 0.0625, 1.), -Vec3::Z).unwrap();
    let rest = Ray::new(Vec3::new(0.0625, 0.0625, 1.), -Vec3::Z).unwrap();
    assert_eq!(
        frame.pick(inside).unwrap().position,
        Vec3::new(0.625, 0.0625, 0.)
    );
    assert_eq!(frame.picker().unwrap().pick(inside), frame.pick(inside));
    assert!(frame.pick(rest).is_none());
    println!("R57_LEGACY_POSE morph_then_skin_inside=0.625 rest_miss=true prepared_exact=true");
}
