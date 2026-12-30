//! Regression-first raw asset-only selectors and genuine native resolver path.
use super::r98_scene_selection_controls::*;
use super::*;
// Keep one primary missing-method observation per raw/API symbol.
fn json_deps(e: &TriaEngine, text: &str, ordinal: u32) -> Result<Vec<String>> {
    e.gltf_scene_dependency_names(text, ordinal)
}
fn glb_deps(e: &TriaEngine, bytes: &[u8], ordinal: u32) -> Result<Vec<String>> {
    e.glb_scene_dependency_names(bytes, ordinal)
}
fn selected(
    e: &mut TriaEngine,
    bytes: &[u8],
    name: &str,
    lights: bool,
    ordinal: u32,
    resolver: impl FnMut(&str) -> Option<Vec<u8>>,
) -> Result<u32> {
    e.gltf_bytes_from_scene(bytes, name, lights, ordinal, resolver)
}
#[test]
fn r98_raw_selected_disjoint_public_routes_and_native_resolver() {
    // Native cannot invoke wasm-bindgen's JS Files.get. These exact public function
    // types compile here; actual execution of both complete public load routes is in WASM JS.
    let _: fn(&mut TriaEngine, &str, &Files, &str, bool, u32) -> Result<u32> =
        TriaEngine::load_gltf_scene;
    type LoadGlbScene = fn(&mut TriaEngine, &[u8], &Files, &str, bool, u32) -> Result<u32>;
    let _: LoadGlbScene = TriaEngine::load_glb_scene;
    let mut hashes = Vec::new();
    for ordinal in 0..3_u32 {
        let mut e = engine();
        assert_eq!(
            json_deps(&e, json("external"), ordinal).unwrap(),
            [BIN_URI, IMAGE_URI]
        );
        let mut reads = Vec::new();
        let model = selected(
            &mut e,
            json("external").as_bytes(),
            "selected",
            false,
            ordinal,
            |u| {
                reads.push(u.to_owned());
                sidecar(u)
            },
        )
        .unwrap();
        assert_eq!(reads, [BIN_URI, IMAGE_URI]);
        let h = compare(&mut e, model, ordinal as usize, "json");
        let b = glb("glb");
        let mut e = engine();
        assert!(glb_deps(&e, &b, ordinal).unwrap().is_empty());
        let model = selected(&mut e, &b, "selected", false, ordinal, |_| {
            panic!("embedded no resolver")
        })
        .unwrap();
        assert_eq!(compare(&mut e, model, ordinal as usize, "glb"), h);
        hashes.push(h);
    }
    assert_ne!(hashes[0], hashes[1]);
    assert_ne!(hashes[0], hashes[2]);
    assert_ne!(hashes[1], hashes[2]);
}
#[test]
fn r98_raw_preflight_invalid_ordinal_before_resolver_and_ids() {
    let mut e = engine();
    let trs = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0];
    let marker = e
        .add_node("untouched", None, None, None, &trs, true)
        .unwrap();
    let picture = e.render_cpu().unwrap();
    let before = (
        e.export_scene_json().unwrap(),
        e.telemetry_json(),
        e.stage.scene.revision(),
        e.nodes.len(),
        e.models.len(),
        e.geometries.len(),
        e.materials.len(),
        e.textures.len(),
    );
    let mut reads = 0;
    for (tag, ord) in [
        ("external", 3),
        ("external", u32::MAX),
        ("implicit", 0),
        ("emptyarray", 0),
    ] {
        let text = json(tag);
        assert_eq!(
            json_deps(&e, text, ord).unwrap_err().0,
            "invalid asset: scene index"
        );
        assert_eq!(
            selected(&mut e, text.as_bytes(), "denied", false, ord, |_| {
                reads += 1;
                None
            })
            .unwrap_err()
            .0,
            "invalid asset: scene index"
        );
    }
    for tag in ["glb_implicit", "glb_emptyarray"] {
        let bytes = glb(tag);
        assert_eq!(
            glb_deps(&e, &bytes, 0).unwrap_err().0,
            "invalid asset: scene index"
        );
        assert_eq!(
            selected(&mut e, &bytes, "denied", false, 0, |_| {
                reads += 1;
                None
            })
            .unwrap_err()
            .0,
            "invalid asset: scene index"
        );
    }
    assert!(
        glb_deps(&e, json("external").as_bytes(), 0)
            .unwrap_err()
            .0
            .contains("GLB magic")
    );
    assert_eq!(reads, 0);
    assert_eq!(
        (
            e.export_scene_json().unwrap(),
            e.telemetry_json(),
            e.stage.scene.revision(),
            e.nodes.len(),
            e.models.len(),
            e.geometries.len(),
            e.materials.len(),
            e.textures.len()
        ),
        before
    );
    assert_eq!(e.render_cpu().unwrap(), picture);
    let next = e.add_node("next", None, None, None, &trs, true).unwrap();
    assert_eq!(next, marker + 1);
    e.remove_node(next).unwrap();
    e.remove_node(marker).unwrap();
    let id = selected(
        &mut e,
        json("external").as_bytes(),
        "selected",
        false,
        0,
        sidecar,
    )
    .unwrap();
    assert_eq!(id, 0);
    assert_eq!(e.model_root(id).unwrap(), next + 1);
    check(&e, id, ORDERS[0], ROOTS[0]);
    let root = e.model_root(id).unwrap();
    let child = e.node_children(Some(root)).unwrap()[0];
    assert_eq!(e.node_geometries(child).unwrap()[0], 0);
    assert_eq!(e.node_materials(child).unwrap()[0], 0);
    println!("R98_SCENE_RAW typed=7 resolver=0 state-and-next-ids-preserved=true");
}
#[test]
fn r98_raw_selected_models_independent_remove_survivor() {
    let mut e = engine();
    let b = glb("glb_external");
    assert_eq!(glb_deps(&e, &b, 0).unwrap(), [IMAGE_URI]);
    let mut asks = Vec::new();
    let left = selected(&mut e, &b, "left", false, 0, |u| {
        asks.push(u.to_owned());
        sidecar(u)
    })
    .unwrap();
    assert_eq!(asks, [IMAGE_URI]);
    let right = selected(&mut e, &b, "right", false, 1, sidecar).unwrap();
    let l = check(&e, left, ORDERS[0], ROOTS[0]);
    let r = check(&e, right, ORDERS[1], ROOTS[1]);
    let lg = e.node_geometries(l[0]).unwrap();
    let rg = e.node_geometries(r[3]).unwrap();
    let lm = e.node_materials(l[0]).unwrap();
    let rm = e.node_materials(r[3]).unwrap();
    assert_ne!(lg, rg);
    assert_ne!(lm, rm);
    e.remove_node(e.model_root(left).unwrap()).unwrap();
    assert!(e.models.get(left).is_err());
    assert!(e.node_name(l[0]).is_err());
    assert!(e.geometries.get(lg[0]).is_err());
    assert!(e.materials.get(lm[0]).is_err());
    check(&e, right, ORDERS[1], ROOTS[1]);
    assert_eq!(e.node_geometries(r[3]).unwrap(), rg);
    assert_eq!(e.node_materials(r[3]).unwrap(), rm);
    println!("R98_SCENE_RAW selected-models=2 resources-independent=true removal-survived=true");
}
