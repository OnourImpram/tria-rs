//! Synthetic GLB generator shared by the R9 test and benchmark. No external
//! assets; all instances use exactly one authored mesh and have separate skins.
use tria::{
    animation::{Clip, Interpolation, Skin, Track},
    export::{GlbExport, MorphWeightTrack},
    geometry::MorphTarget,
    prelude::*,
};

pub fn glb(instances: usize, sectors: u32, stacks: u32) -> Vec<u8> {
    assert!(instances > 0);
    let mut stage = Stage::default();
    let mut mesh = MeshData::uv_sphere(0.22, sectors, stacks).unwrap();
    let n = mesh.vertices().len();
    mesh = mesh
        .with_skinning(vec![[0, 0, 0, 0]; n], vec![[1., 0., 0., 0.]; n])
        .unwrap();
    mesh.set_morph_targets(vec![
        MorphTarget {
            name: Some("Lift".into()),
            position_deltas: vec![[0., 0., 0.12]; n],
            ..Default::default()
        },
        MorphTarget {
            name: Some("Shift".into()),
            position_deltas: vec![[0., 0.12, 0.]; n],
            ..Default::default()
        },
    ])
    .unwrap();
    let mesh = stage.meshes.insert(mesh);
    let mat = stage.materials.insert(Material {
        unlit: true,
        base_color: [0.7, 0.45, 0.2, 1.0],
        ..Default::default()
    });
    let mut weights = Vec::new();
    let mut skins = Vec::new();
    let mut translation_tracks = Vec::new();
    for i in 0..instances {
        // Two-instance control lies visibly apart; larger benchmarks distribute
        // joints across the same region without altering source geometry.
        let x = if instances == 1 {
            0.0
        } else {
            -0.6 + i as f32 * 1.2 / (instances - 1) as f32
        };
        let position = Vec3::new(x, 0., 0.45);
        let mut bone = Node::new(format!("bone-{i}"));
        bone.transform_mut().set_translation(position);
        let joint = stage.scene.add_root(bone).unwrap();
        let node = stage
            .scene
            .add_root(Node::new(format!("surface-{i}")))
            .unwrap();
        stage.attach(node, mesh, mat).unwrap();
        stage.set_node_morph_weights(node, vec![i as f32 / instances as f32, 0.15]);
        let skin = Skin::new(vec![joint], vec![Mat4::IDENTITY]).unwrap();
        skins.push((node, skin));
        if i < 2 {
            translation_tracks.push(
                Track::translation(
                    joint,
                    vec![0., 1.],
                    vec![position, position + Vec3::Y * (0.1 * (i + 1) as f32)],
                    Interpolation::Linear,
                )
                .unwrap(),
            );
            weights.push(MorphWeightTrack {
                target: node,
                times: &[0., 1.],
                target_count: 2,
                interpolation: Interpolation::Linear,
                values: if i == 0 {
                    &[0., 0., 1., 0.]
                } else {
                    &[0., 0., 0., 1.]
                },
            });
        }
    }
    let clip = Clip::new("joint positions", translation_tracks).unwrap();
    let mut exporter =
        GlbExport::new(&stage).animation("Independent morph and skin pose", Some(&clip), weights);
    for (node, skin) in &skins {
        exporter = exporter.skin(*node, skin);
    }
    exporter.to_bytes().unwrap()
}
