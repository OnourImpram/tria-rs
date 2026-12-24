//! One mesh may have static material primitives beside the actual morphing
//! primitives. Neither the importer nor the exporter may require dummy deltas.
#![cfg(feature = "assets")]

use std::sync::Arc;
use tria::{assets, export::GlbExport, prelude::*, render::Handle};

fn fixture(
    static_first: bool,
    static_targets: &str,
    mesh_weights: &str,
    node_weights: &str,
) -> Vec<u8> {
    let static_part = format!(r#"{{"attributes":{{"POSITION":0}},"material":0{static_targets}}}"#);
    let morph_part = r#"{"attributes":{"POSITION":1},"material":1,"targets":[{"POSITION":2}]}"#;
    let parts = if static_first {
        format!("{static_part},{morph_part}")
    } else {
        format!("{morph_part},{static_part}")
    };
    let json = r#"{
      "asset":{"version":"2.0"},"extensionsUsed":["KHR_materials_unlit"],
      "buffers":[{"byteLength":124}],
      "bufferViews":[
        {"buffer":0,"byteLength":36,"target":34962},
        {"buffer":0,"byteOffset":36,"byteLength":36,"target":34962},
        {"buffer":0,"byteOffset":72,"byteLength":36,"target":34962},
        {"buffer":0,"byteOffset":108,"byteLength":8},
        {"buffer":0,"byteOffset":116,"byteLength":8}],
      "accessors":[
        {"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.9,-0.6,0.25],"max":[-0.1,0.6,0.25]},
        {"bufferView":1,"componentType":5126,"count":3,"type":"VEC3","min":[0.1,-0.6,0.25],"max":[0.9,0.6,0.25]},
        {"bufferView":2,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[0,0.25,0]},
        {"bufferView":3,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]},
        {"bufferView":4,"componentType":5126,"count":2,"type":"SCALAR"},
        {"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[0,0,0]}],
      "materials":[
        {"extensions":{"KHR_materials_unlit":{}},"doubleSided":true,"pbrMetallicRoughness":{"baseColorFactor":[0,1,0,1]}},
        {"extensions":{"KHR_materials_unlit":{}},"doubleSided":true,"pbrMetallicRoughness":{"baseColorFactor":[1,0,0,1]}}],
      "meshes":[{"name":"Two materials","primitives":[PARTS],"extras":{"targetNames":["Lift"]}MESH_WEIGHTS}],
      "nodes":[{"name":"Animated mesh","mesh":0 NODE_WEIGHTS}],"scenes":[{"nodes":[0]}],"scene":0,
      "animations":[{"name":"Lift tip","samplers":[{"input":3,"output":4,"interpolation":"LINEAR"}],
        "channels":[{"sampler":0,"target":{"node":0,"path":"weights"}}]}]}"#
        .replace("PARTS", &parts)
        .replace("MESH_WEIGHTS", mesh_weights)
        .replace("NODE_WEIGHTS", node_weights);
    let mut json = json.into_bytes();
    json.resize(json.len().next_multiple_of(4), b' ');
    let floats = [
        -0.9_f32, -0.6, 0.25, -0.1, -0.6, 0.25, -0.5, 0.6, 0.25, 0.1, -0.6, 0.25, 0.9, -0.6, 0.25,
        0.5, 0.6, 0.25, 0., 0., 0., 0., 0., 0., 0., 0.25, 0., 0., 1., 0., 1.,
    ];
    let bin: Vec<_> = floats.into_iter().flat_map(f32::to_le_bytes).collect();
    assert_eq!(bin.len(), 124);
    let mut glb = b"glTF".to_vec();
    glb.extend(2_u32.to_le_bytes());
    glb.extend(((28 + json.len() + bin.len()) as u32).to_le_bytes());
    glb.extend((json.len() as u32).to_le_bytes());
    glb.extend(b"JSON");
    glb.extend(json);
    glb.extend((bin.len() as u32).to_le_bytes());
    glb.extend(b"BIN\0");
    glb.extend(bin);
    glb
}

fn frame(stage: &Stage) -> Frame {
    let mut frame = stage.frame(Mat4::IDENTITY, Vec3::Z * 2.).unwrap();
    frame.clear = [0.; 4];
    frame
}

fn render(stage: &Stage) -> SoftwareFramebuffer {
    let mut image = SoftwareFramebuffer::new(65, 49).unwrap();
    image.render(&frame(stage)).unwrap();
    image
}

fn handles(model: &Imported, static_first: bool) -> (Handle<MeshData>, Handle<MeshData>) {
    let node = model.nodes[0].unwrap();
    let bindings = model.stage.node_bindings(node);
    assert_eq!(bindings.len(), 2);
    let s = usize::from(!static_first);
    (bindings[s].mesh, bindings[1 - s].mesh)
}

#[test]
fn mixed_primitives_preserve_authored_defaults_and_animated_cpu_gpu_poses() {
    for static_first in [true, false] {
        for (mesh_weights, node_weights, expected_mesh, expected_node, initial) in [
            ("", "", 0.0, None, 0.0),
            (r#","weights":[0.25]"#, "", 0.25, None, 0.25),
            (
                r#","weights":[0.25]"#,
                r#","weights":[0.75]"#,
                0.25,
                Some(0.75),
                0.75,
            ),
        ] {
            let bytes = fixture(static_first, "", mesh_weights, node_weights);
            let asset = assets::load_glb(&bytes).unwrap();
            let s = usize::from(!static_first);
            let mesh = &asset.meshes[0];
            assert_eq!(mesh.weights, [expected_mesh]);
            assert_eq!(asset.nodes[0].weights, expected_node.map(|w| vec![w]));
            assert!(mesh.primitives[s].morph_targets.is_empty());
            assert!(mesh.primitives[s].mesh.morph_targets().is_empty());
            let shape = &mesh.primitives[1 - s];
            assert_eq!(shape.morph_targets.len(), 1);
            assert_eq!(shape.mesh.morph_targets()[0].name.as_deref(), Some("Lift"));

            let mut model = Imported::from_asset(&asset).unwrap();
            let (stationary, animated) = handles(&model, static_first);
            let static_arc = model.stage.meshes.get(stationary).unwrap().clone();
            let moving = model.stage.meshes.get(animated).unwrap();
            assert_eq!(moving.vertices()[2].position.y, 0.6 + 0.25 * initial);
            let equivalent = fixture(
                static_first,
                r#","targets":[{"POSITION":5}]"#,
                mesh_weights,
                node_weights,
            );
            let mut padded = Imported::glb(&equivalent).unwrap();
            assert!(render(&model.stage) == render(&padded.stage));
            assert!(render(&model.stage).pixels().contains(&[0, 255, 0, 255]));
            for time in [0.0, 0.5, 1.0, 0.25] {
                model
                    .motion
                    .sample(&mut model.stage, 0, time, Playback::Once)
                    .unwrap();
                padded
                    .motion
                    .sample(&mut padded.stage, 0, time, Playback::Once)
                    .unwrap();
                assert!(Arc::ptr_eq(
                    &static_arc,
                    model.stage.meshes.get(stationary).unwrap()
                ));
                assert_eq!(
                    model.stage.meshes.get(animated).unwrap().vertices()[2]
                        .position
                        .y,
                    0.6 + 0.25 * time
                );
                let cpu = render(&model.stage);
                assert!(cpu == render(&padded.stage));
                model
                    .motion
                    .sample_gpu(&mut model.stage, 0, time, Playback::Once)
                    .unwrap();
                assert!(Arc::ptr_eq(
                    &static_arc,
                    model.stage.meshes.get(stationary).unwrap()
                ));
                assert!(
                    model
                        .stage
                        .meshes
                        .get(stationary)
                        .unwrap()
                        .morph_targets()
                        .is_empty()
                );
                assert_eq!(
                    model.stage.meshes.get(animated).unwrap().vertices()[2]
                        .position
                        .y,
                    0.6
                );
                assert_eq!(
                    model.stage.node_morph_weights(model.nodes[0].unwrap()),
                    Some(&[time][..])
                );
                // The software reference evaluates GPU-rest draws too. This
                // tests the actual CPU/GPU-rest state transition, not an adapter.
                assert!(cpu == render(&model.stage));
            }
            model.motion.refresh(&mut model.stage).unwrap();
            assert_eq!(
                model.stage.meshes.get(animated).unwrap().vertices()[2]
                    .position
                    .y,
                0.6 + 0.25 * initial
            );
            assert!(Arc::ptr_eq(
                &static_arc,
                model.stage.meshes.get(stationary).unwrap()
            ));
        }
    }
}

#[test]
fn mixed_morph_glb_roundtrip_emits_legacy_padding_but_preserves_names_keys_and_pose() {
    for static_first in [true, false] {
        let bytes = fixture(
            static_first,
            "",
            r#","weights":[0.25]"#,
            r#","weights":[0.75]"#,
        );
        let asset = assets::load_glb(&bytes).unwrap();
        let mut imported = Imported::from_asset(&asset).unwrap();
        let initial = render(&imported.stage);
        // Seek the authored node's initial weight, maintaining unbaked streams.
        imported
            .motion
            .sample_gpu(&mut imported.stage, 0, 0.75, Playback::Once)
            .unwrap();
        let returned = GlbExport::new(&imported.stage)
            .asset_animation(&asset.animations[0], &imported.nodes)
            .unwrap()
            .to_bytes()
            .unwrap();
        let back = assets::load_glb(&returned).unwrap();
        let s = usize::from(!static_first);
        let primitives = &back.meshes[0].primitives;
        assert_eq!(primitives.len(), 2);
        // The current source draft permits omission, but the published
        // glTF 2.0.1 snapshot requires an equal count. The legacy-compatible
        // serialized static target is an implicit zero POSITION accessor.
        assert_eq!(primitives[s].morph_targets.len(), 1);
        assert_eq!(
            primitives[s].mesh.morph_targets()[0].position_deltas,
            vec![[0.; 3]; 3]
        );
        assert_eq!(
            primitives[1 - s].mesh.morph_targets()[0].name.as_deref(),
            Some("Lift")
        );
        let node = back.nodes.iter().find(|n| n.mesh.is_some()).unwrap();
        assert_eq!(node.weights.as_deref(), Some(&[0.75][..]));
        let original = asset.animations[0].morph_channels().next().unwrap();
        let new = back.animations[0].morph_channels().next().unwrap();
        assert_eq!(
            (new.target_count, new.times, new.values, new.interpolation),
            (
                original.target_count,
                original.times,
                original.values,
                original.interpolation
            )
        );
        assert_eq!(back.animations[0].name, "Lift tip");
        let mut reloaded = Imported::from_asset(&back).unwrap();
        assert!(render(&reloaded.stage) == initial);
        for time in [0.0, 0.25, 0.5, 1.0] {
            imported
                .motion
                .sample(&mut imported.stage, 0, time, Playback::Once)
                .unwrap();
            reloaded
                .motion
                .sample(&mut reloaded.stage, 0, time, Playback::Once)
                .unwrap();
            assert!(render(&imported.stage) == render(&reloaded.stage));
        }
    }
}

#[test]
fn mixed_native_authoring_draws_export_but_nonempty_target_counts_must_match() {
    let mut stage = Stage::default();
    let node = stage.scene.add_root(Node::new("material parts")).unwrap();
    let material = stage.materials.insert(Material::default());
    let static_mesh = MeshData::plane(1., 1.).unwrap();
    let mut animated_mesh = static_mesh.clone();
    animated_mesh
        .set_morph_targets(vec![MorphTarget {
            name: Some("Lift".into()),
            position_deltas: vec![[0., 0.25, 0.]; animated_mesh.vertices().len()],
            ..Default::default()
        }])
        .unwrap();
    let stationary = stage.meshes.insert(static_mesh.clone());
    let animated = stage.meshes.insert(animated_mesh);
    stage.attach(node, stationary, material).unwrap();
    stage.attach(node, animated, material).unwrap();
    stage.set_node_morph_weights(node, vec![0.25]);
    let exported = GlbExport::new(&stage).to_bytes().unwrap();
    let back = assets::load_glb(&exported).unwrap();
    assert_eq!(back.meshes[0].primitives[0].morph_targets.len(), 1);
    assert!(
        back.meshes[0].primitives[0].mesh.morph_targets()[0]
            .position_deltas
            .iter()
            .all(|delta| *delta == [0.; 3])
    );
    assert_eq!(back.meshes[0].primitives[1].morph_targets.len(), 1);
    let mut mismatch = static_mesh;
    mismatch
        .set_morph_targets(vec![MorphTarget::default(), MorphTarget::default()])
        .unwrap();
    stage.meshes.replace(stationary, mismatch);
    assert!(GlbExport::new(&stage).to_bytes().is_err());
}

#[test]
fn true_static_group_costs_no_dummy_morph_sample_budget_and_malformed_still_fails() {
    for static_first in [true, false] {
        let bytes = fixture(static_first, "", "", "");
        let exact = assets::Limits {
            // Three dynamic morph vertices, two animation times, two scalar
            // weight values. The targetless triangle adds no morph samples.
            max_samples: 7,
            max_vertices: 6,
            max_indices: 6,
            ..Default::default()
        };
        assert!(assets::load_gltf_with(&bytes, exact, |_| None).is_ok());
        for low in [
            assets::Limits {
                max_samples: 6,
                ..exact
            },
            assets::Limits {
                max_vertices: 5,
                ..exact
            },
            assets::Limits {
                max_indices: 5,
                ..exact
            },
        ] {
            assert!(matches!(
                assets::load_gltf_with(&bytes, low, |_| None),
                Err(assets::AssetError::Limit(_))
            ));
        }
        let padded = fixture(static_first, r#","targets":[{"POSITION":5}]"#, "", "");
        assert!(matches!(
            assets::load_gltf_with(&padded, exact, |_| None),
            Err(assets::AssetError::Limit(_))
        ));
        for bad in [
            fixture(static_first, r#","targets":[{},{}]"#, "", ""),
            fixture(static_first, "", r#","weights":[0.25,0.75]"#, ""),
            fixture(static_first, "", "", r#","weights":[0.25,0.75]"#),
        ] {
            assert!(matches!(
                assets::load_glb(&bad),
                Err(assets::AssetError::Invalid(_))
            ));
        }
    }
}
