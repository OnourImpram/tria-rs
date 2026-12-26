//! Actual native CPU and ordinary GLB interchange of the independent R60
//! meshopt RC triangle. The reference is direct authored MeshData, not a
//! decode or re-export of the compressed test fixture.
#![cfg(feature = "assets")]

use tria::{assets, export::GlbExport, prelude::*};

const WIRE: &str = "./meshopt%20wire.bin";
const KHR: &str = "KHR_meshopt_compression";
const POS: [[f32; 3]; 3] = [[-0.5, -0.5, 0.25], [0.5, -0.5, 0.25], [0., 0.5, 0.25]];
const RGBA: [[u8; 4]; 3] = [
    [200, 100, 40, 255],
    [40, 160, 200, 128],
    [120, 100, 200, 67],
];
const SIZE: [u32; 2] = [97, 73];

// Exact same independently authored 112-byte wire as the asset-layer test;
// no additional package dependency or upstream encoder is needed here.
const SOURCE_HEX: &str = "a1ffffff00000000000000000000ff7d0000000000000000000000ff000000000000000000000000000000000000000000000000bf000000bf0000803e000000a1ff003c1300c050003c63007d3d000000000000000000000000000000000000006e50f6ff000000d100040400000000";
const DOC: &str = r#"{
  "asset":{"version":"2.0"},
  "extensionsUsed":["KHR_meshopt_compression","KHR_materials_unlit"],
  "extensionsRequired":["KHR_meshopt_compression"],
  "buffers":[{"uri":"./meshopt%20wire.bin","byteLength":112},
             {"byteLength":54,"extensions":{"KHR_meshopt_compression":{"fallback":true}}}],
  "bufferViews":[
    {"buffer":1,"byteLength":36,"byteStride":12,"target":34962,
     "extensions":{"KHR_meshopt_compression":{"buffer":0,"byteOffset":0,"byteLength":64,"byteStride":12,"mode":"ATTRIBUTES","count":3}}},
    {"buffer":1,"byteOffset":36,"byteLength":12,"byteStride":4,"target":34962,
     "extensions":{"KHR_meshopt_compression":{"buffer":0,"byteOffset":64,"byteLength":38,"byteStride":4,"mode":"ATTRIBUTES","count":3,"filter":"COLOR"}}},
    {"buffer":1,"byteOffset":48,"byteLength":6,"target":34963,
     "extensions":{"KHR_meshopt_compression":{"buffer":0,"byteOffset":104,"byteLength":8,"byteStride":2,"mode":"INDICES","count":3}}}
  ],
  "accessors":[
    {"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.5,-0.5,0.25],"max":[0.5,0.5,0.25]},
    {"bufferView":1,"componentType":5121,"normalized":true,"count":3,"type":"VEC4"},
    {"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"}
  ],
  "materials":[{"pbrMetallicRoughness":{"baseColorFactor":[1,1,1,1],"metallicFactor":0,"roughnessFactor":1},
                "extensions":{"KHR_materials_unlit":{}}}],
  "meshes":[{"primitives":[{"attributes":{"POSITION":0,"COLOR_0":1},"indices":2,"material":0}]}],
  "nodes":[{"mesh":0}],"scenes":[{"nodes":[0]}],"scene":0
}"#;

fn source() -> Vec<u8> {
    let (pairs, tail) = SOURCE_HEX.as_bytes().as_chunks::<2>();
    assert!(tail.is_empty());
    let bytes: Vec<u8> = pairs
        .iter()
        .map(|pair| u8::from_str_radix(std::str::from_utf8(pair).unwrap(), 16).unwrap())
        .collect();
    assert_eq!(bytes.len(), 112);
    bytes
}

fn colors() -> [[f32; 4]; 3] {
    RGBA.map(|c| c.map(|v| f32::from(v) / 255.))
}

fn reference() -> Stage {
    let mut stage = Stage::default();
    let vertices = POS
        .into_iter()
        .map(|p| Vertex {
            position: Vec3::from_array(p),
            normal: Vec3::Z,
            uv: [0.; 2],
        })
        .collect();
    let mut mesh = MeshData::from_vertices(vertices, vec![0, 1, 2]).unwrap();
    mesh.set_colors(Some(colors().to_vec())).unwrap();
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(Material {
        base_color: [1.; 4],
        metallic: 0.,
        roughness: 1.,
        unlit: true,
        shading_model: ShadingModel::Unlit,
        ..Default::default()
    });
    let node = stage
        .scene
        .add_root(Node::new("independent triangle"))
        .unwrap();
    stage.attach(node, mesh, material).unwrap();
    stage
}

fn frame(stage: &Stage) -> Frame {
    let mut f = stage.extract(Mat4::IDENTITY, Vec3::Z * 2., false).unwrap();
    f.clear = [0.; 4];
    f.post_process.tone_map = ToneMapMode::Linear;
    f
}

fn visible(stage: &Stage) -> SoftwareFramebuffer {
    let frame = frame(stage);
    let pick = frame
        .pick(Ray::new(Vec3::new(0., 0., 2.), -Vec3::Z).unwrap())
        .expect("triangle center is visible");
    assert_eq!(pick.triangle, 0);
    assert!((pick.position - Vec3::new(0., 0., 0.25)).length() < 1e-6);
    let mut image = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    image.render_with_workers(&frame, 1).unwrap();
    image
}

fn exact(stage: &Stage, reference: &SoftwareFramebuffer, label: &str) {
    let image = visible(stage);
    let coverage = reference.depth().iter().filter(|&&d| d < 1.).count();
    let color_diff = image
        .pixels()
        .iter()
        .zip(reference.pixels())
        .filter(|(a, b)| a != b)
        .count();
    let depth_diff = image
        .depth()
        .iter()
        .zip(reference.depth())
        .filter(|(a, b)| a != b)
        .count();
    assert!(coverage > 500);
    assert_eq!((color_diff, depth_diff), (0, 0), "{label}");
    println!(
        "R60 asset CPU {label}: coverage={coverage} color_diff={color_diff} depth_diff={depth_diff} pick=exact"
    );
}

fn embedded() -> Vec<u8> {
    let text = DOC.replace(r#""uri":"./meshopt%20wire.bin","#, "");
    assert!(!text.contains(WIRE));
    let mut json = text.into_bytes();
    json.resize(json.len().next_multiple_of(4), b' ');
    let bin = source();
    let mut out = b"glTF".to_vec();
    out.extend_from_slice(&2_u32.to_le_bytes());
    out.extend_from_slice(
        &u32::try_from(28 + json.len() + bin.len())
            .unwrap()
            .to_le_bytes(),
    );
    out.extend_from_slice(&u32::try_from(json.len()).unwrap().to_le_bytes());
    out.extend_from_slice(b"JSON");
    out.extend_from_slice(&json);
    out.extend_from_slice(&u32::try_from(bin.len()).unwrap().to_le_bytes());
    out.extend_from_slice(b"BIN\0");
    out.extend_from_slice(&bin);
    out
}

#[test]
fn r60_khr_meshopt_rc_native_cpu_and_plain_glb_roundtrip() {
    let independent = visible(&reference());
    let unique = independent
        .pixels()
        .iter()
        .zip(independent.depth())
        .filter(|(_, d)| **d < 1.)
        .map(|(p, _)| [p[0], p[1], p[2]])
        .collect::<std::collections::BTreeSet<_>>();
    assert!(unique.len() > 50, "nonvacuous interpolated vertex color");

    let mut calls = Vec::new();
    let imported = Imported::gltf(DOC, |uri| {
        calls.push(uri.to_owned());
        (uri == WIRE).then(source)
    })
    .unwrap();
    assert_eq!(calls, [WIRE]);
    exact(&imported.stage, &independent, "required sidecar");
    let embedded = Imported::glb(&embedded()).unwrap();
    exact(&embedded.stage, &independent, "required embedded GLB");

    let ordinary = GlbExport::new(&imported.stage).to_bytes().unwrap();
    let json_len = u32::from_le_bytes(ordinary[12..16].try_into().unwrap()) as usize;
    let json = std::str::from_utf8(&ordinary[20..20 + json_len]).unwrap();
    assert!(!json.contains(KHR));
    let asset = assets::load_glb(&ordinary).unwrap();
    assert_eq!(asset.meshes.len(), 1);
    let mesh = &asset.meshes[0].primitives[0].mesh;
    assert_eq!(mesh.indices(), [0, 1, 2]);
    assert_eq!(mesh.colors().unwrap(), &colors());
    let positions: Vec<_> = mesh
        .vertices()
        .iter()
        .map(|v| v.position.to_array())
        .collect();
    assert_eq!(positions, POS);
    assert!(mesh.vertices().iter().all(|v| v.normal == Vec3::Z));
    let reloaded = Imported::glb(&ordinary).unwrap();
    exact(&reloaded.stage, &independent, "ordinary GLB reimport");
    println!(
        "R60 asset CPU plain GLB: bytes={} exact positions/indices/COLOR_0/pixels",
        ordinary.len()
    );
}
