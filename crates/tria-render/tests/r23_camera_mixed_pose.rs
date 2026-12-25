//! Integration control for snapshot-local pose bounds, mixed morph siblings,
//! current camera extraction, live ancestor edits and immutable older frames.
use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{Frame, Material, NodeShadows, SkinPalette, SoftwareFramebuffer, Stage};
use tria_scene::{Node, NodeId};
fn mesh(morph: bool) -> MeshData {
    let rest = MeshData::plane(0.45, 0.45).unwrap();
    let n = rest.vertices().len();
    let mut skinned = rest
        .with_skinning(vec![[0; 4]; n], vec![[1., 0., 0., 0.]; n])
        .unwrap();
    if morph {
        skinned
            .set_morph_targets(vec![MorphTarget {
                position_deltas: vec![[0.1, 0.6, 0.15]; n],
                ..Default::default()
            }])
            .unwrap();
    }
    skinned
}
fn fixture(unique: bool) -> (Stage, NodeId, Vec<NodeId>) {
    let mut s = Stage::default();
    s.skin_palettes
        .push(SkinPalette::new(vec![Mat4::IDENTITY; 8]));
    let templates = [mesh(false), mesh(true)];
    let handles = templates.clone().map(|m| s.meshes.insert(m));
    let mats = [[0., 1., 0., 1.], [1., 0., 0., 1.]].map(|base_color| {
        s.materials.insert(Material {
            unlit: true,
            base_color,
            ..Default::default()
        })
    });
    let parent = s.scene.add_root(Node::new("moving parent")).unwrap();
    let mut ids = vec![];
    for (i, x) in [-4., -1.4, 0., 1.4, 4.].into_iter().enumerate() {
        let mut node = Node::new("mixed material primitives");
        node.transform_mut()
            .set_translation(Vec3::new(x, 0., 0.05 * i as f32));
        let id = s.scene.add_child(parent, node).unwrap();
        ids.push(id);
        // Targetless and actual morph target share node-level weights but distinct resources.
        for p in 0..2 {
            let handle = if unique {
                s.meshes.insert(templates[p].clone())
            } else {
                handles[p]
            };
            s.attach_skinned(id, handle, mats[p], Some(0)).unwrap();
        }
        s.set_node_morph_weights(id, if i % 2 == 0 { vec![1.] } else { vec![] });
        s.set_node_shadows(
            id,
            NodeShadows {
                cast: false,
                receive: false,
            },
        )
        .unwrap();
    }
    (s, parent, ids)
}
fn snapshot(
    s: &Stage,
    view: Mat4,
    projection: Mat4,
    eye: Vec3,
    cull: bool,
    separate: bool,
) -> Frame {
    let mut f = if separate {
        s.extract_with_camera(view, projection, eye, cull)
    } else {
        s.extract(projection.mul_mat4(view), eye, cull)
    }
    .unwrap();
    f.clear = [0., 0., 0., 1.];
    f.validate().unwrap();
    f
}
fn image(f: &Frame) -> SoftwareFramebuffer {
    let mut fb = SoftwareFramebuffer::new(128, 96).unwrap();
    fb.render(f).unwrap();
    fb
}
#[test]
fn mixed_morph_siblings_across_cameras_and_live_ancestor_edits_remain_exact() {
    let (mut shared, parent, ids) = fixture(false);
    let (mut unique, parent2, ids2) = fixture(true);
    let perspective = Mat4::perspective_rh_zo(0.9, 4. / 3., 0.1, 20.).unwrap();
    let ortho = Mat4::orthographic_rh_zo(-1.8, 1.8, -1.3, 1.3, 0.1, 20.).unwrap();
    let eye = Vec3::new(0., 0., 3.);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let prior = snapshot(&shared, view, perspective, eye, true, true);
    let prior_image = image(&prior);
    let mut comparisons = 0;
    for step in 0..4 {
        if step > 0 {
            for (stage, par, nodes) in [(&mut shared, parent, &ids), (&mut unique, parent2, &ids2)]
            {
                // Equivalent render-facing effect of a changed checked bridge
                // parent: ordinary Scene::node_mut increments the revision.
                let before = stage.scene.revision();
                stage
                    .scene
                    .node_mut(par)
                    .unwrap()
                    .transform_mut()
                    .set_translation(Vec3::X * (step as f32 * 0.23));
                assert_ne!(stage.scene.revision(), before);
                stage.skin_palettes[0].matrices[0] =
                    Mat4::from_translation(Vec3::Y * (0.15 * step as f32));
                stage.set_node_morph_weights(
                    nodes[step],
                    if step == 2 { vec![] } else { vec![0.7] },
                );
            }
        }
        for (cam, projection, eye) in [
            (0, perspective, Vec3::new(0., 0., 3.)),
            (1, ortho, Vec3::new(0.6, 0.4, 4.)),
        ] {
            let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
            let full = image(&snapshot(&shared, view, projection, eye, false, true));
            let mut last = None;
            for separate in [false, true] {
                for _ in 0..3 {
                    let a = snapshot(&shared, view, projection, eye, true, separate);
                    let b = snapshot(&unique, view, projection, eye, true, separate);
                    assert_eq!(a.draws.len(), b.draws.len());
                    assert!(a.draws.iter().zip(&b.draws).all(|(a, b)| a.model == b.model
                        && a.morph_weights == b.morph_weights
                        && a.skin_index == b.skin_index
                        && a.mesh == b.mesh));
                    assert!(a.draws.len() < 10 && !a.draws.is_empty());
                    let a_image = image(&a);
                    assert!(a_image == image(&b) && a_image == full);
                    comparisons += 1;
                    last = Some(a.draws.len());
                }
            }
            println!(
                "step={step} camera={cam}: culled/full and shared/unique, combined/separate, cold/warm exact, draws={}",
                last.unwrap()
            );
        }
    }
    assert!(
        image(&prior) == prior_image,
        "old snapshot retained its immutable palette and draw matrices"
    );
    let final_image = image(&snapshot(&shared, view, perspective, eye, true, true));
    assert!(
        final_image != prior_image,
        "live pose actually changed pixels"
    );
    println!("{comparisons} exact CPU images and old snapshot preserved");
}
