//! Minimal example of the Tria.rs rendering API.
use tria_math::Vec3;
use tria_render::RenderWorld;
use tria_scene::{Node, Scene};

fn main() {
    let mut scene = Scene::new();

    let mut root = Node::new("world-root");
    root.transform_mut()
        .set_translation(Vec3::new(0.0, 1.0, 0.0));
    let root_id = scene.add_root(root).expect("root insertion succeeds");

    let mut object = Node::new("renderable-placeholder");
    object
        .transform_mut()
        .set_translation(Vec3::new(2.0, 0.0, 0.0));
    scene
        .add_child(root_id, object)
        .expect("child insertion succeeds");

    let render_world = RenderWorld::extract(&scene).expect("scene extraction succeeds");
    println!(
        "nodes={}, visible={}",
        render_world.len(),
        render_world.visible_count()
    );

    for node in render_world.nodes() {
        println!("{}: {:?}", node.name, node.world_transform.elements);
    }
}
