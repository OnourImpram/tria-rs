//! Existing one-node copy behavior remains deliberately nonrecursive.
use std::sync::Arc;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{Material, Stage};
use tria_scene::Node;

#[test]
fn manual_authored_clone_and_shared_binding_have_existing_identity_semantics() {
    let mut s = Stage::default();
    let root = s.scene.add_root(Node::new("source")).unwrap();
    let child = s.scene.add_child(root, Node::new("child")).unwrap();
    s.scene
        .node_mut(root)
        .unwrap()
        .transform_mut()
        .set_translation(Vec3::X);
    let mesh = s.meshes.insert(MeshData::plane(0.25, 0.25).unwrap());
    let material = s.materials.insert(Material {
        unlit: true,
        ..Default::default()
    });
    s.attach(root, mesh, material).unwrap();
    s.attach(child, mesh, material).unwrap();
    let copy = s
        .scene
        .add_root(s.scene.node(root).unwrap().clone())
        .unwrap();
    assert!(s.scene.node(copy).unwrap().children().is_empty());
    assert!(s.node_bindings(copy).is_empty());
    s.restore_node_bindings(copy, s.node_bindings(root).to_vec())
        .unwrap();
    assert_ne!(root, copy);
    assert_eq!(s.scene.world_matrix(root), s.scene.world_matrix(copy));
    let frame = s.extract(Mat4::IDENTITY, Vec3::Z, false).unwrap();
    let a = frame.draws.iter().find(|d| d.node == root).unwrap();
    let b = frame.draws.iter().find(|d| d.node == copy).unwrap();
    assert!(Arc::ptr_eq(&a.mesh, &b.mesh));
    assert!(Arc::ptr_eq(&a.material, &b.material));
    assert_eq!(s.meshes.len(), 1);
    assert_eq!(s.materials.len(), 1);
    println!(
        "R54_LEGACY_COPY single_node_only=true manual_attachment=true shared_handles=true independent_id=true"
    );
}
