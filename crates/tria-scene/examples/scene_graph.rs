//! Builds a hierarchy and prints stable node identifiers.
use tria_math::Vec3;
use tria_scene::{Node, Scene};

fn main() {
    let mut scene = Scene::new();

    let mut rig = Node::new("camera-rig");
    rig.transform_mut()
        .set_translation(Vec3::new(0.0, 2.0, 5.0));
    let rig_id = scene.add_root(rig).expect("root insertion succeeds");

    let mut camera = Node::new("camera");
    camera
        .transform_mut()
        .set_translation(Vec3::new(0.0, 0.0, -2.0));
    let camera_id = scene
        .add_child(rig_id, camera)
        .expect("child insertion succeeds");

    println!(
        "nodes={} camera={}",
        scene.len(),
        scene
            .node(camera_id)
            .expect("camera exists")
            .id()
            .expect("inserted")
            .get()
    );
}
