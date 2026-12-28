use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget, Ray, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, NodeShadows, Pick, SkinPalette, Stage};
use tria_scene::{Node, Scene, Transform};

fn vertex(p: Vec3, d: [f32; 2]) -> Vertex {
    Vertex {
        position: p,
        normal: Vec3::Z,
        uv: d,
    }
}
fn triangle() -> Arc<MeshData> {
    Arc::new(
        MeshData::from_vertices(
            vec![
                vertex(Vec3::ZERO, [0., 0.]),
                vertex(Vec3::X * 0.5, [1., 0.]),
                vertex(Vec3::Y * 0.5, [0., 1.]),
            ],
            vec![0, 1, 2, 2, 1, 0],
        )
        .unwrap(),
    )
}
fn stacked_triangles() -> Arc<MeshData> {
    // The same draw contains two coincident nearest triangles and a distinct
    // deeper triangle. A list must not return either additional triangle.
    Arc::new(
        MeshData::from_vertices(
            vec![
                vertex(Vec3::ZERO, [0., 0.]),
                vertex(Vec3::X * 0.5, [1., 0.]),
                vertex(Vec3::Y * 0.5, [0., 1.]),
                vertex(Vec3::new(0., 0., -0.125), [0., 0.]),
                vertex(Vec3::new(0.5, 0., -0.125), [1., 0.]),
                vertex(Vec3::new(0., 0.5, -0.125), [0., 1.]),
            ],
            vec![0, 1, 2, 2, 1, 0, 3, 4, 5],
        )
        .unwrap(),
    )
}
fn ray(x: f32, y: f32, z: f32) -> Ray {
    Ray::new(Vec3::new(x, y, z), -Vec3::Z).unwrap()
}
fn expected(frame: &Frame, draw: usize, x: f32, y: f32, z: f32, t: f32, uv: [f32; 2]) -> Pick {
    Pick {
        node: frame.draws[draw].node,
        draw,
        triangle: 0,
        position: Vec3::new(x, y, z),
        distance: t,
        uv,
        instance: None,
    }
}
pub struct Fixture {
    pub frame: Frame,
    pub ray: Ray,
    pub expected: Vec<Pick>,
}
pub fn overlap(reverse: bool) -> Fixture {
    let mut scene = Scene::new();
    let far = scene.add_root(Node::new("same name")).unwrap();
    let tie = scene.add_root(Node::new("same name")).unwrap();
    let front = scene.add_root(Node::new("same name")).unwrap();
    let m = stacked_triangles();
    let solid = Arc::new(Material::default());
    let transparent = Arc::new(Material {
        base_color: [1., 1., 1., 0.],
        blend: true,
        ..Default::default()
    });
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    // Picker sees retained draws and does not impose its own layer mask.
    frame.layer_mask = 1;
    let mut roles = [
        (far, 0.25, 4, solid.clone()),
        (tie, 0.5, 2, solid.clone()),
        (front, 0.75, 1, transparent),
        (tie, 0.5, 2, solid.clone()),
    ];
    if reverse {
        roles.reverse();
    }
    for (node, z, layer, mat) in roles {
        frame.draws.push(
            Draw::new(node, m.clone(), mat, Mat4::from_translation(Vec3::Z * z))
                .unwrap()
                .with_layer_mask(layer),
        );
    }
    // Multiple BVH leaves with genuinely off-ray triangles.
    for i in 0..24 {
        let node = scene.add_root(Node::new("off ray")).unwrap();
        frame.draws.push(
            Draw::new(
                node,
                m.clone(),
                solid.clone(),
                Mat4::from_translation(Vec3::new(2. + i as f32, 2., 0.875)),
            )
            .unwrap(),
        );
    }
    let behind = scene.add_root(Node::new("behind")).unwrap();
    frame.draws.push(
        Draw::new(
            behind,
            m,
            solid.clone(),
            Mat4::from_translation(Vec3::Z * 1.25),
        )
        .unwrap(),
    );
    let point = vertex(Vec3::new(0.125, 0.125, 0.875), [0., 0.]);
    let line = Arc::new(
        MeshData::from_lines(
            vec![point, vertex(Vec3::new(0.25, 0.125, 0.875), [1., 0.])],
            vec![0, 1],
        )
        .unwrap(),
    );
    let points = Arc::new(MeshData::from_points(vec![point], vec![0]).unwrap());
    for m in [line, points] {
        let n = scene.add_root(Node::new("nontriangle")).unwrap();
        frame
            .draws
            .push(Draw::new(n, m, solid.clone(), Mat4::IDENTITY).unwrap());
    }
    let order = if reverse { [1, 0, 2, 3] } else { [2, 1, 3, 0] };
    let zs = [0.75, 0.5, 0.5, 0.25];
    let e = order
        .into_iter()
        .zip(zs)
        .map(|(i, z)| expected(&frame, i, 0.125, 0.125, z, 1. - z, [0.25, 0.25]))
        .collect();
    Fixture {
        frame,
        ray: ray(0.125, 0.125, 1.),
        expected: e,
    }
}
pub fn shared_pose() -> Fixture {
    let source = Arc::new(
        MeshData::from_vertices(
            vec![
                vertex(Vec3::ZERO, [0., 0.]),
                vertex(Vec3::X * 0.25, [1., 0.]),
                vertex(Vec3::Y * 0.25, [0., 1.]),
            ],
            vec![0, 1, 2, 2, 1, 0],
        )
        .unwrap()
        .with_skinning(vec![[0; 4]; 3], vec![[1., 0., 0., 0.]; 3])
        .unwrap()
        .with_morph_targets(vec![MorphTarget {
            position_deltas: vec![[0.25, 0., 0.]; 3],
            ..Default::default()
        }])
        .unwrap(),
    );
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    frame
        .skin_palettes
        .push(SkinPalette::new(vec![Mat4::from_scale(Vec3::new(
            2., 1., 1.,
        ))]));
    let mut scene = Scene::new();
    let material = Arc::new(Material::default());
    for (skin, w, x, z) in [
        (None, 0., 0.5, 0.25),
        (None, 1., 0.25, 0.5),
        (Some(0), 0., 0.5, 0.75),
        (Some(0), 1., 0., 0.5),
        (Some(0), 1., 0., 0.125),
        (None, 0., 0., 0.875),
    ] {
        let id = scene.add_root(Node::new("shared pose")).unwrap();
        let mut draw = Draw::new(
            id,
            source.clone(),
            material.clone(),
            Mat4::from_translation(Vec3::new(x, 0., z)),
        )
        .unwrap();
        draw.skin_index = skin;
        draw.morph_weights = vec![w];
        frame.draws.push(draw);
    }
    // Analytic morph then skin and instance model; rest instance 5 misses.
    let e = [
        (2, 0.75, [0.25, 0.25]),
        (1, 0.5, [0.5, 0.25]),
        (3, 0.5, [0.25, 0.25]),
        (0, 0.25, [0.5, 0.25]),
        (4, 0.125, [0.25, 0.25]),
    ]
    .into_iter()
    .map(|(i, z, uv)| expected(&frame, i, 0.625, 0.0625, z, 1. - z, uv))
    .collect();
    Fixture {
        frame,
        ray: ray(0.625, 0.0625, 1.),
        expected: e,
    }
}
pub fn translated(x: f32) -> Fixture {
    let m = Arc::new(
        MeshData::from_vertices(
            vec![
                vertex(Vec3::new(-0.2, -0.5, 0.), [0., 0.]),
                vertex(Vec3::new(0.2, -0.5, 0.), [1., 0.]),
                vertex(Vec3::new(0., 0.5, 0.), [0.5, 1.]),
            ],
            vec![0, 1, 2, 2, 1, 0],
        )
        .unwrap(),
    );
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::new(x, 0., 1.));
    let material = Arc::new(Material::default());
    let mut scene = Scene::new();
    for z in [0.25, 0.75, 0.5] {
        let model = Mat4::from_translation(Vec3::new(x, 0., z))
            .mul_mat4(Mat4::from_scale(Vec3::new(3., 1., 1.)));
        let id = scene.add_root(Node::new("translated")).unwrap();
        let left = model.transform_point(m.vertices()[0].position).unwrap();
        let right = model.transform_point(m.vertices()[1].position).unwrap();
        assert!(left.x < x && right.x > x);
        frame
            .draws
            .push(Draw::new(id, m.clone(), material.clone(), model).unwrap());
    }
    let e = [(1, 0.75), (2, 0.5), (0, 0.25)]
        .into_iter()
        .map(|(i, z)| expected(&frame, i, x, 0., z, 1. - z, [0.5, 0.5]))
        .collect();
    Fixture {
        frame,
        ray: ray(x, 0., 1.),
        expected: e,
    }
}
pub fn zero_tie() -> Fixture {
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    let mat = Arc::new(Material::default());
    let mut scene = Scene::new();
    // Two nondegenerate triangles on the ray origin, opposite first winding.
    let vertices = [
        vertex(Vec3::ZERO, [0., 0.]),
        vertex(Vec3::X * 0.5, [1., 0.]),
        vertex(Vec3::Y * 0.5, [0., 1.]),
    ]
    .to_vec();
    for indices in [vec![2, 1, 0, 0, 1, 2], vec![0, 1, 2, 2, 1, 0]] {
        let node = scene.add_root(Node::new("zero")).unwrap();
        let m = Arc::new(MeshData::from_vertices(vertices.clone(), indices).unwrap());
        frame
            .draws
            .push(Draw::new(node, m, mat.clone(), Mat4::from_translation(Vec3::Z)).unwrap());
    }
    let e = (0..2)
        .map(|i| expected(&frame, i, 0.125, 0.125, 1., 0., [0.25, 0.25]))
        .collect();
    Fixture {
        frame,
        ray: ray(0.125, 0.125, 1.),
        expected: e,
    }
}
pub fn retained_cull() -> (Fixture, Fixture) {
    let mut stage = Stage::default();
    let m = stage.meshes.insert((*triangle()).clone());
    let mat = stage.materials.insert(Material::default());
    let root = stage.scene.add_root(Node::new("outside")).unwrap();
    *stage.scene.node_mut(root).unwrap().transform_mut() = Transform::new(
        Vec3::new(10., 0., 0.25),
        tria_math::Quat::IDENTITY,
        Vec3::ONE,
    );
    for z in [0., 0.25] {
        let n = stage.scene.add_child(root, Node::new("outside")).unwrap();
        *stage.scene.node_mut(n).unwrap().transform_mut() =
            Transform::new(Vec3::Z * z, tria_math::Quat::IDENTITY, Vec3::ONE);
        stage.attach(n, m, mat).unwrap();
        stage
            .set_node_shadows(
                n,
                NodeShadows {
                    cast: false,
                    receive: true,
                },
            )
            .unwrap();
    }
    let all = stage.extract(Mat4::IDENTITY, Vec3::Z, false).unwrap();
    let culled = stage.extract(Mat4::IDENTITY, Vec3::Z, true).unwrap();
    assert_eq!(all.draws.len(), 2);
    assert!(culled.draws.is_empty());
    let find = |z: f32| {
        all.draws
            .iter()
            .position(|d| d.model.elements[14] == z)
            .unwrap()
    };
    let e = [0.5, 0.25]
        .into_iter()
        .map(|z| expected(&all, find(z), 10.125, 0.125, z, 1. - z, [0.25, 0.25]))
        .collect();
    let r = ray(10.125, 0.125, 1.);
    (
        Fixture {
            frame: all,
            ray: r,
            expected: e,
        },
        Fixture {
            frame: culled,
            ray: r,
            expected: vec![],
        },
    )
}
/// Actual old public query with repeated exclusion; also independently test
/// each accepted original draw against the expected per-draw hit identity.
pub fn old_list(f: &Fixture, include: impl Fn(usize, &Draw) -> bool) -> Vec<Pick> {
    let picker = f.frame.picker().unwrap();
    let mut seen = Vec::new();
    let mut result = Vec::new();
    while let Some(hit) = picker.pick_filtered(f.ray, |i, d| include(i, d) && !seen.contains(&i)) {
        assert!(!seen.contains(&hit.draw));
        seen.push(hit.draw);
        result.push(hit);
    }
    let wanted: Vec<_> = f
        .expected
        .iter()
        .copied()
        .filter(|h| include(h.draw, &f.frame.draws[h.draw]))
        .collect();
    assert_eq!(result, wanted);
    for h in &wanted {
        assert_eq!(picker.pick_filtered(f.ray, |i, _| i == h.draw), Some(*h));
        assert_eq!(f.frame.pick_filtered(f.ray, |i, _| i == h.draw), Some(*h));
    }
    assert_eq!(
        picker.pick_filtered(f.ray, &include),
        wanted.first().copied()
    );
    result
}
