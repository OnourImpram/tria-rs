//! Published glTF requires tangents and their morph deltas to be ignored
//! when triangle normals are implicit. Keep validation and authored normals.
#![cfg(feature = "assets")]

use tria::{assets, export::GlbExport, prelude::*, render::encode_png};

#[derive(Clone, Copy)]
struct Fixture {
    normal: bool,
    tangent: Option<[f32; 4]>,
    morph: bool,
    normal_map: bool,
    mode: u32,
    corrupt: Option<&'static str>,
}

impl Default for Fixture {
    fn default() -> Self {
        Self {
            normal: false,
            tangent: None,
            morph: false,
            normal_map: true,
            mode: 4,
            corrupt: None,
        }
    }
}

fn glb(f: Fixture) -> Vec<u8> {
    let image = encode_png(1, 1, &[218, 128, 218, 255]).unwrap();
    let bin_size = 180 + image.len();
    let normal = if f.normal { r#","NORMAL":2"# } else { "" };
    let tangent = if f.tangent.is_some() {
        r#","TANGENT":3"#
    } else {
        ""
    };
    let morph = if f.morph {
        r#","targets":[{"TANGENT":4}]"#
    } else {
        ""
    };
    let weights = if f.morph {
        r#","weights":[1],"extras":{"targetNames":["Turn"]}"#
    } else {
        ""
    };
    let normal_map = if f.normal_map {
        r#","normalTexture":{"index":0}"#
    } else {
        ""
    };
    let json = r#"{
       "asset":{"version":"2.0"},"extensionsUsed":["KHR_lights_punctual"],
       "extensions":{"KHR_lights_punctual":{"lights":[{"type":"directional","color":[1,1,1],"intensity":4}]}},
       "buffers":[{"byteLength":BIN_SIZE}],
       "bufferViews":[
         {"buffer":0,"byteLength":36,"target":34962},
         {"buffer":0,"byteOffset":36,"byteLength":24,"target":34962},
         {"buffer":0,"byteOffset":60,"byteLength":36,"target":34962},
         {"buffer":0,"byteOffset":96,"byteLength":TAN_BYTES,"target":34962},
         {"buffer":0,"byteOffset":144,"byteLength":DELTA_BYTES,"target":34962},
         {"buffer":0,"byteOffset":180,"byteLength":PNG_SIZE}],
       "accessors":[
         {"bufferView":0,"type":"VEC3","count":3,"componentType":5126,"min":[-0.75,-0.75,0.25],"max":[0.75,0.75,0.25]},
         {"bufferView":1,"type":"VEC2","count":3,"componentType":5126},
         {"bufferView":2,"type":"VEC3","count":3,"componentType":5126},
         {"bufferView":3,"type":"TAN_SHAPE","count":TAN_COUNT,"componentType":TAN_COMPONENT},
         {"bufferView":4,"type":"DELTA_SHAPE","count":DELTA_COUNT,"componentType":5126}],
       "images":[{"bufferView":5,"mimeType":"image/png"}],"textures":[{"source":0}],
       "materials":[{"pbrMetallicRoughness":{"baseColorFactor":[0.8,0.8,0.8,1],"metallicFactor":0,"roughnessFactor":0.8},
                     "doubleSided":true NORMAL_MAP}],
       "meshes":[{"primitives":[{"attributes":{"POSITION":0,"TEXCOORD_0":1 HAS_NORMAL HAS_TANGENT},
                                 "material":0,"mode":PRIMITIVE_MODE HAS_MORPH} ] HAS_WEIGHTS}],
       "nodes":[{"mesh":0},{"rotation":[0,0.38941834,0,0.921061],"extensions":{"KHR_lights_punctual":{"light":0}}}],
       "scenes":[{"nodes":[0,1]}],"scene":0
    }"#
        .replace("BIN_SIZE", &bin_size.to_string())
        .replace("PNG_SIZE", &image.len().to_string())
        .replace("HAS_NORMAL", normal)
        .replace("HAS_TANGENT", tangent)
        .replace("HAS_MORPH", morph)
        .replace("HAS_WEIGHTS", weights)
        .replace("NORMAL_MAP", normal_map)
        .replace("PRIMITIVE_MODE", &f.mode.to_string())
        .replace("TAN_BYTES", if f.corrupt == Some("tangent span") { "44" } else { "48" })
        .replace("TAN_SHAPE", if f.corrupt == Some("tangent shape") { "VEC3" } else { "VEC4" })
        .replace("TAN_COUNT", if f.corrupt == Some("tangent count") { "2" } else { "3" })
        .replace("TAN_COMPONENT", if f.corrupt == Some("tangent component") { "5121" } else { "5126" })
        .replace("DELTA_BYTES", if f.corrupt == Some("delta span") { "32" } else { "36" })
        .replace("DELTA_SHAPE", if f.corrupt == Some("delta shape") { "VEC4" } else { "VEC3" })
        .replace("DELTA_COUNT", if f.corrupt == Some("delta count") { "2" } else { "3" });
    let mut json = json.into_bytes();
    json.resize(json.len().next_multiple_of(4), b' ');
    let mut t = f.tangent.unwrap_or([1., 0., 0., 1.]);
    if f.corrupt == Some("tangent finite") {
        t[0] = f32::NAN;
    }
    let mut delta = [-1., 1., 0.];
    if f.corrupt == Some("delta finite") {
        delta[0] = f32::INFINITY;
    }
    let mut bin = Vec::new();
    for values in [
        &[-0.75_f32, -0.75, 0.25, 0.75, -0.75, 0.25, 0., 0.75, 0.25][..],
        &[0., 0., 1., 0., 0.5, 1.],
        &[0., 0., 1., 0., 0., 1., 0., 0., 1.],
        &t.repeat(3),
        &delta.repeat(3),
    ] {
        bin.extend(values.iter().flat_map(|v| v.to_le_bytes()));
    }
    assert_eq!(bin.len(), 180);
    bin.extend(image);
    bin.resize(bin.len().next_multiple_of(4), 0);
    let mut glb = b"glTF".to_vec();
    glb.extend(2_u32.to_le_bytes());
    glb.extend(((28 + json.len() + bin.len()) as u32).to_le_bytes());
    glb.extend((json.len() as u32).to_le_bytes());
    glb.extend(b"JSON");
    glb.extend(json);
    glb.extend((bin.len() as u32).to_le_bytes());
    glb.extend(b"BIN\0");
    glb.extend(bin);
    glb
}

fn render(model: &Imported) -> SoftwareFramebuffer {
    let mut frame = model.stage.frame(Mat4::IDENTITY, Vec3::Z * 2.).unwrap();
    frame.clear = [0.; 4];
    let mut pixels = SoftwareFramebuffer::new(81, 63).unwrap();
    pixels.render(&frame).unwrap();
    pixels
}

#[test]
fn flat_normals_ignore_authored_tangent_orientation_and_reexport_fallback() {
    let fallback_asset = assets::load_glb(&glb(Fixture::default())).unwrap();
    let fallback = Imported::from_asset(&fallback_asset).unwrap();
    let image = render(&fallback);
    assert!(image.depth().iter().filter(|&&d| d < 1.).count() > 100);
    for tangent in [[1., 0., 0., 1.], [-1., 0., 0., 1.], [0., 1., 0., 1.]] {
        let bytes = glb(Fixture {
            tangent: Some(tangent),
            ..Default::default()
        });
        let asset = assets::load_glb(&bytes).unwrap();
        let p = &asset.meshes[0].primitives[0];
        assert!(p.flat_normals);
        assert!(p.mesh.tangents().is_none());
        assert_eq!(
            p.mesh.vertices(),
            fallback_asset.meshes[0].primitives[0].mesh.vertices()
        );
        let imported = Imported::from_asset(&asset).unwrap();
        assert!(image == render(&imported), "ignored tangent {tangent:?}");
        let exported = GlbExport::new(&imported.stage).to_bytes().unwrap();
        let back = assets::load_glb(&exported).unwrap();
        let p = &back.meshes[0].primitives[0];
        // Export can carry the now-generated flat normals but must not make
        // the discarded authored tangent semantically active.
        assert!(p.mesh.tangents().is_none());
        assert!(image == render(&Imported::from_asset(&back).unwrap()));
    }
}

#[test]
fn flat_normals_ignore_tangent_morph_deltas_without_shifting_slots_or_weights() {
    let bytes = glb(Fixture {
        tangent: Some([1., 0., 0., 1.]),
        morph: true,
        ..Default::default()
    });
    let asset = assets::load_glb(&bytes).unwrap();
    let p = &asset.meshes[0].primitives[0];
    assert_eq!(asset.meshes[0].weights, [1.]);
    assert_eq!(p.morph_targets.len(), 1);
    assert_eq!(p.mesh.morph_targets()[0].name.as_deref(), Some("Turn"));
    assert!(p.mesh.morph_targets()[0].tangent_deltas.is_empty());
    assert!(p.mesh.tangents().is_none());
    assert!(p.morphed(&[1.]).unwrap().tangents().is_none());
    let imported = Imported::from_asset(&asset).unwrap();
    let fallback = Imported::glb(&glb(Fixture::default())).unwrap();
    assert!(render(&imported) == render(&fallback));
}

#[test]
fn authored_normals_keep_tangent_and_morph_semantics_nontriangles_unchanged() {
    let fallback = Imported::glb(&glb(Fixture {
        normal: true,
        ..Default::default()
    }))
    .unwrap();
    let tangent = [-1., 0., 0., 1.];
    let bytes = glb(Fixture {
        normal: true,
        tangent: Some(tangent),
        ..Default::default()
    });
    let asset = assets::load_glb(&bytes).unwrap();
    let p = &asset.meshes[0].primitives[0];
    assert!(!p.flat_normals);
    assert_eq!(p.mesh.tangents().unwrap(), &[tangent; 3]);
    assert!(render(&fallback) != render(&Imported::from_asset(&asset).unwrap()));
    let bytes = glb(Fixture {
        normal: true,
        tangent: Some([1., 0., 0., 1.]),
        morph: true,
        ..Default::default()
    });
    let asset = assets::load_glb(&bytes).unwrap();
    let p = &asset.meshes[0].primitives[0];
    assert_eq!(
        p.mesh.morph_targets()[0].tangent_deltas,
        vec![[-1., 1., 0.]; 3]
    );
    assert_eq!(
        p.morphed(&[1.]).unwrap().tangents().unwrap(),
        &[[0., 1., 0., 1.]; 3]
    );
    assert!(render(&fallback) != render(&Imported::from_asset(&asset).unwrap()));
    for mode in [0, 3] {
        let asset = assets::load_glb(&glb(Fixture {
            mode,
            tangent: Some(tangent),
            ..Default::default()
        }))
        .unwrap();
        let p = &asset.meshes[0].primitives[0];
        assert!(!p.flat_normals);
        assert_eq!(p.mesh.tangents().unwrap(), &[tangent; 3]);
    }
    let plain = Imported::glb(&glb(Fixture {
        normal_map: false,
        ..Default::default()
    }))
    .unwrap();
    let ignored = Imported::glb(&glb(Fixture {
        normal_map: false,
        tangent: Some(tangent),
        ..Default::default()
    }))
    .unwrap();
    assert!(render(&plain) == render(&ignored));
}

#[test]
fn ignored_tangent_streams_are_still_validated_before_discard() {
    let tangent = Some([1., 0., 0., 1.]);
    for corrupt in [
        "tangent shape",
        "tangent count",
        "tangent component",
        "tangent span",
        "tangent finite",
    ] {
        let bytes = glb(Fixture {
            tangent,
            corrupt: Some(corrupt),
            ..Default::default()
        });
        assert!(assets::load_glb(&bytes).is_err(), "{corrupt}");
    }
    for corrupt in ["delta shape", "delta count", "delta span", "delta finite"] {
        let bytes = glb(Fixture {
            tangent,
            morph: true,
            corrupt: Some(corrupt),
            ..Default::default()
        });
        assert!(assets::load_glb(&bytes).is_err(), "{corrupt}");
    }
    let bytes = glb(Fixture {
        morph: true,
        ..Default::default()
    });
    assert!(matches!(
        assets::load_glb(&bytes),
        Err(assets::AssetError::Invalid(
            "morph tangent without base tangent"
        ))
    ));
}
