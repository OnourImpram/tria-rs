//! Self-authored glTF camera/hierarchy geometry and motion controls.
use tria::{
    assets::{self, GltfCameraProjection, Limits, ParsedGltf},
    export::GlbExport,
    prelude::*,
};

const JSON: &[u8] = br#"{
 "asset":{"version":"2.0"},
 "buffers":[{"uri":"camera.bin","byteLength":68}],
 "bufferViews":[{"buffer":0,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":36,"byteLength":8},{"buffer":0,"byteOffset":44,"byteLength":24}],
 "accessors":[
   {"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[1,1,0]},
   {"bufferView":1,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]},
   {"bufferView":2,"componentType":5126,"count":2,"type":"VEC3"}
 ],
 "meshes":[{"name":"Camera marker","primitives":[{"attributes":{"POSITION":0}}]}],
 "cameras":[
   {"name":"shared \u03b2 \"wide\"","type":"perspective","perspective":{"aspectRatio":1.5,"yfov":0.8,"znear":0.125,"zfar":64}},
   {"name":"shared \u03b2 \"wide\"","type":"perspective","perspective":{"yfov":0.8,"znear":0.05}},
   {"name":"","type":"orthographic","orthographic":{"xmag":-2,"ymag":1.5,"znear":0,"zfar":20}},
   {"type":"orthographic","orthographic":{"xmag":3,"ymag":2,"znear":0.1,"zfar":10}}
 ],
 "nodes":[
   {"name":"Rig","translation":[2,1,3],"rotation":[0,0.70710678,0,0.70710678],"children":[4,2,1,5]},
   {"name":"Shared A","camera":0,"translation":[0,0,2]},
   {"name":"Animated view","camera":0,"translation":[0,0,3]},
   {"name":"Alternate view","camera":1},
   {"name":"Signed ortho with mesh","mesh":0,"camera":2,"translation":[1,0,2]},
   {"name":"Infinite view","camera":1},
   {"name":"Ordinary locator"}
 ],
 "animations":[{"name":"Dolly","samplers":[{"input":1,"output":2,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":2,"path":"translation"}}]}],
 "scenes":[{"name":"Selected","nodes":[0,6]},{"name":"Alternative","nodes":[3]}],"scene":0
}"#;

pub fn fixture() -> (Vec<u8>, Vec<u8>) {
    let bank = [
        0_f32, 0., 0., 1., 0., 0., 0., 1., 0., // triangle
        0., 1., // key times
        0., 0., 3., 2., 0., 3., // translations
    ]
    .into_iter()
    .flat_map(f32::to_le_bytes)
    .collect::<Vec<_>>();
    assert_eq!(bank.len(), 68);
    (JSON.to_vec(), bank)
}

pub fn input() -> ParsedGltf {
    let (source, bank) = fixture();
    assets::load_gltf_with_sampler_filters(&source, Limits::default(), |uri| {
        assert_eq!(uri, "camera.bin");
        Some(std::borrow::Cow::Borrowed(bank.as_slice()))
    })
    .unwrap()
}

pub fn parse(bytes: &[u8]) -> ParsedGltf {
    assets::load_gltf_with_sampler_filters(bytes, Limits::default(), |uri| {
        panic!("unexpected external resource: {uri}")
    })
    .unwrap()
}

pub fn capture(name: &str, bytes: &[u8]) {
    if let Some(dir) = std::env::var_os("TRIA_R67_CAMERA_RAW") {
        let path = std::path::PathBuf::from(dir).join(name);
        std::fs::write(path, bytes).unwrap();
    }
}

pub fn ordinal(p: &ParsedGltf, name: &str) -> usize {
    let mut nodes = p
        .asset()
        .nodes
        .iter()
        .enumerate()
        .filter(|(_, n)| n.name == name);
    let i = nodes.next().expect("named source node").0;
    assert!(nodes.next().is_none());
    i
}

pub fn id(p: &ParsedGltf, m: &Imported, name: &str) -> NodeId {
    m.nodes[ordinal(p, name)].unwrap()
}

pub fn world_eye(p: &ParsedGltf, m: &Imported, name: &str) -> Vec3 {
    m.stage
        .scene
        .world_matrix(id(p, m, name))
        .unwrap()
        .transform_point(Vec3::ZERO)
        .unwrap()
}

pub fn near(a: Vec3, b: Vec3) {
    assert!((a - b).length() < 2e-5, "{a:?} != {b:?}");
}

pub fn check_metadata(p: &ParsedGltf) {
    let c = p.cameras();
    assert_eq!(c.len(), 4);
    assert_eq!(c[0].name.as_deref(), Some("shared β \"wide\""));
    assert_eq!(c[1].name, c[0].name);
    assert_eq!(c[2].name.as_deref(), Some(""));
    assert_eq!(c[3].name, None);
    assert_eq!(
        c[0].projection,
        GltfCameraProjection::Perspective {
            aspect_ratio: Some(1.5),
            yfov: 0.8,
            znear: 0.125,
            zfar: Some(64.),
        }
    );
    assert_eq!(
        c[1].projection,
        GltfCameraProjection::Perspective {
            aspect_ratio: None,
            yfov: 0.8,
            znear: 0.05,
            zfar: None,
        }
    );
    assert_eq!(
        c[2].projection,
        GltfCameraProjection::Orthographic {
            xmag: -2.,
            ymag: 1.5,
            znear: 0.,
            zfar: 20.,
        }
    );
    assert_eq!(
        c[3].projection,
        GltfCameraProjection::Orthographic {
            xmag: 3.,
            ymag: 2.,
            znear: 0.1,
            zfar: 10.,
        }
    );
}

pub fn check_source(p: &ParsedGltf, m: &Imported) {
    check_metadata(p);
    assert_eq!(
        p.camera_bindings()
            .iter()
            .map(|b| (b.source_node, b.camera_index))
            .collect::<Vec<_>>(),
        [(1, 0), (2, 0), (3, 1), (4, 2), (5, 1)]
    );
    assert_eq!(m.nodes.len(), 7);
    assert!(m.nodes[3].is_none());
    for i in [0, 1, 2, 4, 5, 6] {
        assert!(m.nodes[i].is_some());
    }
    check_hierarchy(p, m);
}

pub fn check_hierarchy(p: &ParsedGltf, m: &Imported) {
    let rig = ordinal(p, "Rig");
    let names = p.asset().nodes[rig]
        .children
        .iter()
        .map(|&n| p.asset().nodes[n].name.as_str())
        .collect::<Vec<_>>();
    assert_eq!(
        names,
        [
            "Signed ortho with mesh",
            "Animated view",
            "Shared A",
            "Infinite view"
        ]
    );
    let rig_id = id(p, m, "Rig");
    for name in names {
        let node = m.stage.scene.node(id(p, m, name)).unwrap();
        assert_eq!(node.parent(), Some(rig_id));
    }
    assert!(
        m.stage
            .scene
            .node(id(p, m, "Ordinary locator"))
            .unwrap()
            .parent()
            .is_none()
    );
    let mesh_node = p.asset().nodes[ordinal(p, "Signed ortho with mesh")]
        .mesh
        .unwrap();
    let mesh = &p.asset().meshes[mesh_node].primitives[0].mesh;
    assert_eq!(mesh.indices(), &[0, 1, 2]);
    assert_eq!(
        mesh.vertices()
            .iter()
            .map(|v| v.position)
            .collect::<Vec<_>>(),
        [Vec3::ZERO, Vec3::X, Vec3::Y]
    );
    near(world_eye(p, m, "Shared A"), Vec3::new(4., 1., 3.));
    near(world_eye(p, m, "Animated view"), Vec3::new(5., 1., 3.));
    near(
        world_eye(p, m, "Signed ortho with mesh"),
        Vec3::new(4., 1., 2.),
    );
}

pub fn check_motion(p: &ParsedGltf, m: &mut Imported) {
    assert_eq!(p.asset().animations.len(), 1);
    near(world_eye(p, m, "Animated view"), Vec3::new(5., 1., 3.));
    m.motion
        .sample(&mut m.stage, 0, 0.5, Playback::Once)
        .unwrap();
    near(world_eye(p, m, "Animated view"), Vec3::new(5., 1., 2.));
    near(world_eye(p, m, "Shared A"), Vec3::new(4., 1., 3.));
}

pub fn plain(p: &ParsedGltf, m: &Imported) -> Vec<u8> {
    GlbExport::new(&m.stage)
        .asset_animation(&p.asset().animations[0], &m.nodes)
        .unwrap()
        .to_bytes()
        .unwrap()
}

pub fn snapshots() -> (PerspectiveCamera, OrthographicCamera) {
    let perspective =
        PerspectiveCamera::new(Vec3::Z * 5., Vec3::ZERO, Vec3::Y, 0.9, 1.25, 0.2, 35.).unwrap();
    let orthographic =
        OrthographicCamera::new(Vec3::Z * 4., Vec3::ZERO, Vec3::Y, -3., 3., -2., 2., 0., 30.)
            .unwrap();
    (perspective, orthographic)
}
