//! Interaction audit: rest fallback and unused joint matrices must not
//! move a transparent draw above/below actual nonintersecting geometry.
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{Frame, Material, SkinPalette, SoftwareFramebuffer, Stage};
use tria_scene::Node;

fn fixture(
    rest: f32,
    weights: [f32; 4],
    joints: [u16; 4],
    palette: &[f32],
    baked: Option<f32>,
) -> Stage {
    let mut stage = Stage::default();
    if baked.is_none() {
        stage.skin_palettes.push(SkinPalette::new(
            palette
                .iter()
                .map(|&z| Mat4::from_translation(Vec3::Z * z))
                .collect(),
        ));
    }
    for red in [true, false] {
        let id = stage
            .scene
            .add_root(Node::new(if red { "red" } else { "blue" }))
            .unwrap();
        let z = if red { baked.unwrap_or(rest) } else { 0.5 };
        stage
            .scene
            .node_mut(id)
            .unwrap()
            .transform_mut()
            .set_translation(Vec3::Z * z);
        let mut mesh = MeshData::plane(1., 1.).unwrap();
        let skinned = red && baked.is_none();
        if skinned {
            let count = mesh.vertices().len();
            mesh = mesh
                .with_skinning(vec![joints; count], vec![weights; count])
                .unwrap();
        }
        let mesh = stage.meshes.insert(mesh);
        let mat = stage.materials.insert(Material {
            unlit: true,
            base_color: if red {
                [1., 0., 0., 0.5]
            } else {
                [0., 0., 1., 0.5]
            },
            ..Default::default()
        });
        stage
            .attach_skinned(id, mesh, mat, skinned.then_some(0))
            .unwrap();
    }
    stage
}
fn render(f: &Frame) -> SoftwareFramebuffer {
    let mut out = SoftwareFramebuffer::new(64, 64).unwrap();
    out.render(f).unwrap();
    out
}
fn snapshot(s: &Stage, cull: bool) -> Frame {
    let mut f = s.extract(Mat4::IDENTITY, Vec3::ZERO, cull).unwrap();
    f.clear = [0., 0., 0., 1.];
    f
}
fn is_red(d: &tria_render::Draw) -> bool {
    d.material.base_color[0] > 0.5
}
#[test]
fn rest_fallback_and_unused_joint_transforms_cannot_change_transparent_layer_order() {
    let mut failures = Vec::new();
    for (label, rest, weights, joints, palette, actual_z) in [
        (
            "whole-vertex zero fallback",
            0.25,
            [0., 0., 0., 0.],
            [0, 0, 0, 0],
            vec![1.],
            0.25,
        ),
        (
            "tiny total fallback",
            0.25,
            [1e-6, 0., 0., 0.],
            [0, 0, 0, 0],
            vec![1.],
            0.25,
        ),
        (
            "active identity unused translated joint",
            0.25,
            [1., 0., 0., 0.],
            [0, 1, 1, 1],
            vec![0., 1.],
            0.25,
        ),
        (
            "active clamped index unused translated joint",
            0.25,
            [1., 0., 0., 0.],
            [u16::MAX, 0, 0, 0],
            vec![1., 0.],
            0.25,
        ),
        (
            "one active moving joint unused opposite translation",
            0.75,
            [1., 0., 0., 0.],
            [0, 1, 1, 1],
            vec![-0.5, 1.],
            0.25,
        ),
        (
            "valid active palette control",
            0.75,
            [1., 0., 0., 0.],
            [0, 0, 0, 0],
            vec![-0.5],
            0.25,
        ),
    ] {
        let stage = fixture(rest, weights, joints, &palette, None);
        let reference = fixture(rest, weights, joints, &palette, Some(actual_z));
        for cull in [false, true] {
            let expected = snapshot(&reference, cull);
            let actual = snapshot(&stage, cull);
            let mut direct = actual.clone();
            // Independently re-sort a known input order.
            direct.draws.sort_by_key(|d| !is_red(d));
            direct.sort();
            let center =
                actual.posed_transparency_center(actual.draws.iter().find(|d| is_red(d)).unwrap());
            if label == "one active moving joint unused opposite translation"
                || label == "valid active palette control"
            {
                assert_eq!(center, Some(Vec3::Z * 0.25));
            } else {
                assert_eq!(
                    center, None,
                    "a rest-fallback/static skin has no pose sort key"
                );
            }
            let [a, b, d] = [&actual, &expected, &direct].map(render);
            let stage_exact = a == b;
            let frame_exact = d == b;
            println!(
                "{label} cull={cull}: posed_sort_center={center:?}; actual={:?} direct={:?} expected={:?}; exact={stage_exact}/{frame_exact}",
                a.pixels()[32 * 64 + 32],
                d.pixels()[32 * 64 + 32],
                b.pixels()[32 * 64 + 32]
            );
            assert_eq!(b.pixels()[32 * 64 + 32], [188, 0, 137, 255]);
            if !stage_exact || !frame_exact {
                failures.push((label, cull));
            }
        }
    }
    assert!(
        failures.is_empty(),
        "unchanged or unused skin transforms changed transparent ordering: {failures:?}"
    );
}

#[test]
#[ignore = "explicit native release timing probe"]
fn active_skin_center_and_ingestion_workload() {
    use std::{hint::black_box, sync::Arc, time::Instant};
    use tria_geometry::Vertex;
    use tria_render::Draw;
    use tria_scene::Scene;
    let count = 200_000;
    let mut mesh = MeshData::from_vertices(
        vec![
            Vertex {
                position: Vec3::ZERO,
                normal: Vec3::Z,
                uv: [0.; 2]
            };
            count
        ],
        Vec::new(),
    )
    .unwrap();
    mesh.set_joints(Some(
        (0..count)
            .map(|i| [(i % 128) as u16, ((i + 1) % 128) as u16, 0, 0])
            .collect(),
    ))
    .unwrap();
    let weights = vec![[0.75, 0.25, 0., 0.]; count];
    let mut ingestion = Vec::new();
    for i in 0..13 {
        let input = weights.clone();
        let started = Instant::now();
        mesh.set_weights(Some(input)).unwrap();
        black_box(mesh.weights());
        if i >= 2 {
            ingestion.push(started.elapsed());
        }
    }
    ingestion.sort_unstable();
    println!(
        "active_skin_workload set_weights vertices={count}: median_ns={} min_ns={} max_ns={}",
        ingestion[ingestion.len() / 2].as_nanos(),
        ingestion[0].as_nanos(),
        ingestion.last().unwrap().as_nanos()
    );
    let plane = MeshData::plane(1., 1.).unwrap();
    let n = plane.vertices().len();
    let plane = Arc::new(
        plane
            .with_skinning(vec![[0, 1, 1, 1]; n], vec![[1., 0., 0., 0.]; n])
            .unwrap(),
    );
    let draw = Draw::new(
        Scene::new()
            .add_root(Node::new("one active joint"))
            .unwrap(),
        plane,
        Arc::new(Material {
            base_color: [1., 1., 1., 0.5],
            ..Default::default()
        }),
        Mat4::IDENTITY,
    )
    .unwrap()
    .with_skin(0);
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::ZERO);
    frame.skin_palettes.push(SkinPalette::new(
        (0..256)
            .map(|i| Mat4::from_translation(Vec3::Z * (i as f32 + 1.)))
            .collect(),
    ));
    let mut sort = Vec::new();
    let mut checksum = 0.;
    for i in 0..13 {
        let started = Instant::now();
        for _ in 0..4096 {
            checksum += black_box(frame.posed_transparency_center(black_box(&draw)).unwrap().z);
        }
        if i >= 2 {
            sort.push(started.elapsed());
        }
    }
    sort.sort_unstable();
    println!(
        "active_skin_workload posed_center palette=256 active=1 queries=4096: median_ns={} min_ns={} max_ns={} digest={checksum}",
        sort[sort.len() / 2].as_nanos(),
        sort[0].as_nanos(),
        sort.last().unwrap().as_nanos()
    );
}

#[test]
fn subset_sort_handles_live_palette_edits_and_morph_with_rest_skin() {
    use tria_geometry::MorphTarget;
    let (near, far) = (
        fixture(0.25, [0.; 4], [0; 4], &[], Some(0.25)),
        fixture(0.25, [0.; 4], [0; 4], &[], Some(0.75)),
    );
    let near = render(&snapshot(&near, true));
    let far = render(&snapshot(&far, true));
    assert_ne!(near, far);
    let mut stage = fixture(0.25, [1., 0., 0., 0.], [0, 1, 1, 1], &[0., 1.], None);
    // Public palette edits must affect the active subset and not the other
    // joint, even after the stage's placement cache has settled.
    for i in 0..4 {
        stage.skin_palettes[0].matrices[1] = Mat4::from_translation(Vec3::Z * (10. + i as f32));
        let moved = i % 2 == 1;
        stage.skin_palettes[0].matrices[0] =
            Mat4::from_translation(Vec3::Z * if moved { 0.5 } else { 0. });
        for cull in [false, true] {
            let actual = snapshot(&stage, cull);
            let red = actual.draws.iter().find(|d| is_red(d)).unwrap();
            assert_eq!(
                actual.posed_transparency_center(red),
                moved.then_some(Vec3::Z * 0.75)
            );
            assert!(render(&actual) == if moved { far.clone() } else { near.clone() });
        }
    }
    let mut stage = fixture(0.75, [0.; 4], [0; 4], &[10.], None);
    let red_id = stage.scene.roots()[0];
    let handle = stage.node_bindings(red_id)[0].mesh;
    let mut mesh = (**stage.meshes.get(handle).unwrap()).clone();
    mesh.set_morph_targets(vec![MorphTarget {
        position_deltas: vec![[0., 0., -0.5]; mesh.vertices().len()],
        ..Default::default()
    }])
    .unwrap();
    stage.meshes.replace(handle, mesh).unwrap();
    stage.set_node_morph_weights(red_id, vec![1.]);
    for cull in [false, true] {
        let actual = snapshot(&stage, cull);
        let red = actual.draws.iter().find(|d| is_red(d)).unwrap();
        assert_eq!(actual.posed_transparency_center(red), Some(Vec3::Z * 0.25));
        assert!(
            render(&actual) == near,
            "zero-weight skin must not hide active morph-center"
        );
    }
}

#[test]
fn mixed_active_and_rest_bounds_include_rest_without_changing_broad_shadow_fit() {
    use std::sync::Arc;
    use tria_render::Draw;
    use tria_scene::Scene;
    let mesh = MeshData::plane(1., 1.)
        .unwrap()
        .with_skinning(
            vec![[0, 1, 1, 1]; 4],
            vec![
                [1., 0., 0., 0.],
                [1., 0., 0., 0.],
                [0.; 4],
                [1e-6, 0., 0., 0.],
            ],
        )
        .unwrap();
    let mesh = Arc::new(mesh);
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    frame.skin_palettes.push(SkinPalette::new(vec![
        Mat4::from_translation(Vec3::Z * 0.5),
        Mat4::from_translation(Vec3::Z * 10.),
    ]));
    let node = Scene::new()
        .add_root(Node::new("active and unweighted vertices"))
        .unwrap();
    let model = Mat4::from_translation(Vec3::Z * 0.25);
    let blend = Arc::new(Material {
        base_color: [1., 1., 1., 0.5],
        ..Default::default()
    });
    let opaque = Arc::new(Material::default());
    let blended = Draw::new(node, mesh.clone(), blend, model)
        .unwrap()
        .with_skin(0);
    // Conservative union of the active z+.5 box and the rest z0 box,
    // NOT the unused z+10 palette matrix.
    assert_eq!(
        frame.posed_transparency_center(&blended),
        Some(Vec3::Z * 0.5)
    );
    frame
        .draws
        .push(Draw::new(node, mesh, opaque, model).unwrap().with_skin(0));
    // Existing opaque culling/shadow fit intentionally retains the broad
    // all-palette bound, so this sort repair cannot alter shadow precision.
    let broad = frame.shadow_bounds().unwrap();
    assert_eq!(broad.min().z, 0.25);
    assert_eq!(broad.max().z, 10.25);
    assert_eq!(frame.posed_transparency_center(&frame.draws[0]), None);
}
