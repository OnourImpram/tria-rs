//! The bounded writer must also work without the optional assets importer.
use tria::{
    export::{ExportError, GlbExport},
    geometry::MeshData,
    render::{Material, Stage},
    scene::Node,
};

#[test]
fn r99_bounded_static_branch_writer_needs_no_importer() {
    let mut stage = Stage::default();
    let parent = stage.scene.add_root(Node::new("shell")).unwrap();
    let plane = Node::new("plane");
    let selected = stage.scene.add_child(parent, plane).unwrap();
    let mesh = stage.meshes.insert(MeshData::plane(1., 1.).unwrap());
    let material = stage.materials.insert(Material {
        unlit: true,
        ..Default::default()
    });
    stage.attach(selected, mesh, material).unwrap();

    let expected = GlbExport::visible_branch(&stage, selected).unwrap();
    assert_eq!(&expected[..4], b"glTF");
    let budget = expected.len();
    assert_eq!(
        GlbExport::visible_static_branch_bounded(&stage, selected, budget).unwrap(),
        expected
    );
    assert!(matches!(
        GlbExport::visible_static_branch_bounded(&stage, selected, budget - 1),
        Err(ExportError::Invalid {
            field: "max_bytes",
            ..
        })
    ));
    let after = GlbExport::visible_branch(&stage, selected).unwrap();
    assert_eq!(after, expected);
}
