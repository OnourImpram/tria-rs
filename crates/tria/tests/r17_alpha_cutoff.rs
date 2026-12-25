//! glTF MASK cutoffs greater than one are legal and entirely invisible.
#![cfg(feature = "assets")]

use tria::{assets, export::GlbExport, prelude::*};

fn scene_glb(cutoff: &str) -> Vec<u8> {
    // Two separated, unlit, opaque-colored triangles. Only the right-hand
    // primitive has MASK, so dropping the entire scene is not acceptable.
    let json = r#"{"asset":{"version":"2.0"},"extensionsUsed":["KHR_materials_unlit"],
        "buffers":[{"byteLength":72}],
        "bufferViews":[{"buffer":0,"byteLength":36,"target":34962},
                       {"buffer":0,"byteOffset":36,"byteLength":36,"target":34962}],
        "accessors":[
          {"bufferView":0,"type":"VEC3","count":3,"componentType":5126,"min":[-0.9,-0.6,0.25],"max":[-0.1,0.6,0.25]},
          {"bufferView":1,"type":"VEC3","count":3,"componentType":5126,"min":[0.1,-0.6,0.25],"max":[0.9,0.6,0.25]}],
        "materials":[
          {"doubleSided":true,"extensions":{"KHR_materials_unlit":{}},
           "pbrMetallicRoughness":{"baseColorFactor":[0,1,0,1]}},
          {"doubleSided":true,"extensions":{"KHR_materials_unlit":{}},
           "pbrMetallicRoughness":{"baseColorFactor":[1,0,0,1]},
           "alphaMode":"MASK","alphaCutoff":CUTOFF}],
        "meshes":[{"primitives":[
          {"attributes":{"POSITION":0},"material":0},
          {"attributes":{"POSITION":1},"material":1}]}],
        "nodes":[{"mesh":0}],"scenes":[{"nodes":[0]}],"scene":0}"#
        .replace("CUTOFF", cutoff);
    let mut json = json.into_bytes();
    json.resize(json.len().next_multiple_of(4), b' ');
    let bin: Vec<_> = [
        -0.9_f32, -0.6, 0.25, -0.1, -0.6, 0.25, -0.5, 0.6, 0.25, 0.1, -0.6, 0.25, 0.9, -0.6, 0.25,
        0.5, 0.6, 0.25,
    ]
    .into_iter()
    .flat_map(f32::to_le_bytes)
    .collect();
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

fn rendered(frame: &Frame) -> SoftwareFramebuffer {
    let mut image = SoftwareFramebuffer::new(65, 49).unwrap();
    image.render(frame).unwrap();
    image
}

fn unlit_frame(stage: &Stage) -> Frame {
    let mut frame = stage.frame(Mat4::IDENTITY, Vec3::Z).unwrap();
    frame.clear = [0.0; 4];
    frame
}

#[test]
fn legal_fully_masked_gltf_keeps_exact_cutoff_and_visible_peer() {
    for cutoff in [1.0_f32.next_up(), 2.0, f32::MAX] {
        let bytes = scene_glb(&format!("{cutoff:?}"));
        let low = assets::load_glb(&bytes).unwrap();
        assert_eq!(low.materials[1].alpha_mode, assets::AlphaMode::Mask);
        assert_eq!(low.materials[1].alpha_cutoff, cutoff);
        let imported = Imported::glb(&bytes).unwrap();
        assert!(imported.warnings.is_empty());
        let frame = unlit_frame(&imported.stage);
        assert_eq!(frame.draws.len(), 2, "authored geometry must remain");
        let hidden = frame
            .draws
            .iter()
            .find(|d| d.material.fully_masked())
            .unwrap();
        assert_eq!(hidden.material.alpha_cutoff, Some(cutoff));
        // A geometric query intentionally does not test material alpha.
        assert!(
            frame
                .pick(Ray::new(Vec3::new(0.5, 0.0, 1.0), -Vec3::Z).unwrap())
                .is_some()
        );
        let mut reference = frame.clone();
        reference.draws.retain(|d| !d.material.fully_masked());
        let image = rendered(&frame);
        assert_eq!(image, rendered(&reference));
        assert!(image.pixels().contains(&[0, 255, 0, 255]));
        assert!(!image.pixels().contains(&[255, 0, 0, 255]));
        assert!(image.depth().iter().any(|&d| d < 1.0));

        let returned = GlbExport::new(&imported.stage).to_bytes().unwrap();
        let parsed = assets::load_glb(&returned).unwrap();
        assert!(
            parsed
                .materials
                .iter()
                .any(|m| m.alpha_mode == assets::AlphaMode::Mask && m.alpha_cutoff == cutoff)
        );
        let roundtrip = Imported::glb(&returned).unwrap();
        assert_eq!(rendered(&unlit_frame(&roundtrip.stage)), image);
    }
}

#[test]
fn ordinary_cutoffs_keep_both_triangles_and_invalid_cutoffs_fail() {
    for cutoff in ["0", "0.5"] {
        let imported = Imported::glb(&scene_glb(cutoff)).unwrap();
        let image = rendered(&unlit_frame(&imported.stage));
        assert!(image.pixels().contains(&[0, 255, 0, 255]));
        assert!(image.pixels().contains(&[255, 0, 0, 255]));
    }
    for cutoff in ["-0.1", "1e100", "NaN"] {
        assert!(assets::load_glb(&scene_glb(cutoff)).is_err(), "{cutoff}");
        assert!(Imported::glb(&scene_glb(cutoff)).is_err(), "{cutoff}");
    }
}

#[test]
fn scene_json_accepts_same_finite_nonnegative_range_and_preserves_values() {
    for cutoff in [0.0, 0.5, 1.0, 1.0_f32.next_up(), 2.0, f32::MAX] {
        let text = format!(
            r#"{{"materials":[{{"alpha_cutoff":{cutoff:?}}}],"nodes":[{{"primitive":"box","material":0}}]}}"#,
        );
        let doc = SceneDocument::from_json(&text).unwrap();
        assert_eq!(doc.materials[0].alpha_cutoff, Some(cutoff));
        let json = doc.to_json().unwrap();
        let read = SceneDocument::from_json(&json).unwrap();
        assert_eq!(read.materials[0].alpha_cutoff, Some(cutoff));
        let (stage, _) = read.into_stage().unwrap();
        let frame = unlit_frame(&stage);
        assert_eq!(frame.draws[0].material.alpha_cutoff, Some(cutoff));
    }
    let default = SceneDocument::from_json(r#"{"materials":[{}],"nodes":[]}"#).unwrap();
    assert_eq!(default.materials[0].alpha_cutoff, None);
    for cutoff in ["-0.1", "1e100", "NaN"] {
        let text = format!(
            r#"{{"materials":[{{"alpha_cutoff":{cutoff}}}],"nodes":[{{"primitive":"box","material":0}}]}}"#,
        );
        // The structural reader checks numeric representation first; the
        // stage builder validates material ranges, as for other fields.
        assert!(
            SceneDocument::from_json(&text)
                .and_then(|doc| doc.into_stage())
                .is_err(),
            "{cutoff}"
        );
    }
}
