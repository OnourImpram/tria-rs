//! Regression-first renderer-aware explicit authored ordinal. Only new APIs are missing on old source.
#![cfg(feature = "assets")]
#[path = "support/r98_scene_selection_support.rs"]
mod support;
use support::*;
use tria::{
    ImportError, Imported,
    assets::{self, AssetError, Limits},
};
// Keep one exact compile-missing site per new public symbol.
fn inspect(
    bytes: &[u8],
    limits: Limits,
    ordinal: usize,
) -> std::result::Result<Vec<String>, AssetError> {
    assets::inspect_gltf_dependencies_with_scene(bytes, limits, ordinal)
}
fn load<'a>(
    bytes: &'a [u8],
    limits: Limits,
    ordinal: usize,
    resolver: impl FnMut(&str) -> Option<std::borrow::Cow<'a, [u8]>>,
) -> std::result::Result<assets::ParsedGltf, AssetError> {
    assets::load_gltf_with_scene(bytes, limits, ordinal, resolver)
}
fn select(
    parsed: &assets::ParsedGltf,
    ordinal: usize,
) -> std::result::Result<Imported, ImportError> {
    Imported::from_parsed_gltf_scene(parsed, ordinal)
}
#[test]
fn r98_explicit_selected_renderer_gltf_and_glb_match_independent_reference() {
    let mut hashes = Vec::new();
    for ordinal in 0..3 {
        let text = json("external");
        let mut calls = Vec::new();
        let deps = inspect(text.as_bytes(), Limits::default(), ordinal).unwrap();
        assert_eq!(deps, [BIN_URI, IMAGE_URI]);
        let p = load(text.as_bytes(), Limits::default(), ordinal, |u| {
            calls.push(u.to_owned());
            resolve(u)
        })
        .unwrap();
        assert_eq!(calls, [BIN_URI, IMAGE_URI]);
        verify_asset(&p);
        let selected = select(&p, ordinal).unwrap();
        let f = compare(&selected, ordinal, "json");
        // Selected renderer import never rewrites authored default; omitted route remains scene 1.
        compare(&Imported::from_parsed_gltf(&p).unwrap(), 1, "still-default");
        verify_asset(&p);
        let binary = glb("glb");
        assert!(
            inspect(&binary, Limits::default(), ordinal)
                .unwrap()
                .is_empty()
        );
        let p = load(&binary, Limits::default(), ordinal, |_| {
            panic!("embedded has no sidecar")
        })
        .unwrap();
        let selected = select(&p, ordinal).unwrap();
        assert_eq!(compare(&selected, ordinal, "glb"), f);
        hashes.push(f);
    }
    assert_ne!(hashes[0], hashes[1]);
    assert_ne!(hashes[0], hashes[2]);
    assert_ne!(hashes[1], hashes[2]);
}
#[test]
fn r98_explicit_ordinal_before_resolver_and_legacy_source_caps() {
    let limits = Limits::default();
    for (tag, ord) in [
        ("external", 3),
        ("external", usize::MAX),
        ("implicit", 0),
        ("emptyarray", 0),
    ] {
        let mut reads = 0;
        assert_eq!(
            inspect(json(tag).as_bytes(), limits, ord).unwrap_err(),
            AssetError::Invalid("scene index")
        );
        assert_eq!(
            load(json(tag).as_bytes(), limits, ord, |_| {
                reads += 1;
                None
            })
            .unwrap_err(),
            AssetError::Invalid("scene index")
        );
        assert_eq!(reads, 0);
        let p = parse(json(tag).as_bytes());
        assert!(matches!(
            select(&p, ord),
            Err(ImportError::Asset(AssetError::Invalid("scene index")))
        ));
    }
    for tag in ["glb_implicit", "glb_emptyarray"] {
        let b = glb(tag);
        let mut reads = 0;
        assert_eq!(
            inspect(&b, limits, 0).unwrap_err(),
            AssetError::Invalid("scene index")
        );
        assert_eq!(
            load(&b, limits, 0, |_| {
                reads += 1;
                None
            })
            .unwrap_err(),
            AssetError::Invalid("scene index")
        );
        assert_eq!(reads, 0);
    }
    let text = json("external");
    let cap = Limits {
        max_file_bytes: text.len(),
        ..limits
    };
    assert_eq!(
        inspect(text.as_bytes(), cap, 0).unwrap(),
        [BIN_URI, IMAGE_URI]
    );
    let small = Limits {
        max_file_bytes: text.len() - 1,
        ..limits
    };
    let mut reads = 0;
    assert_eq!(
        inspect(text.as_bytes(), small, 0).unwrap_err(),
        AssetError::Limit("source bytes")
    );
    assert_eq!(
        load(text.as_bytes(), small, 0, |_| {
            reads += 1;
            None
        })
        .unwrap_err(),
        AssetError::Limit("source bytes")
    );
    assert_eq!(reads, 0);
    let glb_side = glb("glb_external");
    assert_eq!(inspect(&glb_side, limits, 0).unwrap(), [IMAGE_URI]);
    let mut seen = Vec::new();
    let p = load(&glb_side, limits, 0, |u| {
        seen.push(u.to_owned());
        resolve(u)
    })
    .unwrap();
    assert_eq!(seen, [IMAGE_URI]);
    compare(&select(&p, 0).unwrap(), 0, "glb-sidecar");
    println!("R98_SCENE_CORE denials=6 ordinal-first=true limit-exact=true glb-sidecar=image-only");
}
#[test]
fn r98_explicit_scene_and_active_material_variant_are_distinct_selectors() {
    let p = assets::load_gltf_with_material_variant(
        json("variant").as_bytes(),
        Limits::default(),
        0,
        |u| sidecar(u).map(std::borrow::Cow::Owned),
    )
    .unwrap();
    assert!(matches!(
        select(&p, 0),
        Err(ImportError::Asset(AssetError::Invalid(
            "scene selection with material variant"
        )))
    ));
    let original = Imported::from_parsed_gltf(&p).unwrap();
    assert!(original.nodes[3].is_some() && original.nodes[0].is_none());
    verify_asset(&p);
    let p = load(json("variant").as_bytes(), Limits::default(), 0, |u| {
        sidecar(u).map(std::borrow::Cow::Owned)
    })
    .unwrap();
    assert_eq!(p.asset().meshes[0].primitives[0].material, Some(0));
    compare(&select(&p, 0).unwrap(), 0, "core-material-not-variant");
    println!("R98_SCENE_CORE active-variant-combo=denied core-material-preserved=true");
}
