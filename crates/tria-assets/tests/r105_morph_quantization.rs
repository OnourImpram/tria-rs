//! R105 Khronos glTF quantized morph semantic validation, authored wire fixtures and exact retained controls.
//! Old implementations accept all 35 invalid semantic component combinations;
//! corrected implementations reject them without changing valid signed/FLOAT deltas.
use serde_json::{Value, json};
use std::fmt::Write as _;
use tria_assets::{Asset, AssetError, Limits, Primitive, load_gltf_with};

const CORPUS: &str = include_str!("../fixtures/r105-morph-quantization.json");
const BAD: AssetError = AssetError::Invalid("invalid attribute component or normalization");

fn cases() -> Vec<Value> {
    let mut doc: Value = serde_json::from_str(CORPUS).unwrap();
    assert_eq!(doc["schema"], "r105-gltf-quantized-morph-semantic-v1");
    assert_eq!(
        doc["khronosCommit"],
        "70b5e4101725950fb8f3f94dd72c37e758ce5daf"
    );
    assert_eq!(
        doc["khronosSha256"],
        "f59a411d42b52ff7099b98d57fcb2bf4cb2835e7f543d55ab2b08e40c9bec6dc"
    );
    let rows = doc["cases"].as_array_mut().unwrap();
    assert_eq!(rows.len(), 92);
    std::mem::take(rows)
}
fn unhex(s: &str) -> Vec<u8> {
    let (chunks, tail) = s.as_bytes().as_chunks::<2>();
    assert!(tail.is_empty());
    chunks
        .iter()
        .map(|c| u8::from_str_radix(std::str::from_utf8(c).unwrap(), 16).unwrap())
        .collect()
}
fn hex(bytes: &[u8]) -> String {
    let mut out = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        write!(&mut out, "{b:02x}").unwrap();
    }
    out
}
fn fnv(bytes: &[u8]) -> String {
    let h = bytes.iter().fold(0xcbf29ce484222325_u64, |n, b| {
        (n ^ u64::from(*b)).wrapping_mul(0x100000001b3)
    });
    format!("{h:016x}")
}
fn glb(doc: &Value, bin: &[u8]) -> Vec<u8> {
    let mut doc = doc.clone();
    doc["buffers"][0].as_object_mut().unwrap().remove("uri");
    let mut json = serde_json::to_vec(&doc).unwrap();
    json.resize(json.len().next_multiple_of(4), b' ');
    let padded = bin.len().next_multiple_of(4);
    let total = 28 + json.len() + padded;
    let mut out = b"glTF".to_vec();
    for n in [2, total, json.len()] {
        out.extend(u32::try_from(n).unwrap().to_le_bytes());
    }
    out.extend(b"JSON");
    out.extend(json);
    out.extend(u32::try_from(padded).unwrap().to_le_bytes());
    out.extend(b"BIN\0");
    out.extend(bin);
    out.resize(total, 0);
    out
}
fn limits(case: &Value) -> Limits {
    let mut limits = Limits::default();
    if let Some(n) = case["caps"]["max_samples"].as_u64() {
        limits.max_samples = usize::try_from(n).unwrap();
    }
    if let Some(n) = case["caps"]["max_vertices"].as_u64() {
        limits.max_vertices = usize::try_from(n).unwrap();
    }
    limits
}
fn load(
    case: &Value,
    doc: &Value,
    bin: &[u8],
) -> (Result<Asset, AssetError>, Result<Asset, AssetError>) {
    let text = serde_json::to_vec(doc).unwrap();
    let mut calls = 0;
    let json = load_gltf_with(&text, limits(case), |uri| {
        calls += 1;
        assert_eq!(uri, "morph.bin");
        Some(bin)
    });
    assert_eq!(calls, 1);
    let glb_bytes = glb(doc, bin);
    let binary = load_gltf_with(&glb_bytes, limits(case), |_| {
        panic!("standalone GLB must not resolve sidecars")
    });
    (json, binary)
}
fn bits(values: &Value) -> Vec<u32> {
    values
        .as_array()
        .unwrap()
        .iter()
        .map(|v| u32::try_from(v.as_u64().unwrap()).unwrap())
        .collect()
}
fn primitive(asset: &Asset) -> &Primitive {
    assert_eq!(asset.meshes.len(), 1);
    assert_eq!(asset.meshes[0].primitives.len(), 1);
    assert_eq!(asset.meshes[0].weights, [0.25]);
    assert_eq!(asset.nodes[0].weights.as_deref(), Some(&[0.5][..]));
    &asset.meshes[0].primitives[0]
}
fn reference(case: &Value, bin: &[u8]) -> (Value, Vec<u8>) {
    let mut doc = case["doc"].clone();
    let target = usize::try_from(case["targetAccessor"].as_u64().unwrap()).unwrap();
    let vals = bits(&case["deltaBits"]);
    let mut bytes = bin.to_vec();
    bytes.resize(bytes.len().next_multiple_of(4), 0);
    let at = bytes.len();
    bytes.extend(vals.iter().flat_map(|v| v.to_le_bytes()));
    let views = doc["bufferViews"].as_array_mut().unwrap();
    let index = views.len();
    views.push(json!({"buffer":0,"byteOffset":at,"byteLength":36,"target":34962}));
    doc["buffers"][0]["byteLength"] = json!(bytes.len());
    let mut a =
        json!({"bufferView":index,"componentType":5126,"count":3,"type":"VEC3","normalized":false});
    if case["semantic"] == "POSITION" {
        let f: Vec<_> = vals.iter().copied().map(f32::from_bits).collect();
        let mins: [f32; 3] = std::array::from_fn(|c| {
            f[c..]
                .iter()
                .step_by(3)
                .copied()
                .fold(f32::INFINITY, f32::min)
        });
        let maxs: [f32; 3] = std::array::from_fn(|c| {
            f[c..]
                .iter()
                .step_by(3)
                .copied()
                .fold(f32::NEG_INFINITY, f32::max)
        });
        a["min"] = json!(mins);
        a["max"] = json!(maxs);
    }
    doc["accessors"][target] = a;
    (doc, bytes)
}
fn snapshot(asset: &Asset, case: &Value) -> (Vec<u32>, Vec<u32>) {
    let p = primitive(asset);
    assert!(!p.flat_normals);
    let base: Vec<_> = p
        .mesh
        .vertices()
        .iter()
        .flat_map(|v| v.position.to_array().map(f32::to_bits))
        .collect();
    assert_eq!(base, bits(&case["baseBits"]));
    assert_eq!(p.mesh.morph_targets().len(), 1);
    assert_eq!(p.morph_targets.len(), 1);
    let t = &p.mesh.morph_targets()[0];
    assert_eq!(t.name.as_deref(), Some("Delta"));
    let stream = match case["semantic"].as_str().unwrap() {
        "POSITION" => {
            assert!(t.normal_deltas.is_empty() && t.tangent_deltas.is_empty());
            assert_eq!(
                p.morph_targets[0]
                    .positions
                    .as_ref()
                    .unwrap()
                    .iter()
                    .map(|v| v.to_array())
                    .collect::<Vec<_>>(),
                t.position_deltas
            );
            assert!(p.morph_targets[0].normals.is_none());
            &t.position_deltas
        }
        "NORMAL" => {
            assert!(t.position_deltas.is_empty() && t.tangent_deltas.is_empty());
            assert_eq!(
                p.morph_targets[0]
                    .normals
                    .as_ref()
                    .unwrap()
                    .iter()
                    .map(|v| v.to_array())
                    .collect::<Vec<_>>(),
                t.normal_deltas
            );
            assert!(p.morph_targets[0].positions.is_none());
            &t.normal_deltas
        }
        "TANGENT" => {
            assert!(t.position_deltas.is_empty() && t.normal_deltas.is_empty());
            assert!(p.morph_targets[0].positions.is_none() && p.morph_targets[0].normals.is_none());
            &t.tangent_deltas
        }
        _ => panic!("invalid fixture semantic"),
    };
    let observed: Vec<_> = stream.iter().flatten().copied().map(f32::to_bits).collect();
    assert_eq!(observed, bits(&case["deltaBits"]));
    (base, observed)
}
fn observed(case: &Value, bin: &[u8], ordinary: Asset, binary: Asset, old: bool) {
    let (base, delta) = snapshot(&ordinary, case);
    assert_eq!((base.clone(), delta.clone()), snapshot(&binary, case));
    let p = primitive(&ordinary);
    let q = primitive(&binary);
    assert_eq!(p.mesh, q.mesh);
    let (doc, bytes) = reference(case, bin);
    let (rj, rb) = load(case, &doc, &bytes);
    let rj = rj.unwrap();
    let rb = rb.unwrap();
    assert_eq!((base.clone(), delta.clone()), snapshot(&rj, case));
    assert_eq!((base.clone(), delta.clone()), snapshot(&rb, case));
    assert_eq!(p.mesh, primitive(&rj).mesh);
    assert_eq!(p.mesh, primitive(&rb).mesh);
    let rest = p.mesh.clone();
    for weight in [0., 0.25, 0.5, 1.] {
        let a = p.morphed(&[weight]).unwrap();
        assert_eq!(a, q.morphed(&[weight]).unwrap());
        assert_eq!(a, primitive(&rj).morphed(&[weight]).unwrap());
        assert_eq!(a, primitive(&rb).morphed(&[weight]).unwrap());
        assert!(a.morph_targets().is_empty());
    }
    assert_eq!(p.mesh, rest);
    marker(
        case,
        bin,
        json!({"old":old,"accepted":true,"baseBits":base,"deltaBits":delta,"floatReferenceExact":true,"posesExact":true,"restUnchanged":true}),
    );
}
fn marker(case: &Value, bin: &[u8], result: Value) {
    println!(
        "R105_MORPH_QUANT_NATIVE {}",
        json!({
            "case":case["case"],"semantic":case["semantic"],"status":case["status"],
            "wireFNV64":fnv(bin),"wireBytes":bin.len(),"wireHex":hex(bin),"result":result,
        })
    );
}
fn deny(case: &Value, bin: &[u8], a: AssetError, b: AssetError) {
    assert_eq!(a, b);
    assert_eq!(a.to_string(), case["expectedError"].as_str().unwrap());
    marker(
        case,
        bin,
        json!({"old":false,"accepted":false,"error":a.to_string()}),
    );
}
fn in_scope(c: &Value, status: &str) -> bool {
    c["status"] == status && (cfg!(feature = "draco") || c["draco"] == false)
}
#[test]
fn r105_quantized_morph_legal_controls() {
    let mut seen = 0;
    for c in cases().iter().filter(|c| in_scope(c, "legal")) {
        let bin = unhex(c["bin"].as_str().unwrap());
        let (a, b) = load(c, &c["doc"], &bin);
        observed(c, &bin, a.unwrap(), b.unwrap(), false);
        seen += 1;
    }
    assert_eq!(seen, if cfg!(feature = "draco") { 35 } else { 29 });
}
#[test]
fn r105_quantized_morph_retains_existing_denials() {
    let mut seen = 0;
    for c in cases().iter().filter(|c| in_scope(c, "retained-denial")) {
        let bin = unhex(c["bin"].as_str().unwrap());
        let (a, b) = load(c, &c["doc"], &bin);
        deny(c, &bin, a.unwrap_err(), b.unwrap_err());
        seen += 1;
    }
    assert_eq!(seen, 22);
}
#[test]
fn r105_quantized_morph_requires_semantic_component_validation() {
    let (mut seen, mut accepted) = (0, 0);
    for c in cases().iter().filter(|c| in_scope(c, "old-accept")) {
        let bin = unhex(c["bin"].as_str().unwrap());
        let (a, b) = load(c, &c["doc"], &bin);
        match (a, b) {
            (Ok(a), Ok(b)) => {
                observed(c, &bin, a, b, true);
                accepted += 1;
            }
            (Err(a), Err(b)) => {
                assert_eq!(a, BAD);
                assert_eq!(b, BAD);
                deny(c, &bin, a, b);
            }
            _ => panic!("JSON/GLB admission disagreement: {}", c["case"]),
        }
        seen += 1;
    }
    assert_eq!(seen, if cfg!(feature = "draco") { 35 } else { 32 });
    assert_eq!(accepted, 0, "R105_MORPH_SEMANTIC_REQUIRED");
}
