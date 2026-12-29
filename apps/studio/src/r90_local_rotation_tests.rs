//! R90 test-only exact authored local-orientation reference. Existing history is the oracle,
//! not the missing Studio numeric action. No product API is added by this test.
use super::*;

const NAMES: [&str; 4] = [
    "R90OrientationParent",
    "R90OrientationChild",
    "R90OrientationGrandchild",
    "R90OrientationPeer",
];
const SCALE: Vec3 = Vec3::new(0.75, 1.0, 1.0);
const SCALED: Vec3 = Vec3::new(1.25, 0.5, 1.5);
const ROT_BEFORE: Quat = Quat::new(0.0, 0.0, 0.0, 1.0);
const ROT_AFTER: Quat = Quat::new(0.5, 0.5, 0.5, 0.5);
fn xyzw(q: Quat) -> [f32; 4] {
    [q.x, q.y, q.z, q.w]
}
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
const STATIC_JSON: &str = r#"{"asset":{"version":"2.0","generator":"Tria R90 literal local orientation"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R90OrientationParent","mesh":0,"children":[1,3],"translation":[-0.75,0,0],"scale":[2,1,1]},{"name":"R90OrientationChild","mesh":1,"children":[2],"translation":[0.75,0.125,0],"rotation":[0,0,1,0],"scale":[0.75,1,1]},{"name":"R90OrientationGrandchild","mesh":2,"translation":[0.25,0.125,0],"scale":[3,1,1]},{"name":"R90OrientationPeer","mesh":3,"translation":[-0.25,0.875,0.125]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":2}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":3}]}],"materials":[{"name":"R90OrientationMaterial0","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0.125,0.125,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R90OrientationMaterial1","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0.125,0.25,1,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R90OrientationMaterial2","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0.125,1,0.25,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R90OrientationMaterial3","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0.75,0.125,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true}],"buffers":[{"byteLength":192}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":144,"byteLength":48,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":6,"type":"VEC3","min":[-0.25,-0.25,-0.25],"max":[0.25,0.25,0.25]},{"bufferView":1,"componentType":5126,"count":6,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":24,"type":"SCALAR"}]}"#;
const ZERO_JSON: &str = r#"{"asset":{"version":"2.0","generator":"Tria R90 literal local orientation"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R90OrientationParent","mesh":0,"children":[1,3],"translation":[-0.75,0,0],"scale":[2,1,1]},{"name":"R90OrientationChild","mesh":1,"children":[2],"translation":[0.75,0.125,0],"rotation":[0,0,1,0],"scale":[0,1,1]},{"name":"R90OrientationGrandchild","mesh":2,"translation":[0.25,0.125,0],"scale":[3,1,1]},{"name":"R90OrientationPeer","mesh":3,"translation":[-0.25,0.875,0.125]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":2}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":3}]}],"materials":[{"name":"R90OrientationMaterial0","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0.125,0.125,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R90OrientationMaterial1","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0.125,0.25,1,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R90OrientationMaterial2","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0.125,1,0.25,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R90OrientationMaterial3","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0.75,0.125,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true}],"buffers":[{"byteLength":192}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":144,"byteLength":48,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":6,"type":"VEC3","min":[-0.25,-0.25,-0.25],"max":[0.25,0.25,0.25]},{"bufferView":1,"componentType":5126,"count":6,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":24,"type":"SCALAR"}]}"#;
const NEGATIVE_JSON: &str = r#"{"asset":{"version":"2.0","generator":"Tria R90 literal local orientation"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R90OrientationParent","mesh":0,"children":[1,3],"translation":[-0.75,0,0],"scale":[2,1,1]},{"name":"R90OrientationChild","mesh":1,"children":[2],"translation":[0.75,0.125,0],"rotation":[0,0,1,0],"scale":[-0.75,1,1]},{"name":"R90OrientationGrandchild","mesh":2,"translation":[0.25,0.125,0],"scale":[3,1,1]},{"name":"R90OrientationPeer","mesh":3,"translation":[-0.25,0.875,0.125]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":2}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":3}]}],"materials":[{"name":"R90OrientationMaterial0","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0.125,0.125,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R90OrientationMaterial1","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0.125,0.25,1,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R90OrientationMaterial2","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0.125,1,0.25,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R90OrientationMaterial3","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0.75,0.125,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true}],"buffers":[{"byteLength":192}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":144,"byteLength":48,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":6,"type":"VEC3","min":[-0.25,-0.25,-0.25],"max":[0.25,0.25,0.25]},{"bufferView":1,"componentType":5126,"count":6,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":24,"type":"SCALAR"}]}"#;
const ANIMATED_JSON: &str = r#"{"asset":{"version":"2.0","generator":"Tria R90 literal local orientation"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R90OrientationParent","mesh":0,"children":[1,3],"translation":[-0.75,0,0],"scale":[2,1,1]},{"name":"R90OrientationChild","mesh":1,"children":[2],"translation":[0.75,0.125,0],"rotation":[0,0,1,0],"scale":[0.75,1,1]},{"name":"R90OrientationGrandchild","mesh":2,"translation":[0.25,0.125,0],"scale":[3,1,1]},{"name":"R90OrientationPeer","mesh":3,"translation":[-0.25,0.875,0.125]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":2}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":3}]}],"materials":[{"name":"R90OrientationMaterial0","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0.125,0.125,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R90OrientationMaterial1","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0.125,0.25,1,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R90OrientationMaterial2","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0.125,1,0.25,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true},{"name":"R90OrientationMaterial3","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0.75,0.125,1],"metallicFactor":0,"roughnessFactor":1},"doubleSided":true}],"buffers":[{"byteLength":224}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":144,"byteLength":48,"target":34963},{"buffer":0,"byteOffset":192,"byteLength":8},{"buffer":0,"byteOffset":200,"byteLength":24}],"accessors":[{"bufferView":0,"componentType":5126,"count":6,"type":"VEC3","min":[-0.25,-0.25,-0.25],"max":[0.25,0.25,0.25]},{"bufferView":1,"componentType":5126,"count":6,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":24,"type":"SCALAR"},{"bufferView":3,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]},{"bufferView":4,"componentType":5126,"count":2,"type":"VEC3"}],"animations":[{"name":"R90OrientationAnimated","samplers":[{"input":3,"output":4,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":1,"path":"translation"}}]}]}"#;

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
            original,
            [
                Transform::new(
                    Vec3::new(-0.75, 0.0, 0.0),
                    Quat::IDENTITY,
                    Vec3::new(2.0, 1.0, 1.0)
                ),
                Transform::new(CHILD_POS, ROT_BEFORE, SCALE),
                Transform::new(
                    Vec3::new(0.25, 0.125, 0.0),
                    Quat::IDENTITY,
                    Vec3::new(3.0, 1.0, 1.0)
                ),
                Transform::new(Vec3::new(-0.25, 0.875, 0.125), Quat::IDENTITY, Vec3::ONE),
            ]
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
        rotation: Quat,
        scale: Vec3,
        translation: Vec3,
    ) -> Raw {
        assert_eq!(ids(e), self.nodes);
        assert_eq!(e.chosen, Some(self.nodes[1]));
        assert_eq!(e.gizmo.target, Some(self.nodes[1]));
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
        expected[1].set_rotation(rotation);
        expected[1].set_scale(scale);
        expected[1].set_translation(translation);
        let world = e.stage.scene.world_nodes().unwrap();
        for (i, n) in self.nodes.into_iter().enumerate() {
            assert_eq!(*e.stage.scene.node(n).unwrap().transform(), expected[i]);
            assert_eq!(e.stage.node_bindings(n), self.bindings[i]);
            assert!(world[i].visible && !e.history.is_tombstoned(n));
            assert!(world[i].world.inverse().is_some());
        }
        // Independent exact dyadic world basis for the literal parent scale
        // (2,1,1), child half-Z then cyclic quaternion. No TRS decomposition.
        let origin = Vec3::new(-0.75 + 2.0 * translation.x, translation.y, translation.z);
        let axes = if rotation == ROT_BEFORE {
            [
                Vec3::new(-2.0 * scale.x, 0.0, 0.0),
                Vec3::new(0.0, -scale.y, 0.0),
                Vec3::new(0.0, 0.0, scale.z),
            ]
        } else {
            assert_eq!(rotation, ROT_AFTER);
            [
                Vec3::new(0.0, scale.x, 0.0),
                Vec3::new(0.0, 0.0, scale.y),
                Vec3::new(2.0 * scale.z, 0.0, 0.0),
            ]
        };
        for (i, p, ax) in [
            (1, origin, axes),
            (
                2,
                origin + axes[0] * 0.25 + axes[1] * 0.125,
                [axes[0] * 3.0, axes[1], axes[2]],
            ),
        ] {
            let w = world[i].world;
            assert_eq!(w.transform_point(Vec3::ZERO), Some(p));
            assert_eq!(
                [
                    w.transform_vector(Vec3::X),
                    w.transform_vector(Vec3::Y),
                    w.transform_vector(Vec3::Z)
                ],
                ax
            );
        }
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
        assert_eq!(d.nodes[1].rotation, xyzw(rotation));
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
        println!("R90_ROTATION_NATIVE {label}");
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
fn r90_native_local_rotation_existing_history_and_subtree_reference() {
    let out = std::env::var_os("TRIA_R90_LOCAL_ROTATION_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists());
        std::fs::create_dir(dir).unwrap();
    }
    for kind in ["static", "negative", "zero", "animated"] {
        save(
            &out,
            &format!("r90-local-rotation-{kind}.glb"),
            &fixture(kind),
        );
    }
    for (kind, sx) in [("negative", -0.75), ("zero", 0.0), ("animated", 0.75)] {
        let ex = Exhibit::load(&fixture(kind)).unwrap();
        let n = ids(&ex);
        assert_eq!(
            ex.stage.scene.node(n[1]).unwrap().transform().scale(),
            Vec3::new(sx, 1.0, 1.0)
        );
        assert_eq!(
            ex.stage.scene.node(n[1]).unwrap().transform().rotation(),
            ROT_BEFORE
        );
        assert_eq!(ex.motion.clips().next().is_some(), kind == "animated");
        assert_eq!(ex.can_export_static_glb(), kind != "animated");
        if kind == "zero" {
            let parent = *ex.stage.scene.node(n[0]).unwrap().transform();
            let mut next = parent;
            next.set_rotation(ROT_AFTER);
            let child = *ex.stage.scene.node(n[1]).unwrap().transform();
            assert!(next.matrix().unwrap().inverse().is_some());
            assert!(
                next.matrix()
                    .unwrap()
                    .mul_mat4(child.matrix().unwrap())
                    .inverse()
                    .is_none()
            );
            assert!(!ex.can_undo() && !ex.can_redo());
        }
    }
    let mut e = Exhibit::load(&fixture("static")).unwrap();
    let o = Oracle::new(&e);
    let child = o.nodes[1];
    assert_eq!(e.select_hierarchy_node_raw(child.get()), NAMES[1]);
    assert!(!e.can_undo() && !e.can_redo());
    let b = o.capture(&mut e, &out, "before", ROT_BEFORE, SCALE, CHILD_POS);
    let rev = e.stage.scene.revision();
    // Unit exact dyadic cyclic orientation and numeric antipodal matrix equality (signed zeros compare equal).
    assert_eq!(ROT_AFTER.dot(ROT_AFTER), 1.0);
    assert_eq!(
        Mat4::from_quat(ROT_AFTER),
        Mat4::from_quat(Quat::new(-0.5, -0.5, -0.5, -0.5))
    );
    assert_eq!(
        Mat4::from_quat(ROT_BEFORE),
        Mat4::from_quat(Quat::new(0.0, 0.0, 0.0, -1.0))
    );
    // Independent hidden-subtree overflow geometry: a finite parent axis
    // rotates the child's longer Z descendant axis into the long X world
    // axis. Preflight must not stage any mutations to the actual scene.
    let huge = Mat4::from_scale(Vec3::new(f32::from_bits(0x7e80_0000), 1.0, 1.0));
    let mut t = o.original[1];
    let c0 = huge.mul_mat4(t.matrix().unwrap());
    let mut grand = o.original[2];
    grand.set_scale(Vec3::new(1.0, 1.0, 6.0));
    assert!(c0.is_finite() && c0.mul_mat4(grand.matrix().unwrap()).is_finite());
    t.set_rotation(ROT_AFTER);
    let c1 = huge.mul_mat4(t.matrix().unwrap());
    assert!(c1.is_finite() && !c1.mul_mat4(grand.matrix().unwrap()).is_finite());
    assert_eq!(e.stage.scene.revision(), rev);
    assert!(!e.can_undo() && !e.can_redo());
    edit(&mut e, child, t);
    let rot = o.capture(&mut e, &out, "rotated", ROT_AFTER, SCALE, CHILD_POS);
    assert!(e.can_undo() && !e.can_redo());
    assert_ne!(b.pixels, rot.pixels);
    assert_ne!(b.glb, rot.glb);
    let a = SceneDocument::from_json(&b.document).unwrap();
    let mut p = SceneDocument::from_json(&rot.document).unwrap();
    p.nodes[1].rotation = xyzw(ROT_BEFORE);
    assert_eq!(a, p);
    assert!(e.undo().unwrap() && !e.can_undo() && e.can_redo());
    assert_eq!(
        o.capture(&mut e, &out, "undo", ROT_BEFORE, SCALE, CHILD_POS),
        b
    );
    assert!(e.redo().unwrap() && e.can_undo() && !e.can_redo());
    assert_eq!(
        o.capture(&mut e, &out, "redo", ROT_AFTER, SCALE, CHILD_POS),
        rot
    );
    assert!(e.undo().unwrap() && !e.can_undo() && e.can_redo());
    assert_eq!(
        o.capture(&mut e, &out, "restore", ROT_BEFORE, SCALE, CHILD_POS),
        b
    );
    let mut t = o.original[1];
    t.set_translation(TRANSLATED);
    edit(&mut e, child, t);
    let moved = o.capture(&mut e, &out, "translated", ROT_BEFORE, SCALE, TRANSLATED);
    assert_ne!(b.pixels, moved.pixels);
    assert!(e.undo().unwrap() && !e.can_undo() && e.can_redo());
    assert_eq!(
        o.capture(
            &mut e,
            &out,
            "translation-undo",
            ROT_BEFORE,
            SCALE,
            CHILD_POS
        ),
        b
    );
    let mut t = o.original[1];
    t.set_scale(SCALED);
    edit(&mut e, child, t);
    let scaled = o.capture(&mut e, &out, "scaled", ROT_BEFORE, SCALED, CHILD_POS);
    assert_ne!(b.pixels, scaled.pixels);
    assert!(e.undo().unwrap() && !e.can_undo() && e.can_redo());
    assert_eq!(
        o.capture(&mut e, &out, "scale-undo", ROT_BEFORE, SCALE, CHILD_POS),
        b
    );
    let mut fresh = Exhibit::load(&fixture("static")).unwrap();
    let f = Oracle::new(&fresh);
    assert!(f.nodes[0].get() > o.nodes[3].get());
    assert_eq!(fresh.select_hierarchy_node_raw(f.nodes[1].get()), NAMES[1]);
    assert!(!fresh.can_undo() && !fresh.can_redo());
    assert_eq!(
        f.capture(&mut fresh, &out, "fresh", ROT_BEFORE, SCALE, CHILD_POS),
        b
    );
    let oracle = format!(
        r#"{{"schema":"tria-r90-native-local-rotation-v1","viewport":[128,96],"nodes":{:?},"freshNodes":{:?},"rotationBefore":[0,0,1,0],"rotationAfter":[0.5,0.5,0.5,0.5],"childWorld":[0.75,0.125,0],"childWorldAxesBefore":[[-1.5,0,0],[0,-1,0],[0,0,1]],"childWorldAxesAfter":[[0,0.75,0],[0,0,1],[2,0,0]],"grandchildWorldBefore":[0.375,0,0],"grandchildWorldAfter":[0.75,0.3125,0.125],"peerWorld":[-1.25,0.875,0.125],"rows":["before","rotated","undo","redo","restore","translated","translation-undo","scaled","scale-undo","fresh"],"oneExistingHistoryCommand":true,"nativeReferenceOnly":true,"allFourSourceVariantsAdmitted":true,"exactUnrelatedDocumentAndBindings":true,"fullRestoreExact":true,"antipodalMatrixExact":true,"finiteWorldOverflowAndSingularDescendantWitnesses":true}}"#,
        o.nodes.map(NodeId::get),
        f.nodes.map(NodeId::get)
    );
    save(&out, "oracle.json", oracle.as_bytes());
    println!("R90_ROTATION_CONTROL {oracle}");
}
