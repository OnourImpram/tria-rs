//! R9 shared rest mesh witness: independent authored skin/morph instances.
#![cfg(feature = "assets")]
#[path = "../examples/support/rest_mesh_fixture.rs"]
mod fixture;
use std::sync::Arc;
use tria::prelude::*;

fn frame(model: &Imported) -> Frame {
    let camera = PerspectiveCamera::new(
        Vec3::new(0., 0.0, 3.),
        Vec3::ZERO,
        Vec3::Y,
        0.8,
        2.,
        0.1,
        20.,
    )
    .unwrap();
    model
        .stage
        .extract_with_camera(
            camera.view_matrix().unwrap(),
            camera.projection_matrix().unwrap(),
            camera.eye(),
            false,
        )
        .unwrap()
}
#[test]
fn shared_gpu_rest_mesh_keeps_independent_handles_weights_palettes_and_old_frames() {
    let bytes = fixture::glb(2, 12, 6);
    let mut model = Imported::glb(&bytes).unwrap();
    assert_eq!(tria::assets::load_glb(&bytes).unwrap().meshes.len(), 1);
    let nodes: Vec<_> = model
        .nodes
        .iter()
        .flatten()
        .copied()
        .filter(|n| !model.stage.node_bindings(*n).is_empty())
        .collect();
    assert_eq!(nodes.len(), 2);
    let handles: Vec<_> = nodes
        .iter()
        .map(|&n| model.stage.node_bindings(n)[0].mesh)
        .collect();
    assert_ne!(handles[0], handles[1]);
    model.stage.set_node_layer_mask(nodes[0], 0x1);
    model.stage.set_node_layer_mask(nodes[1], 0x2);
    model
        .motion
        .sample(&mut model.stage, 0, 0.5, Playback::Once)
        .unwrap();
    let before = frame(&model);
    assert_eq!(before.draws.len(), 2);
    let c0 = before.draws.iter().find(|d| d.node == nodes[0]).unwrap();
    let c1 = before.draws.iter().find(|d| d.node == nodes[1]).unwrap();
    assert_ne!(
        c0.mesh.vertices()[0].position,
        c1.mesh.vertices()[0].position
    );
    assert!(!Arc::ptr_eq(&c0.mesh, &c1.mesh));

    model
        .motion
        .sample_gpu(&mut model.stage, 0, 0.5, Playback::Once)
        .unwrap();
    let gpu = frame(&model);
    assert_eq!(gpu.draws.len(), 2);
    let g0 = gpu.draws.iter().find(|d| d.node == nodes[0]).unwrap();
    let g1 = gpu.draws.iter().find(|d| d.node == nodes[1]).unwrap();
    assert_eq!(g0.morph_weights, vec![0.5, 0.0]);
    assert_eq!(g1.morph_weights, vec![0.0, 0.5]);
    assert_ne!(g0.skin_index, g1.skin_index);
    assert_ne!(
        gpu.skin_palettes[g0.skin_index.unwrap() as usize],
        gpu.skin_palettes[g1.skin_index.unwrap() as usize]
    );
    assert_eq!(g0.mesh.vertices(), g1.mesh.vertices());
    assert_eq!(model.stage.node_bindings(nodes[0])[0].mesh, handles[0]);
    assert_eq!(model.stage.node_bindings(nodes[1])[0].mesh, handles[1]);
    assert_eq!(model.stage.node_bindings(nodes[0])[0].layer_mask, 0x1);
    assert_eq!(model.stage.node_bindings(nodes[1])[0].layer_mask, 0x2);
    let mut a = SoftwareFramebuffer::new(160, 80).unwrap();
    let mut b = SoftwareFramebuffer::new(160, 80).unwrap();
    a.render(&before).unwrap();
    b.render(&gpu).unwrap();
    assert!(a.depth().iter().any(|&d| d < 1.));
    let diff = a.compare(&b, 1).unwrap();
    eprintln!(
        "same-pose CPU/GPU-rest reference raster changed_pixels={} max_delta={}",
        diff.changed_pixels, diff.max_delta
    );
    assert_eq!(diff.changed_pixels, 0);

    let shared = Arc::ptr_eq(&g0.mesh, &g1.mesh);
    eprintln!(
        "GPU rest mesh allocation shared={shared}, independent handles/palettes/weights verified"
    );
    assert!(
        shared,
        "identical authored rest meshes should share CPU payload rather than clone each"
    );

    // Hot replacing just one handle must not mutate another draw or an old frame.
    let original = g0.mesh.clone();
    model
        .stage
        .meshes
        .replace(handles[0], MeshData::plane(1., 1.).unwrap())
        .unwrap();
    assert!(Arc::ptr_eq(
        model.stage.meshes.get(handles[1]).unwrap(),
        &original
    ));
    assert!(!Arc::ptr_eq(
        model.stage.meshes.get(handles[0]).unwrap(),
        &original
    ));
    assert!(Arc::ptr_eq(&g0.mesh, &g1.mesh));
    model
        .motion
        .sample(&mut model.stage, 0, 0.75, Playback::Once)
        .unwrap();
    let after = frame(&model);
    let d0 = after.draws.iter().find(|d| d.node == nodes[0]).unwrap();
    let d1 = after.draws.iter().find(|d| d.node == nodes[1]).unwrap();
    assert!(!Arc::ptr_eq(&d0.mesh, &d1.mesh));
    assert_ne!(
        d0.mesh.vertices()[0].position,
        d1.mesh.vertices()[0].position
    );
    assert!(d0.skin_index.is_none() && d1.skin_index.is_none());
    assert_eq!(gpu.draws[0].morph_weights.len(), 2);
    assert_eq!(gpu.skin_palettes.len(), 2);
    assert_eq!(original.morph_targets().len(), 2);
    model
        .motion
        .sample_gpu(&mut model.stage, 0, 0.25, Playback::Once)
        .unwrap();
    assert!(Arc::ptr_eq(
        model.stage.meshes.get(handles[0]).unwrap(),
        model.stage.meshes.get(handles[1]).unwrap()
    ));
}

#[test]
fn gpu_rest_sharing_does_not_merge_distinct_source_primitives() {
    use tria::{
        animation::Interpolation,
        export::{GlbExport, MorphWeightTrack},
        geometry::MorphTarget,
    };
    let mut stage = Stage::default();
    let material = stage.materials.insert(Material::default());
    let mut tracks = Vec::new();
    for i in [0, 1] {
        // Same base positions, different source morph offsets. They must not
        // share a rest allocation just because the base geometry happens to match.
        let mut mesh = MeshData::plane(1., 1.).unwrap();
        mesh.set_morph_targets(vec![MorphTarget {
            name: Some("lift".into()),
            position_deltas: vec![[0., 0., (i + 1) as f32 * 0.1]; mesh.vertices().len()],
            ..Default::default()
        }])
        .unwrap();
        let handle = stage.meshes.insert(mesh);
        let node = stage
            .scene
            .add_root(Node::new(format!("source-{i}")))
            .unwrap();
        stage.attach(node, handle, material).unwrap();
        tracks.push(MorphWeightTrack {
            target: node,
            times: &[0., 1.],
            target_count: 1,
            interpolation: Interpolation::Linear,
            values: &[0., 1.],
        });
    }
    let bytes = GlbExport::new(&stage)
        .animation("independent sources", None, tracks)
        .to_bytes()
        .unwrap();
    assert_eq!(tria::assets::load_glb(&bytes).unwrap().meshes.len(), 2);
    let mut imported = Imported::glb(&bytes).unwrap();
    imported
        .motion
        .sample_gpu(&mut imported.stage, 0, 0.5, Playback::Once)
        .unwrap();
    let frame = frame(&imported);
    assert_eq!(frame.draws.len(), 2);
    assert!(!Arc::ptr_eq(&frame.draws[0].mesh, &frame.draws[1].mesh));
    assert_ne!(
        frame.draws[0].mesh.morph_targets()[0].position_deltas,
        frame.draws[1].mesh.morph_targets()[0].position_deltas
    );
}

#[test]
fn failed_second_instance_gpu_switch_preserves_first_cpu_snapshot() {
    let bytes = fixture::glb(2, 12, 6);
    let mut model = Imported::glb(&bytes).unwrap();
    let nodes: Vec<_> = model
        .nodes
        .iter()
        .flatten()
        .copied()
        .filter(|&n| !model.stage.node_bindings(n).is_empty())
        .collect();
    let first = model.stage.node_bindings(nodes[0])[0];
    let second = model.stage.node_bindings(nodes[1])[0];
    model
        .motion
        .sample(&mut model.stage, 0, 0.75, Playback::Once)
        .unwrap();
    let before = model.stage.meshes.get(first.mesh).unwrap().clone();
    // A later destination becomes stale, so neither the earlier valid mesh nor
    // any palette, morph state or transform may be partially published.
    let poses = model.stage.scene.world_nodes().unwrap();
    model.stage.meshes.remove(second.mesh).unwrap();
    assert!(
        model
            .motion
            .sample_gpu(&mut model.stage, 0, 0.25, Playback::Once)
            .is_err()
    );
    assert!(Arc::ptr_eq(
        model.stage.meshes.get(first.mesh).unwrap(),
        &before
    ));
    assert_eq!(model.stage.node_bindings(nodes[0]), &[first]);
    assert!(model.stage.skin_palettes.is_empty());
    assert!(model.stage.node_morph_weights(nodes[0]).is_none());
    assert_eq!(model.stage.scene.world_nodes().unwrap(), poses);
}
