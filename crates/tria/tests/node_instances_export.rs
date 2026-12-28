//! Copies of a node survive the scene document and a GLB file.
#![cfg(feature = "assets")]
use tria::{export::GlbExport, prelude::*};
use tria_render::InstanceSet;

/// Three cubes under one turned node: plain, stretched and gone. The first is red.
fn stage(sheared: bool) -> Stage {
    let mut stage = Stage::default();
    let mesh = stage
        .meshes
        .insert(MeshData::cuboid(0.6, 0.6, 0.6).unwrap());
    let material = stage.materials.insert(Material::default());
    let mut node = Node::new("trees");
    let turn = Quat::from_axis_angle(Vec3::Y, 0.4).unwrap();
    *node.transform_mut() = Transform::new(Vec3::new(0.2, 0.0, 0.0), turn, Vec3::ONE);
    let node = stage.scene.add_root(node).unwrap();
    stage.attach(node, mesh, material).unwrap();
    let set = if sheared {
        let mut matrix = Mat4::IDENTITY.elements;
        matrix[4] = 0.7;
        InstanceSet::from_matrices(&matrix)
    } else {
        InstanceSet::from_transforms(
            &[
                [-1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0],
                [0.8, 0.3, 0.2, 0.0, 0.0, 0.5, 0.8, 0.5, 1.4, 1.0],
                [0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0],
            ]
            .concat(),
        )
    };
    let mut set = set.unwrap();
    if !sheared {
        let colors = [[1.0, 0.0, 0.0], [0.5, 1.0, 0.5], [0.0, 0.0, 1.0]];
        set.set_colors(Some(&colors)).unwrap();
    }
    stage.set_node_instances(node, Some(set)).unwrap();
    stage
}

fn camera() -> PerspectiveCamera {
    PerspectiveCamera::new(Vec3::Z * 4.0, Vec3::ZERO, Vec3::Y, 0.8, 1.0, 0.1, 100.0).unwrap()
}

fn picture(stage: &Stage) -> Vec<u8> {
    let (view, projection) = (
        camera().view_matrix().unwrap(),
        camera().projection_matrix().unwrap(),
    );
    let mut frame = stage
        .extract_with_camera(view, projection, camera().eye(), true)
        .unwrap();
    frame.lights = tria_render::LightingRig::default();
    let mut image = SoftwareFramebuffer::new(96, 96).unwrap();
    image.render(&frame).unwrap();
    image.pixels().concat()
}

fn same(a: &[u8], b: &[u8]) {
    let differ = a.iter().zip(b).filter(|(a, b)| a.abs_diff(**b) > 2).count();
    assert!(differ <= 12, "{differ} values differ");
    let red = |p: &&[u8; 4]| p[0] > 60 && p[1] < 30 && p[2] < 30;
    assert!(a.as_chunks::<4>().0.iter().filter(red).count() > 50);
}

#[test]
fn a_document_holds_a_node_for_each_copy() {
    let stage = stage(false);
    let (doc, left_out) = SceneDocument::from_stage_with_left_out(&stage, camera()).unwrap();
    assert!(left_out.is_empty(), "{left_out:?}");
    assert_eq!(
        (doc.nodes.len(), doc.materials.len(), doc.meshes.len()),
        (4, 3, 1)
    );
    let doc = SceneDocument::from_json(&doc.to_json().unwrap()).unwrap();
    same(&picture(&stage), &picture(&doc.into_stage().unwrap().0));

    let (_, left_out) =
        SceneDocument::from_stage_with_left_out(&self::stage(true), camera()).unwrap();
    assert_eq!(left_out[0].code, "instances");
}

#[test]
fn a_glb_holds_the_copies_as_a_list() {
    let stage = stage(false);
    let glb = GlbExport::new(&stage).to_bytes().unwrap();
    let text = String::from_utf8_lossy(&glb);
    assert!(text.contains("\"extensionsRequired\":[\"EXT_mesh_gpu_instancing\"]"));
    assert_eq!(text.matches("\"mesh\":").count(), 1);
    let back = Imported::glb(&glb).unwrap();
    same(&picture(&stage), &picture(&back.stage));
    let error = GlbExport::new(&self::stage(true)).to_bytes().unwrap_err();
    assert!(error.to_string().contains("sheared"), "{error}");
}
