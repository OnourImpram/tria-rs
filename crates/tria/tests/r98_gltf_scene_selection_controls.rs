//! Genuine existing low-level selected scene and renderer default/first/implicit/variant controls.
#![cfg(feature = "assets")]
#[path = "support/r98_scene_selection_support.rs"]
mod support;
use support::*;
use tria::{
    Imported,
    assets::{self, AssetError, Limits},
};
#[test]
fn r98_existing_authored_scene_metadata_and_low_level_selection() {
    let mut calls = Vec::new();
    let p = assets::load_gltf_with_sampler_filters(
        json("external").as_bytes(),
        Limits::default(),
        |u| {
            calls.push(u.to_owned());
            resolve(u)
        },
    )
    .unwrap();
    assert_eq!(calls, [BIN_URI, IMAGE_URI]);
    verify_asset(&p);
    for (ordinal, order) in ORDERS.iter().enumerate() {
        let low = p.asset().instantiate_scene(ordinal).unwrap();
        assert_eq!(
            low.nodes.iter().filter(|v| v.is_some()).count(),
            order.len()
        );
        assert_eq!(
            low.scene
                .world_nodes()
                .unwrap()
                .iter()
                .map(|n| n.id)
                .collect::<Vec<_>>(),
            order
                .iter()
                .map(|&s| low.nodes[s].unwrap())
                .collect::<Vec<_>>()
        );
        assert_eq!(
            low.scene.roots(),
            ROOTS[ordinal]
                .iter()
                .map(|&s| low.nodes[s].unwrap())
                .collect::<Vec<_>>()
        );
    }
    let default = Imported::from_parsed_gltf(&p).unwrap();
    let h = compare(&default, 1, "default");
    let first = Imported::glb(&glb("glb_first")).unwrap();
    assert_ne!(h, compare(&first, 0, "first"));
    let implicit = Imported::glb(&glb("glb_implicit")).unwrap();
    check_layout(&implicit, IMPLICIT, &[0, 2, 3, 7]);
    let a = parse(json("implicit").as_bytes());
    assert_eq!(a.asset().scenes.len(), 1);
    assert_eq!(a.asset().default_scene, None);
    let explicit_empty = parse(json("ref2").as_bytes());
    let empty = Imported::from_parsed_gltf(&explicit_empty).unwrap();
    compare(&empty, 2, "empty-authored");
    println!(
        "R98_SCENE_CORE legacy metadata=repeat,repeat,empty default=1 first=0 implicit=8 empty=0 low_level=3"
    );
}
#[test]
fn r98_existing_resolver_limits_and_variant_are_unmodified() {
    let text = json("external");
    assert_eq!(
        assets::inspect_gltf_dependencies(text.as_bytes(), Limits::default()).unwrap(),
        [BIN_URI, IMAGE_URI]
    );
    let limits = Limits {
        max_file_bytes: text.len() - 1,
        ..Limits::default()
    };
    assert_eq!(
        assets::inspect_gltf_dependencies(text.as_bytes(), limits).unwrap_err(),
        AssetError::Limit("source bytes")
    );
    let mut calls = 0;
    assert_eq!(
        assets::load_gltf_with_sampler_filters(text.as_bytes(), limits, |_| {
            calls += 1;
            None
        })
        .unwrap_err(),
        AssetError::Limit("source bytes")
    );
    assert_eq!(calls, 0);
    for (tag, msg) in [
        ("bad_default", "default scene index"),
        ("bad_root", "scene root index, parent or duplicate"),
    ] {
        assert_eq!(
            assets::load_gltf_with_sampler_filters(json(tag).as_bytes(), Limits::default(), |u| {
                sidecar(u).map(std::borrow::Cow::Owned)
            })
            .unwrap_err(),
            AssetError::Invalid(msg)
        );
    }
    let variant = assets::load_gltf_with_material_variant(
        json("variant").as_bytes(),
        Limits::default(),
        0,
        |u| sidecar(u).map(std::borrow::Cow::Owned),
    )
    .unwrap();
    assert_eq!(variant.asset().default_scene, Some(1));
    assert_eq!(variant.asset().meshes[0].primitives[0].material, Some(1));
    let old = Imported::from_parsed_gltf(&variant).unwrap();
    assert_eq!(old.nodes.iter().filter(|v| v.is_some()).count(), 4);
    assert!(old.nodes[3].is_some() && old.nodes[0].is_none());
    println!(
        "R98_SCENE_CORE legacy-denials=source-bytes,default-scene,scene-root variant-default=1 resolver-order=buffer,image"
    );
}
