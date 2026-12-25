//! Real Blender Draco bitstreams with additional core glTF accessors.
use serde_json::{Value, json};
#[cfg(feature = "draco")]
use tria_assets::load_glb;
use tria_assets::{Asset, AssetError, Limits, load_gltf_with};

const TRIANGLE: &[u8] = include_bytes!("../fixtures/blender_draco_triangle.glb");
#[cfg(feature = "draco")]
const QUAD: &[u8] = include_bytes!("../fixtures/blender_draco_quad.glb");
#[cfg(feature = "draco")]
const MIXED: &[u8] = include_bytes!("../fixtures/draco_mixed_uv_color.glb");

fn unpack(source: &[u8]) -> (Value, Vec<u8>) {
    let len = u32::from_le_bytes(source[12..16].try_into().unwrap()) as usize;
    let mut doc: Value = serde_json::from_slice(&source[20..20 + len]).unwrap();
    doc["buffers"][0]["uri"] = json!("draco.bin");
    (doc, source[28 + len..].to_vec())
}

fn load(doc: &Value, bytes: &[u8], limits: Limits) -> Result<Asset, AssetError> {
    load_gltf_with(doc.to_string().as_bytes(), limits, |uri| {
        (uri == "draco.bin").then_some(bytes)
    })
}

fn view(doc: &mut Value, bytes: &mut Vec<u8>, payload: &[u8]) -> usize {
    bytes.resize(bytes.len().next_multiple_of(4), 0);
    let views = doc["bufferViews"].as_array_mut().unwrap();
    let at = views.len();
    views.push(json!({"buffer":0,"byteOffset":bytes.len(),"byteLength":payload.len()}));
    bytes.extend_from_slice(payload);
    doc["buffers"][0]["byteLength"] = json!(bytes.len());
    at
}

fn attribute(
    doc: &mut Value,
    bytes: &mut Vec<u8>,
    key: &str,
    shape: &str,
    count: usize,
    component: u32,
    payload: &[u8],
) -> usize {
    let at = view(doc, bytes, payload);
    let a = doc["accessors"].as_array_mut().unwrap();
    let id = a.len();
    a.push(json!({"bufferView":at,"count":count,"componentType":component,"type":shape}));
    doc["meshes"][0]["primitives"][0]["attributes"][key] = json!(id);
    id
}

fn float_bytes(values: &[f32]) -> Vec<u8> {
    values.iter().flat_map(|v| v.to_le_bytes()).collect()
}

fn add_uv_and_colors(doc: &mut Value, bytes: &mut Vec<u8>, count: usize) {
    let uv = (0..count)
        .flat_map(|i| [i as f32 * 0.125, 0.5])
        .collect::<Vec<_>>();
    let colors = (0..count)
        .flat_map(|i| [1., i as f32 * 0.125, 0.25])
        .collect::<Vec<_>>();
    attribute(
        doc,
        bytes,
        "TEXCOORD_0",
        "VEC2",
        count,
        5126,
        &float_bytes(&uv),
    );
    attribute(
        doc,
        bytes,
        "COLOR_0",
        "VEC3",
        count,
        5126,
        &float_bytes(&colors),
    );
}

#[test]
fn optional_draco_uses_the_same_core_fallback_when_decoder_is_disabled() {
    let (mut doc, mut bytes) = unpack(TRIANGLE);
    // These fallback points and indices are the actual decompressed triangle
    // order, not the pre-compression Blender source.
    doc.as_object_mut().unwrap().remove("extensionsRequired");
    let pos = float_bytes(&[-1., 0., 1., 1., 0., 1., 1.0 / 16384.0, 0., -1.]);
    let norm = float_bytes(&[0., 1., 0., 0., 1., 0., 0., 1., 0.]);
    let idx = [0_u16, 1, 2]
        .into_iter()
        .flat_map(u16::to_le_bytes)
        .collect::<Vec<_>>();
    for (i, payload) in [&pos, &norm, &idx].into_iter().enumerate() {
        let at = view(&mut doc, &mut bytes, payload);
        doc["accessors"][i]["bufferView"] = json!(at);
    }
    add_uv_and_colors(&mut doc, &mut bytes, 3);
    let a = load(&doc, &bytes, Limits::default()).unwrap();
    let p = &a.meshes[0].primitives[0];
    assert_eq!(p.mesh.indices(), &[0, 1, 2]);
    assert_eq!(p.mesh.vertices()[1].position.to_array(), [1., 0., 1.]);
    assert_eq!(p.mesh.vertices()[2].uv, [0.25, 0.5]);
    assert_eq!(p.mesh.colors().unwrap()[2], [1., 0.25, 0.25, 1.]);
    #[cfg(feature = "draco")]
    {
        let original = load_glb(TRIANGLE).unwrap();
        let p0 = &original.meshes[0].primitives[0];
        for (x, y) in p.mesh.vertices().iter().zip(p0.mesh.vertices()) {
            assert_eq!((x.position, x.normal), (y.position, y.normal));
        }
    }
}

#[cfg(feature = "draco")]
#[test]
fn actual_mixed_triangle_retains_uv_color_transform_and_pixels() {
    let src = load_glb(TRIANGLE).unwrap();
    let back = load_glb(MIXED).unwrap();
    let a = &src.meshes[0].primitives[0];
    let p = &back.meshes[0].primitives[0];
    assert!(a.mesh.colors().is_none());
    assert_eq!(p.mesh.vertices().len(), 3);
    assert_eq!(p.mesh.indices(), a.mesh.indices());
    for (v, old) in p.mesh.vertices().iter().zip(a.mesh.vertices()) {
        assert_eq!((v.position, v.normal), (old.position, old.normal));
        assert_eq!(v.uv, [0.25, 0.5]);
    }
    assert_eq!(p.uv_sets[&0], vec![[0.25, 0.5]; 3]);
    assert_eq!(p.mesh.colors().unwrap(), &[[1., 0.125, 0.25, 1.]; 3]);
    let material = &back.materials[p.material.unwrap()];
    assert_eq!(material.uv.base_color.offset, [0.125, 0.]);
    let pixels = back
        .decode_texture(material.base_color_texture.unwrap())
        .unwrap();
    assert_eq!((pixels.width, pixels.height), (2, 2));
    assert_eq!(&pixels.pixels[..4], &[255, 0, 0, 255]);
}

#[cfg(feature = "draco")]
#[test]
fn flat_expansion_remaps_mixed_uv_color_and_skin_by_decoded_vertex() {
    let original = load_glb(QUAD).unwrap();
    let a = &original.meshes[0].primitives[0];
    assert_eq!((a.mesh.vertices().len(), a.mesh.indices().len()), (4, 6));
    let (mut doc, mut bytes) = unpack(QUAD);
    let p = &mut doc["meshes"][0]["primitives"][0];
    p["attributes"].as_object_mut().unwrap().remove("NORMAL");
    p["extensions"]["KHR_draco_mesh_compression"]["attributes"]
        .as_object_mut()
        .unwrap()
        .remove("NORMAL");
    add_uv_and_colors(&mut doc, &mut bytes, 4);
    attribute(
        &mut doc,
        &mut bytes,
        "JOINTS_0",
        "VEC4",
        4,
        5121,
        &[0, 0, 0, 0, 1, 0, 0, 0, 2, 0, 0, 0, 3, 0, 0, 0],
    );
    attribute(
        &mut doc,
        &mut bytes,
        "WEIGHTS_0",
        "VEC4",
        4,
        5126,
        &float_bytes(&[
            1., 0., 0., 0., 1., 0., 0., 0., 1., 0., 0., 0., 1., 0., 0., 0.,
        ]),
    );
    let back = load(&doc, &bytes, Limits::default()).unwrap();
    let p = &back.meshes[0].primitives[0];
    assert!(p.flat_normals);
    assert_eq!(p.mesh.vertices().len(), 6);
    for (i, &source) in a.mesh.indices().iter().enumerate() {
        assert_eq!(p.mesh.indices()[i], i as u32);
        assert_eq!(
            p.mesh.vertices()[i].position,
            a.mesh.vertices()[source as usize].position
        );
        assert_eq!(p.mesh.vertices()[i].uv, [source as f32 * 0.125, 0.5]);
        assert_eq!(
            p.mesh.colors().unwrap()[i],
            [1., source as f32 * 0.125, 0.25, 1.]
        );
        assert_eq!(
            p.influences.as_ref().unwrap()[i].joints,
            [source as u16, 0, 0, 0]
        );
    }
    let ok = Limits {
        max_vertices: 6,
        ..Limits::default()
    };
    let short = Limits {
        max_vertices: 5,
        ..Limits::default()
    };
    assert!(load(&doc, &bytes, ok).is_ok());
    assert!(matches!(
        load(&doc, &bytes, short),
        Err(AssetError::Limit(_))
    ));
}

#[cfg(feature = "draco")]
#[test]
fn core_normal_and_tangent_can_accompany_compressed_position() {
    let (mut doc, mut bytes) = unpack(TRIANGLE);
    doc["meshes"][0]["primitives"][0]["extensions"]["KHR_draco_mesh_compression"]["attributes"]
        .as_object_mut()
        .unwrap()
        .remove("NORMAL");
    attribute(
        &mut doc,
        &mut bytes,
        "NORMAL",
        "VEC3",
        3,
        5126,
        &float_bytes(&[0., 1., 0., 0., 1., 0., 0., 1., 0.]),
    );
    attribute(
        &mut doc,
        &mut bytes,
        "TANGENT",
        "VEC4",
        3,
        5126,
        &float_bytes(&[1., 0., 0., 1., 1., 0., 0., 1., 1., 0., 0., 1.]),
    );
    let a = load(&doc, &bytes, Limits::default()).unwrap();
    let p = &a.meshes[0].primitives[0];
    assert!(!p.flat_normals);
    assert!(
        p.mesh
            .vertices()
            .iter()
            .all(|v| v.normal.to_array() == [0., 1., 0.])
    );
    assert_eq!(p.mesh.tangents().unwrap(), &[[1., 0., 0., 1.]; 3]);
}

#[cfg(feature = "draco")]
#[test]
fn mixed_tangent_without_authored_normals_is_ignored_but_still_validated() {
    let (mut doc, mut bytes) = unpack(TRIANGLE);
    let p = &mut doc["meshes"][0]["primitives"][0];
    p["attributes"].as_object_mut().unwrap().remove("NORMAL");
    p["extensions"]["KHR_draco_mesh_compression"]["attributes"]
        .as_object_mut()
        .unwrap()
        .remove("NORMAL");
    attribute(
        &mut doc,
        &mut bytes,
        "TEXCOORD_0",
        "VEC2",
        3,
        5126,
        &float_bytes(&[0., 0., 1., 0., 0.5, 1.]),
    );
    let baseline = load(&doc, &bytes, Limits::default()).unwrap();
    let tangent = attribute(
        &mut doc,
        &mut bytes,
        "TANGENT",
        "VEC4",
        3,
        5126,
        &float_bytes(&[-1., 0., 0., 1., -1., 0., 0., 1., -1., 0., 0., 1.]),
    );
    let decoded = load(&doc, &bytes, Limits::default()).unwrap();
    let p = &decoded.meshes[0].primitives[0];
    let fallback = &baseline.meshes[0].primitives[0];
    assert!(p.flat_normals);
    assert!(p.mesh.tangents().is_none());
    assert_eq!(p.mesh.vertices(), fallback.mesh.vertices());
    assert_eq!(p.mesh.indices(), fallback.mesh.indices());
    assert_eq!(p.uv_sets, fallback.uv_sets);
    let view = doc["accessors"][tangent]["bufferView"].as_u64().unwrap() as usize;
    for (path, value) in [
        (format!("/accessors/{tangent}/type"), json!("VEC3")),
        (format!("/accessors/{tangent}/count"), json!(2)),
        (format!("/bufferViews/{view}/byteLength"), json!(44)),
    ] {
        let mut malformed = doc.clone();
        *malformed.pointer_mut(&path).unwrap() = value;
        assert!(
            load(&malformed, &bytes, Limits::default()).is_err(),
            "{path}"
        );
    }
    let offset = doc["bufferViews"][view]["byteOffset"].as_u64().unwrap() as usize;
    bytes[offset..offset + 4].copy_from_slice(&f32::NAN.to_le_bytes());
    assert!(load(&doc, &bytes, Limits::default()).is_err());
}

#[cfg(feature = "draco")]
#[test]
fn mixed_and_compressed_accessor_metadata_and_bounds_are_checked() {
    let (doc, bytes) = unpack(MIXED);
    let color = doc["meshes"][0]["primitives"][0]["attributes"]["COLOR_0"]
        .as_u64()
        .unwrap() as usize;
    let color_view = doc["accessors"][color]["bufferView"].as_u64().unwrap() as usize;
    for (path, value) in [
        (format!("/accessors/{color}/count"), json!(2)),
        (format!("/accessors/{color}/type"), json!("VEC2")),
        (format!("/bufferViews/{color_view}/byteLength"), json!(16)),
        ("/accessors/0/count".into(), json!(9)),
        ("/accessors/0/type".into(), json!("VEC4")),
        ("/accessors/1/componentType".into(), json!(5121)),
        ("/accessors/2/count".into(), json!(6)),
        ("/accessors/2/type".into(), json!("VEC2")),
    ] {
        let mut x = doc.clone();
        *x.pointer_mut(&path)
            .unwrap_or_else(|| panic!("missing {path}")) = value;
        assert!(load(&x, &bytes, Limits::default()).is_err(), "{path}");
    }
    let mut x = doc.clone();
    x["accessors"][color]["normalized"] = json!(true);
    assert!(load(&x, &bytes, Limits::default()).is_err());
    let mut x = doc.clone();
    x["meshes"][0]["primitives"][0]["extensions"]["KHR_draco_mesh_compression"]["attributes"]["TEXCOORD_1"] =
        json!(1);
    assert!(matches!(
        load(&x, &bytes, Limits::default()),
        Err(AssetError::Invalid(
            "Draco attribute missing primitive declaration"
        ))
    ));
}
