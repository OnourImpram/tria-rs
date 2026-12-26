//! Healthy existing metadata, animated hierarchy, and explicit snapshot controls.
#![cfg(feature = "assets")]

mod r67_authored_camera_support;
use r67_authored_camera_support as s;
use tria::{assets::GltfCameraProjection, export::GlbExport, prelude::*};

#[test]
fn r67_legacy_authored_camera_metadata_and_plain_export() {
    let (source, bank) = s::fixture();
    s::capture("source.gltf", &source);
    s::capture("camera.bin", &bank);
    let parsed = s::input();
    let model = Imported::from_parsed_gltf(&parsed).unwrap();
    s::check_source(&parsed, &model);
    println!(
        "R67_CAMERA_PRIOR metadata=4 source_bindings=5 selected_bindings=4 shared_definition=true optional_projection=true signed=true names_exact=true"
    );
    let bytes = s::plain(&parsed, &model);
    assert_eq!(s::plain(&parsed, &model), bytes);
    s::capture("legacy-plain.glb", &bytes);
    let reopened = s::parse(&bytes);
    assert!(reopened.cameras().is_empty());
    assert!(reopened.camera_bindings().is_empty());
    assert!(
        !reopened
            .asset()
            .nodes
            .iter()
            .any(|n| n.name == "Alternate view")
    );
    let mut live = Imported::from_parsed_gltf(&reopened).unwrap();
    s::check_hierarchy(&reopened, &live);
    s::check_motion(&reopened, &mut live);
    println!(
        "R67_CAMERA_PRIOR ordinary_camera_count=0 ordinary_camera_bindings=0 hierarchy=true mesh=true animation=true deterministic=true selected_scene_only=true"
    );
}

#[test]
fn r67_legacy_explicit_snapshot_last_wins() {
    let parsed = s::input();
    let model = Imported::from_parsed_gltf(&parsed).unwrap();
    let (p, o) = s::snapshots();
    let perspective = GlbExport::new(&model.stage)
        .orthographic_camera(o)
        .camera(p)
        .to_bytes()
        .unwrap();
    let orthographic = GlbExport::new(&model.stage)
        .camera(p)
        .orthographic_camera(o)
        .to_bytes()
        .unwrap();
    for (bytes, name, expected) in [
        (
            perspective,
            "legacy-perspective.glb",
            GltfCameraProjection::Perspective {
                aspect_ratio: Some(1.25),
                yfov: 0.9,
                znear: 0.2,
                zfar: Some(35.),
            },
        ),
        (
            orthographic,
            "legacy-orthographic.glb",
            GltfCameraProjection::Orthographic {
                xmag: 3.,
                ymag: 2.,
                znear: 0.,
                zfar: 30.,
            },
        ),
    ] {
        s::capture(name, &bytes);
        let p = s::parse(&bytes);
        assert_eq!(p.cameras().len(), 1);
        assert_eq!(p.cameras()[0].projection, expected);
        assert_eq!(p.camera_bindings().len(), 1);
        let b = p.camera_bindings()[0];
        assert_eq!(b.camera_index, 0);
        assert_eq!(p.asset().nodes[b.source_node].name, "camera");
        let live = Imported::from_parsed_gltf(&p).unwrap();
        s::check_hierarchy(&p, &live);
        assert!(
            live.stage
                .scene
                .node(live.nodes[b.source_node].unwrap())
                .unwrap()
                .parent()
                .is_none()
        );
    }
    println!(
        "R67_CAMERA_PRIOR explicit_last_wins=true perspective_count=1 orthographic_count=1 snapshot_root=true hierarchy=true"
    );
}
