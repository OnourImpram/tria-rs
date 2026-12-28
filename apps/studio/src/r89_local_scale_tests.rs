//! R89 test-only exact authored local-scale reference. Existing history is the oracle,
//! not the missing Studio numeric action. No product API is added by this test.
use super::*;

const NAMES: [&str; 4] = [
    "R89ScaleParent",
    "R89ScaleChild",
    "R89ScaleGrandchild",
    "R89ScalePeer",
];
const BEFORE: Vec3 = Vec3::new(0.75, 1.0, 1.0);
const AFTER: Vec3 = Vec3::new(1.25, 0.5, 1.5);
const CHILD_POS: Vec3 = Vec3::new(0.75, 0.125, 0.0);
const TRANSLATED: Vec3 = Vec3::new(0.75, 0.375, 0.0);
const POS: [[f32; 3]; 6] = [
    [0.25, 0.0, 0.0],
    [-0.25, 0.0, 0.0],
    [0.0, 0.25, 0.0],
    [0.0, -0.25, 0.0],
    [0.0, 0.0, 0.25],
    [0.0, 0.0, -0.25],
];
const IND: [u16; 24] = [
    4, 0, 2, 4, 2, 1, 4, 1, 3, 4, 3, 0, 5, 2, 0, 5, 1, 2, 5, 3, 1, 5, 0, 3,
];
const STATIC_JSON: &str = r#"{"asset":{"version":"2.0","generator":"Tria R89 literal local scale"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R89ScaleParent","mesh":0,"children":[1,3],"translation":[-0.75,0,0],"scale":[2,1,1]},{"name":"R89ScaleChild","mesh":1,"children":[2],"translation":[0.75,0.125,0],"rotation":[0,0,1,0],"scale":[0.75,1,1]},{"name":"R89ScaleGrandchild","mesh":2,"translation":[0.25,0.125,0],"scale":[3,1,1]},{"name":"R89ScalePeer","mesh":3,"translation":[-0.25,0.875,0.125]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":2}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":3}]}],"materials":[{"name":"R89ScaleMaterial0","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0.125,0.125,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R89ScaleMaterial1","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0.125,0.25,1,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R89ScaleMaterial2","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0.125,1,0.25,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R89ScaleMaterial3","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0.75,0.125,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true}],"buffers":[{"byteLength":192}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":144,"byteLength":48,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":6,"type":"VEC3","min":[-0.25,-0.25,-0.25],"max":[0.25,0.25,0.25]},{"bufferView":1,"componentType":5126,"count":6,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":24,"type":"SCALAR"}]}"#;
const ZERO_JSON: &str = r#"{"asset":{"version":"2.0","generator":"Tria R89 literal local scale"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R89ScaleParent","mesh":0,"children":[1,3],"translation":[-0.75,0,0],"scale":[2,1,1]},{"name":"R89ScaleChild","mesh":1,"children":[2],"translation":[0.75,0.125,0],"rotation":[0,0,1,0],"scale":[0,1,1]},{"name":"R89ScaleGrandchild","mesh":2,"translation":[0.25,0.125,0],"scale":[3,1,1]},{"name":"R89ScalePeer","mesh":3,"translation":[-0.25,0.875,0.125]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":2}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":3}]}],"materials":[{"name":"R89ScaleMaterial0","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0.125,0.125,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R89ScaleMaterial1","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0.125,0.25,1,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R89ScaleMaterial2","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0.125,1,0.25,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R89ScaleMaterial3","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0.75,0.125,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true}],"buffers":[{"byteLength":192}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":144,"byteLength":48,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":6,"type":"VEC3","min":[-0.25,-0.25,-0.25],"max":[0.25,0.25,0.25]},{"bufferView":1,"componentType":5126,"count":6,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":24,"type":"SCALAR"}]}"#;
const NEGATIVE_JSON: &str = r#"{"asset":{"version":"2.0","generator":"Tria R89 literal local scale"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R89ScaleParent","mesh":0,"children":[1,3],"translation":[-0.75,0,0],"scale":[2,1,1]},{"name":"R89ScaleChild","mesh":1,"children":[2],"translation":[0.75,0.125,0],"rotation":[0,0,1,0],"scale":[-0.75,1,1]},{"name":"R89ScaleGrandchild","mesh":2,"translation":[0.25,0.125,0],"scale":[3,1,1]},{"name":"R89ScalePeer","mesh":3,"translation":[-0.25,0.875,0.125]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":2}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":3}]}],"materials":[{"name":"R89ScaleMaterial0","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0.125,0.125,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R89ScaleMaterial1","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0.125,0.25,1,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R89ScaleMaterial2","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0.125,1,0.25,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R89ScaleMaterial3","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0.75,0.125,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true}],"buffers":[{"byteLength":192}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":144,"byteLength":48,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":6,"type":"VEC3","min":[-0.25,-0.25,-0.25],"max":[0.25,0.25,0.25]},{"bufferView":1,"componentType":5126,"count":6,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":24,"type":"SCALAR"}]}"#;
const ANIMATED_JSON: &str = r#"{"asset":{"version":"2.0","generator":"Tria R89 literal local scale"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R89ScaleParent","mesh":0,"children":[1,3],"translation":[-0.75,0,0],"scale":[2,1,1]},{"name":"R89ScaleChild","mesh":1,"children":[2],"translation":[0.75,0.125,0],"rotation":[0,0,1,0],"scale":[0.75,1,1]},{"name":"R89ScaleGrandchild","mesh":2,"translation":[0.25,0.125,0],"scale":[3,1,1]},{"name":"R89ScalePeer","mesh":3,"translation":[-0.25,0.875,0.125]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":2}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":3}]}],"materials":[{"name":"R89ScaleMaterial0","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0.125,0.125,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R89ScaleMaterial1","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0.125,0.25,1,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R89ScaleMaterial2","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0.125,1,0.25,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R89ScaleMaterial3","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0.75,0.125,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true}],"buffers":[{"byteLength":224}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":144,"byteLength":48,"target":34963},{"buffer":0,"byteOffset":192,"byteLength":8},{"buffer":0,"byteOffset":200,"byteLength":24}],"accessors":[{"bufferView":0,"componentType":5126,"count":6,"type":"VEC3","min":[-0.25,-0.25,-0.25],"max":[0.25,0.25,0.25]},{"bufferView":1,"componentType":5126,"count":6,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":24,"type":"SCALAR"},{"bufferView":3,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]},{"bufferView":4,"componentType":5126,"count":2,"type":"VEC3"}],"animations":[{"name":"R89ScaleAnimated","samplers":[{"input":3,"output":4,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":1,"path":"translation"}}]}]}"#;

fn fixture(kind: &str) -> Vec<u8> {
    let mut bin = Vec::new();
    for v in POS.into_iter().flatten() {
        bin.extend_from_slice(&v.to_le_bytes());
    }
    for v in POS.into_iter().flatten() {
        bin.extend_from_slice(&(v * 4.0).to_le_bytes());
    }
    for v in IND {
        bin.extend_from_slice(&v.to_le_bytes());
    }
    assert_eq!(bin.len(), 192);
    if kind == "animated" {
        for v in [0.0_f32, 1.0, 0.75, 0.125, 0.0, 0.75, 0.375, 0.0] {
            bin.extend_from_slice(&v.to_le_bytes());
        }
    }
    let mut json = match kind {
        "static" => STATIC_JSON,
        "zero" => ZERO_JSON,
        "negative" => NEGATIVE_JSON,
        "animated" => ANIMATED_JSON,
        _ => unreachable!(),
    }
    .as_bytes()
    .to_vec();
    json.resize(json.len().next_multiple_of(4), b' ');
    let mut glb = b"glTF".to_vec();
    for v in [
        2_u32,
        u32::try_from(28 + json.len() + bin.len()).unwrap(),
        u32::try_from(json.len()).unwrap(),
        0x4e4f534a,
    ] {
        glb.extend_from_slice(&v.to_le_bytes());
    }
    glb.extend_from_slice(&json);
    glb.extend_from_slice(&u32::try_from(bin.len()).unwrap().to_le_bytes());
    glb.extend_from_slice(&0x004e4942_u32.to_le_bytes());
    glb.extend_from_slice(&bin);
    glb
}

fn save(out: &Option<std::path::PathBuf>, name: &str, data: &[u8]) {
    if let Some(dir) = out {
        let p = dir.join(name);
        assert!(!p.exists());
        std::fs::write(p, data).unwrap();
    }
}

fn ids(e: &Exhibit) -> [NodeId; 4] {
    let world = e.stage.scene.world_nodes().unwrap();
    assert_eq!(world.len(), 4);
    let nodes = [world[0].id, world[1].id, world[2].id, world[3].id];
    assert!(nodes[0].get() > 0 && nodes.windows(2).all(|n| n[0].get() < n[1].get()));
    assert_eq!(
        [
            world[0].parent,
            world[1].parent,
            world[2].parent,
            world[3].parent
        ],
        [None, Some(nodes[0]), Some(nodes[1]), Some(nodes[0])]
    );
    for (i, n) in nodes.into_iter().enumerate() {
        assert_eq!(e.stage.scene.node(n).unwrap().name(), NAMES[i]);
    }
    nodes
}

#[derive(Debug, PartialEq)]
struct Raw {
    pixels: Vec<u8>,
    document: String,
    glb: Vec<u8>,
}

struct Oracle {
    nodes: [NodeId; 4],
    original: [Transform; 4],
    bindings: [Vec<tria::render::NodeBinding>; 4],
    counts: [usize; 3],
}
impl Oracle {
    fn new(e: &Exhibit) -> Self {
        let nodes = ids(e);
        let original = nodes.map(|n| *e.stage.scene.node(n).unwrap().transform());
        assert_eq!(
            original[0],
            Transform::new(
                Vec3::new(-0.75, 0.0, 0.0),
                Quat::IDENTITY,
                Vec3::new(2.0, 1.0, 1.0)
            )
        );
        assert_eq!(
            original[1],
            Transform::new(CHILD_POS, Quat::new(0.0, 0.0, 0.0, 1.0), BEFORE)
        );
        assert_eq!(
            original[2],
            Transform::new(
                Vec3::new(0.25, 0.125, 0.0),
                Quat::IDENTITY,
                Vec3::new(3.0, 1.0, 1.0)
            )
        );
        assert_eq!(
            original[3],
            Transform::new(Vec3::new(-0.25, 0.875, 0.125), Quat::IDENTITY, Vec3::ONE)
        );
        Self {
            nodes,
            original,
            bindings: nodes.map(|n| e.stage.node_bindings(n).to_vec()),
            counts: [
                e.stage.meshes.len(),
                e.stage.materials.len(),
                e.stage.textures.len(),
            ],
        }
    }

    fn capture(
        &self,
        e: &mut Exhibit,
        out: &Option<std::path::PathBuf>,
        label: &str,
        scale: Vec3,
        translation: Vec3,
        selected: bool,
    ) -> Raw {
        assert_eq!(ids(e), self.nodes);
        assert_eq!(e.chosen, selected.then_some(self.nodes[1]));
        assert_eq!(e.gizmo.target, selected.then_some(self.nodes[1]));
        assert!(!e.gizmo_visible && !e.gizmo.is_dragging());
        assert_eq!(self.bindings.each_ref().map(Vec::len), [1, 1, 1, 1]);
        assert_eq!(
            [
                e.stage.meshes.len(),
                e.stage.materials.len(),
                e.stage.textures.len()
            ],
            self.counts
        );
        let mut expected = self.original;
        expected[1].set_scale(scale);
        expected[1].set_translation(translation);
        let world = e.stage.scene.world_nodes().unwrap();
        for (i, n) in self.nodes.into_iter().enumerate() {
            assert_eq!(*e.stage.scene.node(n).unwrap().transform(), expected[i]);
            assert_eq!(e.stage.node_bindings(n), self.bindings[i]);
            assert!(world[i].visible && !e.history.is_tombstoned(n));
            assert!(world[i].world.inverse_transpose_affine().is_some());
        }
        let origin = Vec3::new(-0.75 + 2.0 * translation.x, translation.y, translation.z);
        let child_axes = [
            Vec3::new(-2.0 * scale.x, 0.0, 0.0),
            Vec3::new(0.0, -scale.y, 0.0),
            Vec3::new(0.0, 0.0, scale.z),
        ];
        let grand_origin = origin + Vec3::new(-0.5 * scale.x, -0.125 * scale.y, 0.0);
        let child_world = world[1].world;
        let grand_world = world[2].world;
        assert_eq!(child_world.transform_point(Vec3::ZERO), Some(origin));
        assert_eq!(
            [
                child_world.transform_vector(Vec3::X),
                child_world.transform_vector(Vec3::Y),
                child_world.transform_vector(Vec3::Z)
            ],
            child_axes
        );
        assert_eq!(grand_world.transform_point(Vec3::ZERO), Some(grand_origin));
        assert_eq!(
            [
                grand_world.transform_vector(Vec3::X),
                grand_world.transform_vector(Vec3::Y),
                grand_world.transform_vector(Vec3::Z)
            ],
            [child_axes[0] * 3.0, child_axes[1], child_axes[2]]
        );
        assert_eq!(
            world[0].world.transform_point(Vec3::ZERO),
            Some(Vec3::new(-0.75, 0.0, 0.0))
        );
        assert_eq!(
            world[3].world.transform_point(Vec3::ZERO),
            Some(Vec3::new(-1.25, 0.875, 0.125))
        );

        let (f, _) = e.frame_sized(128, 96, 0.0, 0.35, 0.2, 1.0, -0.28).unwrap();
        assert_eq!(f.draws.len(), 4);
        assert!(f.debug_lines.is_empty());
        for draw in &f.draws {
            let i = self.nodes.iter().position(|n| *n == draw.node).unwrap();
            assert_eq!(draw.model, world[i].world);
        }
        let mut fb = SoftwareFramebuffer::new(128, 96).unwrap();
        fb.render(&f).unwrap();
        let pixels = fb.rgba8().to_vec();
        assert_eq!(pixels.len(), 128 * 96 * 4);
        assert!(pixels.as_chunks::<4>().0.iter().any(|v| v != &pixels[..4]));
        let document = e.export_scene_json().unwrap();
        let d = SceneDocument::from_json(&document).unwrap();
        assert_eq!(d.nodes.len(), 4);
        assert_eq!(d.nodes[1].scale, scale.to_array());
        assert_eq!(d.nodes[1].translation, translation.to_array());
        let glb = e.export_static_glb().unwrap();
        let asset = tria_assets::load_glb(&glb).unwrap();
        for (i, name) in NAMES.into_iter().enumerate() {
            let n = asset.nodes.iter().find(|n| n.name == name).unwrap();
            assert_eq!(n.transform, expected[i]);
        }
        save(out, &format!("{label}.rgba"), &pixels);
        save(out, &format!("{label}.json"), document.as_bytes());
        save(out, &format!("{label}.glb"), &glb);
        println!("R89_SCALE_NATIVE {label}");
        Raw {
            pixels,
            document,
            glb,
        }
    }
}
fn edit(e: &mut Exhibit, id: NodeId, next: Transform) {
    let before = *e.stage.scene.node(id).unwrap().transform();
    e.history
        .execute(
            &mut e.stage,
            EditCommand::SetTransform {
                node: id,
                before,
                after: next,
                transaction_id: None,
            },
        )
        .unwrap();
}

#[test]
fn r89_native_positive_local_scale_existing_history_and_subtree_reference() {
    let out = std::env::var_os("TRIA_R89_LOCAL_SCALE_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists());
        std::fs::create_dir(dir).unwrap();
    }
    let data = fixture("static");
    for kind in ["static", "negative", "zero", "animated"] {
        save(&out, &format!("r89-local-scale-{kind}.glb"), &fixture(kind));
    }
    // The native oracle independently proves that all authored source variants
    // are admitted files with untouched local TRS, not product-denial mocks.
    for (kind, sx) in [("negative", -0.75), ("zero", 0.0), ("animated", 0.75)] {
        let ex = Exhibit::load(&fixture(kind)).unwrap();
        let n = ids(&ex);
        assert_eq!(
            ex.stage.scene.node(n[1]).unwrap().transform().scale(),
            Vec3::new(sx, 1.0, 1.0)
        );
        assert_eq!(ex.motion.clips().next().is_some(), kind == "animated");
        assert_eq!(ex.can_export_static_glb(), kind != "animated");
    }
    let mut e = Exhibit::load(&data).unwrap();
    assert!(e.can_export_static_glb() && e.motion.clips().next().is_none());
    let o = Oracle::new(&e);
    let child = o.nodes[1];
    assert_eq!(e.select_hierarchy_node_raw(child.get()), NAMES[1]);
    assert!(!e.can_undo() && !e.can_redo());
    let before = o.capture(&mut e, &out, "before", BEFORE, CHILD_POS, true);

    // Independent preflight edge witnesses without an edit: a positive
    // representable child world can overflow a descendant, and a represented
    // subnormal source axis can be non-invertible at f32 matrix precision.
    let revision = e.stage.scene.revision();
    let mut tx = o.original[1];
    tx.set_scale(Vec3::new(f32::from_bits(0x7e80_0000), 1.0, 1.0));
    let parent = e.stage.scene.world_matrix(o.nodes[0]).unwrap();
    let child_world = parent.mul_mat4(tx.matrix().unwrap());
    assert!(child_world.is_finite() && child_world.inverse_transpose_affine().is_some());
    assert!(
        !child_world
            .mul_mat4(o.original[2].matrix().unwrap())
            .is_finite()
    );
    tx.set_scale(Vec3::new(f32::from_bits(1), 1.0, 1.0));
    let tiny = parent.mul_mat4(tx.matrix().unwrap());
    assert!(tiny.is_finite() && tiny.inverse_transpose_affine().is_none());
    assert_eq!(e.stage.scene.revision(), revision);
    assert!(!e.can_undo() && !e.can_redo());

    let mut t = o.original[1];
    t.set_scale(AFTER);
    edit(&mut e, child, t);
    assert!(e.can_undo() && !e.can_redo());
    let applied = o.capture(&mut e, &out, "scaled", AFTER, CHILD_POS, true);
    assert_ne!(before.pixels, applied.pixels);
    assert_ne!(before.glb, applied.glb);
    let a = SceneDocument::from_json(&before.document).unwrap();
    let mut b = SceneDocument::from_json(&applied.document).unwrap();
    b.nodes[1].scale = BEFORE.to_array();
    assert_eq!(a, b);
    assert!(e.undo().unwrap() && !e.can_undo() && e.can_redo());
    assert_eq!(
        o.capture(&mut e, &out, "undo", BEFORE, CHILD_POS, true),
        before
    );
    assert!(e.redo().unwrap() && e.can_undo() && !e.can_redo());
    assert_eq!(
        o.capture(&mut e, &out, "redo", AFTER, CHILD_POS, true),
        applied
    );
    assert!(e.undo().unwrap() && !e.can_undo() && e.can_redo());
    assert_eq!(
        o.capture(&mut e, &out, "restore", BEFORE, CHILD_POS, true),
        before
    );

    // Retain the existing translation-only functional oracle and undo/redo.
    let mut t = o.original[1];
    t.set_translation(TRANSLATED);
    edit(&mut e, child, t);
    let shifted = o.capture(&mut e, &out, "translated", BEFORE, TRANSLATED, true);
    assert_ne!(before.pixels, shifted.pixels);
    let mut b = SceneDocument::from_json(&shifted.document).unwrap();
    b.nodes[1].translation = CHILD_POS.to_array();
    assert_eq!(a, b);
    assert!(e.undo().unwrap() && !e.can_undo() && e.can_redo());
    assert_eq!(
        o.capture(&mut e, &out, "translation-undo", BEFORE, CHILD_POS, true),
        before
    );
    assert!(e.redo().unwrap() && e.can_undo() && !e.can_redo());
    assert_eq!(
        o.capture(&mut e, &out, "translation-redo", BEFORE, TRANSLATED, true),
        shifted
    );
    assert!(e.undo().unwrap() && !e.can_undo() && e.can_redo());
    assert_eq!(
        o.capture(&mut e, &out, "translation-restore", BEFORE, CHILD_POS, true),
        before
    );
    e.clear_hierarchy_selection();
    let clear = o.capture(&mut e, &out, "clear", BEFORE, CHILD_POS, false);
    assert_eq!(clear.document, before.document);
    assert_eq!(clear.glb, before.glb);
    let mut fresh = Exhibit::load(&data).unwrap();
    let q = Oracle::new(&fresh);
    assert!(q.nodes[0].get() > o.nodes[3].get());
    assert_eq!(fresh.select_hierarchy_node_raw(q.nodes[1].get()), NAMES[1]);
    assert!(!fresh.can_undo() && !fresh.can_redo());
    assert_eq!(
        q.capture(&mut fresh, &out, "fresh", BEFORE, CHILD_POS, true),
        before
    );
    let oracle = format!(
        r#"{{"schema":"tria-r89-native-local-scale-v1","viewport":[128,96],"nodes":{:?},"freshNodes":{:?},"scaleBefore":[0.75,1,1],"scaleAfter":[1.25,0.5,1.5],"childLocal":[0.75,0.125,0],"childWorld":[0.75,0.125,0],"childWorldAxesBefore":[[-1.5,0,0],[0,-1,0],[0,0,1]],"childWorldAxesAfter":[[-2.5,0,0],[0,-0.5,0],[0,0,1.5]],"grandchildWorldBefore":[0.375,0,0],"grandchildWorldAfter":[0.125,0.0625,0],"peerWorld":[-1.25,0.875,0.125],"rows":["before","scaled","undo","redo","restore","translated","translation-undo","translation-redo","translation-restore","clear","fresh"],"oneExistingHistoryCommand":true,"nativeReferenceOnly":true,"completeSubtreeEdgeWitnesses":true,"allFourSourceVariantsAdmitted":true,"exactUnrelatedDocumentAndBindings":true,"fullRestoreExact":true}}"#,
        o.nodes.map(NodeId::get),
        q.nodes.map(NodeId::get)
    );
    save(&out, "oracle.json", oracle.as_bytes());
    println!("R89_SCALE_CONTROL {oracle}");
}
