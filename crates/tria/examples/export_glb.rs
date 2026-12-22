//! Builds a scene with a texture, a skeleton, a morph target, an animation and lights, and
//! saves it as GLB: `cargo run -p tria --example export_glb -- scene.glb`.
use std::{error::Error, f32::consts::FRAC_PI_2, sync::Arc};

use tria::{
    animation::{Clip, Interpolation, Skin, Track},
    export::GlbExport,
    geometry::polyhedron,
    prelude::*,
};

fn main() -> Result<(), Box<dyn Error>> {
    let mut stage = Stage::default();
    let checker: Vec<u8> = (0..64)
        .flat_map(|i| {
            let light = (i % 8 / 4 + i / 32) % 2 == 0;
            if light {
                [240, 240, 235, 255]
            } else {
                [40, 60, 90, 255]
            }
        })
        .collect();
    let floor_material = stage.materials.insert(Material {
        texture: Some(Arc::new(Texture::new(8, 8, checker)?)),
        roughness: 0.9,
        ..Default::default()
    });
    let mut floor = Node::new("floor");
    let flat = Quat::from_axis_angle(Vec3::X, -FRAC_PI_2).ok_or("bad axis")?;
    floor.transform_mut().set_rotation(flat);
    let floor = stage.scene.add_root(floor)?;
    let floor_mesh = stage.meshes.insert(MeshData::plane(6.0, 6.0)?);
    stage.attach(floor, floor_mesh, floor_material)?;

    // A post that bends at a joint half way up.
    let base = stage.scene.add_root(Node::new("post base"))?;
    let mut upper = Node::new("post upper");
    upper.transform_mut().set_translation(Vec3::Y);
    let upper = stage.scene.add_child(base, upper)?;
    let stack: Vec<MeshData> = (0..8)
        .map(|i| {
            let up = Mat4::from_translation(Vec3::Y * (i as f32 * 0.25 + 0.125));
            MeshData::cuboid(0.3, 0.25, 0.3)?.transformed(up)
        })
        .collect::<Result<_, _>>()?;
    let mut post = tria::geometry::merge_meshes(&stack.iter().collect::<Vec<_>>())?;
    let share = |v: &Vertex| (v.position.y - 0.5).clamp(0.0, 1.0);
    let weights = post
        .vertices()
        .iter()
        .map(|v| [1.0 - share(v), share(v), 0.0, 0.0]);
    let weights: Vec<[f32; 4]> = weights.collect();
    post.set_joints(Some(vec![[0, 1, 0, 0]; weights.len()]))?;
    post.set_weights(Some(weights))?;
    let inverse = vec![Mat4::default(), Mat4::from_translation(-Vec3::Y)];
    let skin = Skin::new(vec![base, upper], inverse)?;
    let post_node = stage.scene.add_root(Node::new("post"))?;
    let post = stage.meshes.insert(post);
    let copper = stage.materials.insert(Material {
        base_color: [0.9, 0.45, 0.2, 1.0],
        metallic: 1.0,
        roughness: 0.3,
        clearcoat: 0.5,
        ..Default::default()
    });
    stage.attach(post_node, post, copper)?;

    // A glowing solid that swells through a morph target.
    let mut gem = polyhedron(Solid::Dodecahedron, 0.5, 0)?;
    let swell = gem.vertices().iter().map(|v| (v.position * 0.6).to_array());
    let swell = MorphTarget {
        name: Some("swell".into()),
        position_deltas: swell.collect(),
        ..Default::default()
    };
    gem.set_morph_targets(vec![swell])?;
    let mut gem_node = Node::new("gem");
    gem_node
        .transform_mut()
        .set_translation(Vec3::new(1.5, 0.8, 0.5));
    let gem_node = stage.scene.add_root(gem_node)?;
    let gem = stage.meshes.insert(gem);
    let glow = stage.materials.insert(Material {
        emissive: [0.1, 1.5, 3.0],
        ..Default::default()
    });
    stage.attach(gem_node, gem, glow)?;
    stage.set_node_morph_weights(gem_node, vec![0.5]);

    stage.lights.points.push(PointLight {
        position: Vec3::new(-2.0, 3.0, 2.0),
        color: [1.0, 0.9, 0.8],
        intensity: 40.0,
        range: 20.0,
    });
    let bend = Quat::from_axis_angle(Vec3::Z, 0.8).ok_or("bad axis")?;
    let keys = vec![Quat::default(), bend, Quat::default()];
    let track = Track::rotation(upper, vec![0.0, 1.0, 2.0], keys, Interpolation::Linear)?;
    let clip = Clip::new("bend", vec![track])?;

    let camera = PerspectiveCamera::new(
        Vec3::new(3.0, 2.5, 5.0),
        Vec3::Y * 0.8,
        Vec3::Y,
        0.8,
        16.0 / 9.0,
        0.1,
        100.0,
    )?;
    let glb = GlbExport::new(&stage)
        .camera(camera)
        .clip(&clip)
        .skin(post_node, &skin)
        .to_bytes()?;
    let path = std::env::args()
        .nth(1)
        .unwrap_or_else(|| "scene.glb".into());
    std::fs::write(&path, &glb)?;
    println!("wrote {path}, {} bytes", glb.len());
    Ok(())
}
