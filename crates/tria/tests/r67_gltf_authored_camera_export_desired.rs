//! Explicit native authored-camera re-export contract; old API lacks the method.
#![cfg(feature = "assets")]

mod r67_authored_camera_support;
use r67_authored_camera_support as s;
use tria::{
    assets::{AssetError, ParsedGltf},
    export::{ExportError, GlbExport},
    prelude::*,
};

fn author<'a>(
    builder: GlbExport<'a>,
    parsed: &'a ParsedGltf,
    nodes: &[Option<NodeId>],
) -> Result<GlbExport<'a>, ExportError> {
    builder.asset_cameras(parsed, nodes)
}

fn binding(p: &ParsedGltf, name: &str) -> usize {
    let source = s::ordinal(p, name);
    let mut cameras = p
        .camera_bindings()
        .iter()
        .filter(|b| b.source_node == source);
    let n = cameras.next().unwrap().camera_index;
    assert!(cameras.next().is_none());
    n
}

fn check_selected(p: &ParsedGltf) {
    assert_eq!(p.camera_bindings().len(), 4);
    for (name, cam) in [
        ("Shared A", 0),
        ("Animated view", 0),
        ("Signed ortho with mesh", 2),
        ("Infinite view", 1),
    ] {
        assert_eq!(binding(p, name), cam);
    }
    assert!(!p.asset().nodes.iter().any(|n| n.name == "Alternate view"));
    assert!(!p.asset().nodes.iter().any(|n| n.name == "camera"));
}

fn active(p: &ParsedGltf, m: &Imported, name: &str) -> Result<ImportedCamera, AssetError> {
    ImportedCamera::from_gltf(
        &p.cameras()[binding(p, name)],
        &m.stage.scene,
        s::id(p, m, name),
        2.,
    )
}

fn check_finite(p: &ParsedGltf, m: &Imported, name: &str, eye: Vec3) {
    let ImportedCamera::Perspective(camera) = active(p, m, name).unwrap() else {
        panic!("expected finite perspective")
    };
    s::near(camera.eye(), eye);
    s::near(camera.ray_from_ndc(0., 0.).unwrap().direction(), -Vec3::X);
    let expected =
        PerspectiveCamera::new(eye, eye - Vec3::X, Vec3::Y, 0.8, 1.5, 0.125, 64.).unwrap();
    for (a, b) in camera
        .projection_matrix()
        .unwrap()
        .elements
        .into_iter()
        .zip(expected.projection_matrix().unwrap().elements)
    {
        assert!((a - b).abs() < 2e-5);
    }
}

#[test]
fn r67_desired_authored_hierarchy_alias_and_animation() {
    let parsed = s::input();
    let model = Imported::from_parsed_gltf(&parsed).unwrap();
    s::check_source(&parsed, &model);
    let ordinary = s::plain(&parsed, &model);
    let build = || -> Result<Vec<u8>, ExportError> {
        author(GlbExport::new(&model.stage), &parsed, &model.nodes)?
            .asset_animation(&parsed.asset().animations[0], &model.nodes)?
            .to_bytes()
    };
    let bytes = build().unwrap();
    assert_eq!(build().unwrap(), bytes);
    s::capture("authored.glb", &bytes);
    let p = s::parse(&bytes);
    s::check_metadata(&p);
    assert_eq!(p.cameras(), parsed.cameras());
    check_selected(&p);
    assert_ne!(s::ordinal(&p, "Shared A"), s::ordinal(&parsed, "Shared A"));
    let mut live = Imported::from_parsed_gltf(&p).unwrap();
    s::check_hierarchy(&p, &live);
    check_finite(&p, &live, "Shared A", Vec3::new(4., 1., 3.));
    check_finite(&p, &live, "Animated view", Vec3::new(5., 1., 3.));
    assert!(
        matches!(active(&p, &live, "Infinite view"), Err(AssetError::Unsupported(reason)) if reason == "infinite perspective camera")
    );
    let ImportedCamera::Orthographic(ortho) = active(&p, &live, "Signed ortho with mesh").unwrap()
    else {
        panic!("expected authored orthographic")
    };
    assert_eq!(ortho.bounds(), [2., -2., -1.5, 1.5]);
    s::near(ortho.eye(), Vec3::new(4., 1., 2.));
    println!(
        "R67_CAMERA_DESIRED resources=4 bindings=4 shared_ordinal=true names_exact=true omitted_fields=true signed=true unbound=true mapped_order=true mesh_camera_node=true"
    );
    s::check_motion(&p, &mut live);
    check_finite(&p, &live, "Animated view", Vec3::new(5., 1., 2.));
    assert_eq!(s::plain(&parsed, &model), ordinary);
    s::check_hierarchy(&parsed, &model);
    println!(
        "R67_CAMERA_DESIRED hierarchy=true finite_projection=true finite_direction=true animation=true infinite_inactive=true deterministic=true source_unchanged=true"
    );
}

#[test]
fn r67_desired_snapshot_coexistence_and_replacement() {
    let parsed = s::input();
    let model = Imported::from_parsed_gltf(&parsed).unwrap();
    let (p, o) = s::snapshots();
    let base = GlbExport::new(&model.stage)
        .orthographic_camera(o)
        .camera(p);
    let legacy = base.clone().to_bytes().unwrap();
    let bytes = author(base.clone(), &parsed, &model.nodes)
        .unwrap()
        .to_bytes()
        .unwrap();
    s::capture("authored-plus-perspective.glb", &bytes);
    let reopened = s::parse(&bytes);
    assert_eq!(&reopened.cameras()[..4], parsed.cameras());
    assert_eq!(reopened.cameras().len(), 5);
    assert_eq!(reopened.camera_bindings().len(), 5);
    assert_eq!(binding(&reopened, "camera"), 4);
    assert_eq!(binding(&reopened, "Shared A"), 0);
    assert_eq!(binding(&reopened, "Animated view"), 0);
    let legacy_reopened = s::parse(&legacy);
    assert_eq!(reopened.cameras()[4], legacy_reopened.cameras()[0]);
    let live = Imported::from_parsed_gltf(&reopened).unwrap();
    assert!(
        live.stage
            .scene
            .node(s::id(&reopened, &live, "camera"))
            .unwrap()
            .parent()
            .is_none()
    );
    s::check_hierarchy(&reopened, &live);
    println!(
        "R67_CAMERA_DESIRED authored_plus_snapshot resources=5 bindings=5 snapshot_index=4 last_wins=true snapshot_root=true authored_preserved=true"
    );

    let empty = s::parse(br#"{"asset":{"version":"2.0"}}"#);
    let replaced = author(
        author(base.clone(), &parsed, &model.nodes).unwrap(),
        &empty,
        &[],
    )
    .unwrap();
    assert_eq!(replaced.to_bytes().unwrap(), legacy);
    let short = &model.nodes[..2];
    let bytes = author(
        author(GlbExport::new(&model.stage), &parsed, &model.nodes).unwrap(),
        &parsed,
        short,
    )
    .unwrap()
    .to_bytes()
    .unwrap();
    let partial = s::parse(&bytes);
    s::capture("authored-partial.glb", &bytes);
    assert_eq!(partial.cameras(), parsed.cameras());
    assert_eq!(partial.camera_bindings().len(), 1);
    assert_eq!(binding(&partial, "Shared A"), 0);
    println!(
        "R67_CAMERA_DESIRED replacement=true empty_same_legacy=true short_map=true partial_bindings=1 all_definitions=true"
    );
}

fn reject(result: Result<Vec<u8>, ExportError>) {
    assert!(
        matches!(&result, Err(ExportError::Invalid { .. })),
        "{result:?}"
    );
}

fn mapped_export(
    p: &ParsedGltf,
    m: &Imported,
    map: &[Option<NodeId>],
) -> Result<Vec<u8>, ExportError> {
    author(GlbExport::new(&m.stage), p, map)?.to_bytes()
}

#[test]
fn r67_desired_mapping_admission() {
    let parsed = s::input();
    let mut model = Imported::from_parsed_gltf(&parsed).unwrap();
    let original = s::plain(&parsed, &model);
    let mut duplicate = model.nodes.clone();
    duplicate[2] = duplicate[1];
    // Same camera definition still must not ambiguously map two source nodes.
    reject(mapped_export(&parsed, &model, &duplicate));
    assert_eq!(s::plain(&parsed, &model), original);
    let mut foreign_scene = Scene::new();
    let foreign = foreign_scene.add_root(Node::new("Foreign")).unwrap();
    let mut map = model.nodes.clone();
    map[1] = Some(foreign);
    reject(mapped_export(&parsed, &model, &map));
    assert_eq!(s::plain(&parsed, &model), original);
    let hidden = model.nodes[1].unwrap();
    model
        .stage
        .scene
        .node_mut(hidden)
        .unwrap()
        .set_visible(false);
    reject(mapped_export(&parsed, &model, &model.nodes));
    model
        .stage
        .scene
        .node_mut(hidden)
        .unwrap()
        .set_visible(true);
    let root = model.nodes[0].unwrap();
    model.stage.scene.node_mut(root).unwrap().set_visible(false);
    reject(mapped_export(&parsed, &model, &model.nodes));
    model.stage.scene.node_mut(root).unwrap().set_visible(true);
    assert_eq!(s::plain(&parsed, &model), original);
    model.stage.scene.remove_subtree(hidden).unwrap();
    let replacement = model
        .stage
        .scene
        .add_root(Node::new("Replacement"))
        .unwrap();
    assert_ne!(hidden, replacement);
    reject(mapped_export(&parsed, &model, &model.nodes));
    model.nodes[1] = None;
    let bytes = mapped_export(&parsed, &model, &model.nodes).unwrap();
    s::capture("authored-unmapped.glb", &bytes);
    let reopened = s::parse(&bytes);
    assert_eq!(reopened.cameras(), parsed.cameras());
    assert_eq!(reopened.camera_bindings().len(), 3);
    assert!(!reopened.asset().nodes.iter().any(|n| n.name == "Shared A"));
    assert!(
        reopened
            .asset()
            .nodes
            .iter()
            .any(|n| n.name == "Replacement")
    );
    assert_eq!(binding(&reopened, "Animated view"), 0);
    println!(
        "R67_CAMERA_DESIRED duplicate=true foreign=true hidden=true hidden_ancestor=true stale=true replacement_not_adopted=true none_map=true remaining_bindings=3"
    );
}
