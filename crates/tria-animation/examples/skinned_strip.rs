//! Animate a two-joint strip, blend a clip with the rest pose and query the
//! deformed mesh. The input mesh and captured rest pose remain reusable.

use std::error::Error;

use tria_animation::{Clip, Influences, Interpolation, Layer, Mixer, Playback, Skin, Track};
use tria_geometry::{MeshBvh, MeshData, Ray};
use tria_math::{Quat, Vec3};
use tria_scene::{Node, Scene};

fn main() -> Result<(), Box<dyn Error>> {
    let mut scene = Scene::new();
    let mesh_node = scene.add_root(Node::new("strip"))?;
    let base = scene.add_root(Node::new("base"))?;
    let tip = scene.add_child(base, Node::new("hinge"))?;
    let rest = MeshData::plane(2.0, 1.0)?;
    let skin = Skin::bind(&scene, mesh_node, vec![base, tip])?;
    let influences: Vec<_> = rest
        .vertices()
        .iter()
        .map(|v| {
            let tip_weight = 0.5 * (v.position.x + 1.0);
            Influences {
                joints: [0, 1, 0, 0],
                weights: [1.0 - tip_weight, tip_weight, 0.0, 0.0],
            }
        })
        .collect();

    let lifted = Quat::from_axis_angle(Vec3::Z, 0.85).unwrap();
    let channel = Track::rotation(
        tip,
        vec![0.0, 1.0],
        vec![Quat::IDENTITY, lifted],
        Interpolation::Linear,
    )?;
    let clip = Clip::new("lift", vec![channel])?;
    let mixer = Mixer::new(&scene, &[&clip])?;
    let ray = Ray::new(Vec3::Z, -Vec3::Z).unwrap();
    for frame in 0..=8 {
        let time = frame as f32 * 0.25;
        mixer.apply(
            &mut scene,
            &[Layer {
                clip: &clip,
                playback: Playback::PingPong,
                weight: 0.75,
                time,
            }],
        )?;
        let deformed = skin.deform(&scene, mesh_node, &rest, &influences)?;
        let tree = MeshBvh::new(&deformed);
        let hit = tree
            .intersect_world(ray, scene.world_matrix(mesh_node)?)
            .expect("strip covers pivot");
        println!(
            "time={time:.2} max_y={:.4} uv={:.4},{:.4}",
            deformed.bounds().unwrap().max().y,
            hit.uv[0],
            hit.uv[1]
        );
    }
    Ok(())
}
