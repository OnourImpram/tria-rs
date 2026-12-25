//! Authored glTF with one shared morph animation on an EXT_mesh_gpu_instancing
//! node, not independent per-instance animation. No third-party fixture.
#![cfg(feature = "assets")]

use tria::animation::Interpolation;
use tria::assets::{Asset, AssetError, Limits, load_gltf, load_gltf_with};
use tria::prelude::*;

// Exact 148-byte little-endian data URI: three positions/normals, one
// POSITION morph deltas, two instance translations, two times/weights.
// One ordinary peer uses the same mesh and its independent node weights.
const FIXTURE: &str = r#"{"asset":{"version":"2.0"},"extensionsUsed":["EXT_mesh_gpu_instancing"],"extensionsRequired":["EXT_mesh_gpu_instancing"],"buffers":[{"byteLength":148,"uri":"data:application/octet-stream;base64,AAAAvwAAAAAAAAAAAAAAPwAAAAAAAAAAAAAAAAAAgD8AAAAAAAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAgD8AAAAAAAAAwAAAAAAAAAAAAAAAQAAAAAAAAAAAAAAAAAAAgD8AAIA+AACAPw=="}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36},{"buffer":0,"byteOffset":36,"byteLength":36},{"buffer":0,"byteOffset":72,"byteLength":36},{"buffer":0,"byteOffset":108,"byteLength":24},{"buffer":0,"byteOffset":132,"byteLength":8},{"buffer":0,"byteOffset":140,"byteLength":8}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.5,0,0],"max":[0.5,1,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[0,1,0]},{"bufferView":3,"componentType":5126,"count":2,"type":"VEC3"},{"bufferView":4,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]},{"bufferView":5,"componentType":5126,"count":2,"type":"SCALAR"}],"meshes":[{"name":"Shared lift","weights":[0.25],"extras":{"targetNames":["lift"]},"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"targets":[{"POSITION":2}]}]}],"nodes":[{"name":"Two shared morph instances","mesh":0,"extensions":{"EXT_mesh_gpu_instancing":{"attributes":{"TRANSLATION":3}}}},{"name":"Ordinary independent peer","mesh":0,"translation":[0,0,-2],"weights":[0.4]}],"scenes":[{"nodes":[0,1]}],"scene":0,"animations":[{"name":"Shared lift","samplers":[{"input":4,"output":5,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":0,"path":"weights"}}]}]}"#;

fn asset() -> Asset {
    let parsed = load_gltf(FIXTURE.as_bytes()).expect("valid shared morph EXT fixture");
    assert_eq!(parsed.meshes.len(), 1);
    assert_eq!(parsed.meshes[0].weights, [0.25]);
    let primitive = &parsed.meshes[0].primitives[0];
    assert_eq!(primitive.mesh.vertices().len(), 3);
    assert_eq!(primitive.mesh.triangle_count(), 1);
    assert_eq!(primitive.mesh.vertices()[2].position, Vec3::new(0., 1., 0.));
    assert_eq!(
        primitive.morph_targets[0].positions.as_ref().unwrap()[2],
        Vec3::Y
    );
    assert_eq!(parsed.nodes.len(), 4);
    // The importer expands EXT into children and removes the parent's draw.
    assert_eq!(parsed.nodes[0].mesh, None);
    assert_eq!(parsed.nodes[0].children, [2, 3]);
    assert_eq!(parsed.nodes[1].mesh, Some(0));
    assert_eq!(parsed.nodes[1].weights.as_deref(), Some(&[0.4][..]));
    for (index, translation) in [(2, -2.), (3, 2.)] {
        assert_eq!(parsed.nodes[index].mesh, Some(0));
        assert_eq!(
            parsed.nodes[index].transform.translation(),
            Vec3::new(translation, 0., 0.)
        );
        assert!(parsed.nodes[index].weights.is_none());
        assert!(parsed.nodes[index].skin.is_none());
    }
    assert_eq!(parsed.animations.len(), 1);
    assert_eq!(parsed.animations[0].duration, 1.);
    parsed
}

fn assert_ordinary_channel(parsed: &Asset, target: usize) {
    let animation = &parsed.animations[0];
    for (time, weight) in [(1., 1.), (0.5, 0.625), (0., 0.25)] {
        assert_eq!(
            animation.weights(target, time).unwrap(),
            Some(vec![weight]),
            "source-authored weights channel must sample before checking instances"
        );
    }
    let mut channels = animation.morph_channels();
    let channel = channels.next().expect("original authored morph channel");
    assert_eq!(channel.node, target);
    assert_eq!(channel.times, &[0., 1.]);
    assert_eq!(channel.values, &[0.25, 1.]);
    assert_eq!(channel.target_count, 1);
    assert_eq!(channel.interpolation, Interpolation::Linear);
    assert!(
        channels.next().is_none(),
        "retain exactly the authored channel"
    );
}

fn imported(parsed: &Asset) -> Imported {
    let model = Imported::from_asset(parsed).expect("valid fixture adopts to stage");
    assert_eq!(model.nodes.len(), 4);
    let parent = model.nodes[0].expect("authored instancing parent");
    assert!(model.stage.node_bindings(parent).is_empty());
    for index in [1, 2, 3] {
        let node = model.nodes[index].expect("mesh node in stage");
        assert_eq!(model.stage.node_bindings(node).len(), 1);
    }
    assert_eq!(model.motion.clips().next(), Some(("Shared lift", 1.)));
    assert_eq!(child_tips(&model), [1.25, 1.25]);
    assert_tip(&model, 1, 1.4);
    model
}

fn tip(model: &Imported, index: usize) -> f32 {
    let node = model.nodes[index].unwrap();
    let binding = &model.stage.node_bindings(node)[0];
    model.stage.meshes.get(binding.mesh).unwrap().vertices()[2]
        .position
        .y
}

fn child_tips(model: &Imported) -> [f32; 2] {
    [tip(model, 2), tip(model, 3)]
}

fn assert_tip(model: &Imported, index: usize, expected: f32) {
    let got = tip(model, index);
    assert!(
        (got - expected).abs() < 1e-6,
        "node {index}: expected tip {expected}, got {got}"
    );
}

fn gpu_weight(model: &Imported, index: usize) -> f32 {
    let node = model.nodes[index].unwrap();
    let weights = model
        .stage
        .node_morph_weights(node)
        .expect("native GPU-mode sample must emit morph weights");
    assert_eq!(weights.len(), 1);
    weights[0]
}

fn child_gpu_weights(model: &Imported) -> [f32; 2] {
    [gpu_weight(model, 2), gpu_weight(model, 3)]
}

#[test]
fn r33_control_instanced_morph_fixture_graph_original_channel_and_rest() {
    let parsed = asset();
    assert_ordinary_channel(&parsed, 0);
    assert_eq!(parsed.animations[0].weights(1, 1.).unwrap(), None);
    imported(&parsed);

    // Exact input without animation still expands the same static rest mesh.
    let (prefix, _) = FIXTURE.rsplit_once(",\"animations\":").unwrap();
    let static_document = format!("{prefix}}}");
    let unanimated = load_gltf(static_document.as_bytes()).unwrap();
    assert!(unanimated.animations.is_empty());
    let static_model = Imported::from_asset(&unanimated).unwrap();
    assert_eq!(child_tips(&static_model), [1.25, 1.25]);
    assert_tip(&static_model, 1, 1.4);
}

#[test]
fn r33_control_ordinary_node_weights_animation_does_not_animate_instances() {
    let before = r#""target":{"node":0,"path":"weights"}"#;
    let after = r#""target":{"node":1,"path":"weights"}"#;
    assert_eq!(FIXTURE.matches(before).count(), 1);
    let document = FIXTURE.replacen(before, after, 1);
    let parsed = load_gltf(document.as_bytes()).unwrap();
    assert_ordinary_channel(&parsed, 1);
    assert_eq!(parsed.animations[0].weights(0, 1.).unwrap(), None);
    let mut model = imported(&parsed);
    for (time, weight) in [(1., 1.), (0.5, 0.625), (0., 0.25)] {
        model
            .motion
            .sample(&mut model.stage, 0, time, Playback::Once)
            .unwrap();
        assert_eq!(child_tips(&model), [1.25, 1.25]);
        assert_tip(&model, 1, 1. + weight);
    }
    model
        .motion
        .sample_gpu(&mut model.stage, 0, 1., Playback::Once)
        .unwrap();
    assert_eq!(child_gpu_weights(&model), [0.25, 0.25]);
    assert_eq!(gpu_weight(&model, 1), 1.);
}

#[test]
fn r33_control_shared_instance_morph_declared_budget_and_known_override_boundary() {
    let limits = Limits {
        max_buffer_bytes: 148,
        max_vertices: 3,
        max_indices: 3,
        max_samples: 7, // 3 morph vertices + 2 input times + 2 weight values
        ..Limits::default()
    };
    let check = |limits| {
        load_gltf_with(FIXTURE.as_bytes(), limits, |_| {
            panic!("self-contained fixture must not call external resolver")
        })
    };
    assert_ordinary_channel(&check(limits).unwrap(), 0);
    assert_eq!(
        check(Limits {
            max_samples: 6,
            ..limits
        })
        .unwrap_err(),
        AssetError::Limit("animation samples")
    );
    assert_eq!(
        check(Limits {
            max_buffer_bytes: 147,
            ..limits
        })
        .unwrap_err(),
        AssetError::Limit("decoded resource bytes")
    );

    // R34 preserved the authored shared animation but rejected an explicit
    // node-wide rest override. R59 also preserves that initial weight without
    // changing the mesh default, original animation channel, or ordinary peer.
    let marker = r#""name":"Two shared morph instances","mesh":0,"extensions":"#;
    let override_marker =
        r#""name":"Two shared morph instances","mesh":0,"weights":[0.75],"extensions":"#;
    assert_eq!(FIXTURE.matches(marker).count(), 1);
    let override_document = FIXTURE.replacen(marker, override_marker, 1);
    let override_asset = load_gltf(override_document.as_bytes()).unwrap();
    assert_eq!(override_asset.meshes[0].weights, [0.25]);
    assert!(override_asset.nodes[0].weights.is_none());
    for child in [2, 3] {
        assert_eq!(
            override_asset.nodes[child].weights.as_deref(),
            Some(&[0.75][..])
        );
    }
    assert_ordinary_channel(&override_asset, 0);
    let model = Imported::from_asset(&override_asset).unwrap();
    assert_eq!(child_tips(&model), [1.75, 1.75]);
    assert_tip(&model, 1, 1.4);

    // A targetless ordinary EXT mesh remains valid with no override, but
    // an explicit empty node.weights is not valid and must stay rejected.
    let (prefix, _) = FIXTURE.rsplit_once(",\"animations\":").unwrap();
    let mut targetless = format!("{prefix}}}");
    for field in [
        r#""weights":[0.25],"#,
        r#""extras":{"targetNames":["lift"]},"#,
        r#","targets":[{"POSITION":2}]"#,
        r#","weights":[0.4]"#,
    ] {
        assert_eq!(targetless.matches(field).count(), 1);
        targetless = targetless.replacen(field, "", 1);
    }
    let without_override = load_gltf(targetless.as_bytes()).unwrap();
    assert!(without_override.meshes[0].weights.is_empty());
    assert_eq!(without_override.nodes[0].children, [2, 3]);
    let malformed = targetless.replacen(
        marker,
        r#""name":"Two shared morph instances","mesh":0,"weights":[],"extensions":"#,
        1,
    );
    assert_ne!(targetless, malformed);
    assert_eq!(
        load_gltf(malformed.as_bytes()).unwrap_err(),
        AssetError::Invalid("node morph weight count or value")
    );
}

#[test]
fn r34_desired_instanced_shared_morph_children_resolve_source_animation() {
    let parsed = asset();
    assert_ordinary_channel(&parsed, 0);
    let animation = &parsed.animations[0];
    assert_eq!(animation.weights(1, 1.).unwrap(), None);
    // First check the terminal value so a failure proves a meaningful pose loss.
    for (time, weight) in [(1., 1.), (0.5, 0.625), (0., 0.25)] {
        assert_eq!(
            [
                animation.weights(2, time).unwrap(),
                animation.weights(3, time).unwrap(),
            ],
            [Some(vec![weight]), Some(vec![weight])],
            "R34_SHARED_ALIAS_CHILDREN: generated children must resolve accepted source weight channel at {time}"
        );
    }
}

#[test]
fn r34_desired_instanced_shared_morph_cpu_deforms_both_children_not_peer() {
    let parsed = asset();
    assert_ordinary_channel(&parsed, 0);
    let mut model = imported(&parsed);
    for (time, expected) in [(1., 2.), (0.5, 1.625), (0., 1.25), (1., 2.)] {
        model
            .motion
            .sample(&mut model.stage, 0, time, Playback::Once)
            .expect("accepted shared morph animation must sample in CPU mode");
        assert_tip(&model, 1, 1.4);
        assert_eq!(
            child_tips(&model),
            [expected, expected],
            "R34_SHARED_CPU_CHILDREN: shared animated tips must change together at {time}"
        );
    }
}

#[test]
fn r34_desired_instanced_shared_morph_gpu_mode_emits_both_child_weights() {
    let parsed = asset();
    assert_ordinary_channel(&parsed, 0);
    let mut model = imported(&parsed);
    for (time, weight) in [(1., 1.), (0.5, 0.625), (0., 0.25)] {
        model
            .motion
            .sample_gpu(&mut model.stage, 0, time, Playback::Once)
            .expect("accepted shared morph animation must sample in native GPU mode");
        assert_eq!(child_tips(&model), [1., 1.]); // retained rest vertices
        assert_tip(&model, 1, 1.);
        assert_eq!(gpu_weight(&model, 1), 0.4);
        assert_eq!(
            child_gpu_weights(&model),
            [weight, weight],
            "R34_SHARED_GPU_CHILDREN: native GPU-mode child weights must follow accepted shared channel at {time}"
        );
    }
    // Switching back to baked CPU vertices should not accumulate previous samples.
    model
        .motion
        .sample(&mut model.stage, 0, 0.5, Playback::Once)
        .unwrap();
    assert_eq!(child_tips(&model), [1.625, 1.625]);
    assert_tip(&model, 1, 1.4);
}

#[test]
fn r34_control_shared_morph_ranges_gaps_and_clip_switches() {
    // Two animated EXT parents use the same authored mesh and key accessors.
    // An ordinary morphed peer and a non-morphed instanced group between
    // their generated ranges must never pick up either animation.
    let document = r#"{"asset":{"version":"2.0"},"extensionsUsed":["EXT_mesh_gpu_instancing"],"extensionsRequired":["EXT_mesh_gpu_instancing"],"buffers":[{"byteLength":148,"uri":"data:application/octet-stream;base64,AAAAvwAAAAAAAAAAAAAAPwAAAAAAAAAAAAAAAAAAgD8AAAAAAAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAgD8AAAAAAAAAwAAAAAAAAAAAAAAAQAAAAAAAAAAAAAAAAAAAgD8AAIA+AACAPw=="}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36},{"buffer":0,"byteOffset":36,"byteLength":36},{"buffer":0,"byteOffset":72,"byteLength":36},{"buffer":0,"byteOffset":108,"byteLength":24},{"buffer":0,"byteOffset":132,"byteLength":8},{"buffer":0,"byteOffset":140,"byteLength":8}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.5,0,0],"max":[0.5,1,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[0,1,0]},{"bufferView":3,"componentType":5126,"count":2,"type":"VEC3"},{"bufferView":4,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]},{"bufferView":5,"componentType":5126,"count":2,"type":"SCALAR"}],"meshes":[{"name":"Shared lift","weights":[0.25],"extras":{"targetNames":["lift"]},"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"targets":[{"POSITION":2}]}]},{"name":"Static gap","primitives":[{"attributes":{"POSITION":0,"NORMAL":1}}]}],"nodes":[{"name":"Two shared morph instances","mesh":0,"extensions":{"EXT_mesh_gpu_instancing":{"attributes":{"TRANSLATION":3}}}},{"name":"Ordinary independent peer","mesh":0,"translation":[0,0,-2],"weights":[0.4]},{"name":"Static gap parent","mesh":1,"extensions":{"EXT_mesh_gpu_instancing":{"attributes":{"TRANSLATION":3}}}},{"name":"Second shared morph parent","mesh":0,"extensions":{"EXT_mesh_gpu_instancing":{"attributes":{"TRANSLATION":3}}}}],"scenes":[{"nodes":[0,1,2,3]}],"scene":0,"animations":[{"name":"Shared lift","samplers":[{"input":4,"output":5,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":0,"path":"weights"}}]},{"name":"Second shared lift","samplers":[{"input":4,"output":5,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":3,"path":"weights"}}]}]}"#;
    let parsed = load_gltf_with(
        document.as_bytes(),
        Limits {
            max_buffer_bytes: 148,
            max_vertices: 6,
            max_indices: 6,
            max_samples: 11, // one morph stream + two separate 2+2 authored key sets
            ..Limits::default()
        },
        |_| panic!("self-contained fixture must not call external resolver"),
    )
    .unwrap();
    assert_eq!(parsed.nodes.len(), 10);
    assert_eq!(parsed.nodes[0].children, [4, 5]);
    assert_eq!(parsed.nodes[2].children, [6, 7]);
    assert_eq!(parsed.nodes[3].children, [8, 9]);
    let mut model = Imported::from_asset(&parsed).unwrap();

    for (clip, source, active, inactive) in [(0, 0, [4, 5], [8, 9]), (1, 3, [8, 9], [4, 5])] {
        let animation = &parsed.animations[clip];
        let cloned = animation.clone();
        let mut channels = animation.morph_channels();
        assert_eq!(channels.next().unwrap().node, source);
        assert!(channels.next().is_none());
        assert_eq!(animation.weights(source, 1.).unwrap(), Some(vec![1.]));
        for child in active {
            assert_eq!(animation.weights(child, 1.).unwrap(), Some(vec![1.]));
            assert_eq!(cloned.weights(child, 0.5).unwrap(), Some(vec![0.625]));
        }
        for other in [1, 6, 7, inactive[0], inactive[1]] {
            assert_eq!(animation.weights(other, 1.).unwrap(), None);
        }
        model
            .motion
            .sample(&mut model.stage, clip, 1., Playback::Once)
            .unwrap();
        for child in active {
            assert_tip(&model, child, 2.);
        }
        for child in inactive {
            assert_tip(&model, child, 1.25);
        }
        assert_tip(&model, 1, 1.4);
        for gap in [6, 7] {
            assert_tip(&model, gap, 1.);
        }

        model
            .motion
            .sample_gpu(&mut model.stage, clip, 1., Playback::Once)
            .unwrap();
        for child in active {
            assert_eq!(gpu_weight(&model, child), 1.);
        }
        for child in inactive {
            assert_eq!(gpu_weight(&model, child), 0.25);
        }
        assert_eq!(gpu_weight(&model, 1), 0.4);
        for gap in [6, 7] {
            let node = model.nodes[gap].unwrap();
            assert!(model.stage.node_morph_weights(node).is_none());
        }
    }
}

#[test]
fn r34_control_shared_morph_implicit_zero_mesh_defaults() {
    let marker = r#""weights":[0.25],"#;
    assert_eq!(FIXTURE.matches(marker).count(), 1);
    let document = FIXTURE.replacen(marker, "", 1);
    let parsed = load_gltf(document.as_bytes()).unwrap();
    assert_eq!(parsed.meshes[0].weights, [0.]);
    assert_ordinary_channel(&parsed, 0);
    assert_eq!(parsed.nodes[0].children, [2, 3]);
    let mut model = Imported::from_asset(&parsed).unwrap();
    assert_eq!(child_tips(&model), [1., 1.]);
    assert_tip(&model, 1, 1.4);

    model
        .motion
        .sample(&mut model.stage, 0, 1., Playback::Once)
        .unwrap();
    assert_eq!(child_tips(&model), [2., 2.]);
    assert_tip(&model, 1, 1.4);
    model
        .motion
        .sample_gpu(&mut model.stage, 0, 0.5, Playback::Once)
        .unwrap();
    assert_eq!(child_gpu_weights(&model), [0.625, 0.625]);
    assert_eq!(gpu_weight(&model, 1), 0.4);
}
