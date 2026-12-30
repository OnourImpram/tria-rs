//! Frozen R99 existing local textured glTF reference and true legacy rejection.
//! The old native fixture calls only APIs already in the admitted main.
use super::*;
use std::borrow::Cow;

pub(super) const BIN_NAME: &str = "R99Geometry.bin";
pub(super) const PNG_NAME: &str = "R99Texture.png";
pub(super) const NODE: &str = "R99TexturedTile";
const SOURCE: &str = r#"{"asset":{"version":"2.0","generator":"R99 independently authored literal textured glTF trio"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R99TexturedTile","mesh":0}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2},"indices":3,"material":0}]}],"materials":[{"name":"R99NearestPNG","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,1,1,1],"baseColorTexture":{"index":0}}}],"samplers":[{"magFilter":9728,"minFilter":9728,"wrapS":33071,"wrapT":33071}],"textures":[{"sampler":0,"source":0}],"images":[{"uri":"R99Texture.png","mimeType":"image/png"}],"buffers":[{"byteLength":408,"uri":"R99Geometry.bin"}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":144,"target":34962},{"buffer":0,"byteOffset":144,"byteLength":144,"target":34962},{"buffer":0,"byteOffset":288,"byteLength":96,"target":34962},{"buffer":0,"byteOffset":384,"byteLength":24,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":12,"type":"VEC3","min":[-1,-1,0],"max":[1,1,0]},{"bufferView":1,"componentType":5126,"count":12,"type":"VEC3"},{"bufferView":2,"componentType":5126,"count":12,"type":"VEC2"},{"bufferView":3,"componentType":5123,"count":12,"type":"SCALAR"}]}"#;
const PNG_URI: &str = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAYAAABytg0kAAAAHUlEQVR4AQESAO3/AP8AAP8A/wD/AAAA/////wD/R8oI+COQcloAAAAASUVORK5CYII=";
const BIN_URI: &str = "data:application/octet-stream;base64,AACAvwAAgL8AAAAAAACAvgAAgL8AAAAAAAAgvwAAgL4AAAAAAACAPgAAgL8AAAAAAACAPwAAgL8AAAAAAAAgPwAAgL4AAAAAAACAvwAAgD4AAAAAAACAvgAAgD4AAAAAAAAgvwAAgD8AAAAAAACAPgAAgD4AAAAAAACAPwAAgD4AAAAAAAAgPwAAgD8AAAAAAAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AACAPgAAgD4AAIA+AACAPgAAgD4AAIA+AABAPwAAgD4AAEA/AACAPgAAQD8AAIA+AACAPgAAQD8AAIA+AABAPwAAgD4AAEA/AABAPwAAQD8AAEA/AABAPwAAQD8AAEA/AAABAAIAAwAEAAUABgAHAAgACQAKAAsA";
const PNG: [u8; 86] = [
    137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82, 0, 0, 0, 2, 0, 0, 0, 2, 8, 6, 0,
    0, 0, 114, 182, 13, 36, 0, 0, 0, 29, 73, 68, 65, 84, 120, 1, 1, 18, 0, 237, 255, 0, 255, 0, 0,
    255, 0, 255, 0, 255, 0, 0, 0, 255, 255, 255, 255, 0, 255, 71, 202, 8, 248, 35, 144, 114, 90, 0,
    0, 0, 0, 73, 69, 78, 68, 174, 66, 96, 130,
];
const POS: [f32; 36] = [
    -1.0, -1.0, 0.0, -0.25, -1.0, 0.0, -0.625, -0.25, 0.0, 0.25, -1.0, 0.0, 1.0, -1.0, 0.0, 0.625,
    -0.25, 0.0, -1.0, 0.25, 0.0, -0.25, 0.25, 0.0, -0.625, 1.0, 0.0, 0.25, 0.25, 0.0, 1.0, 0.25,
    0.0, 0.625, 1.0, 0.0,
];
const UV: [f32; 24] = [
    0.25, 0.25, 0.25, 0.25, 0.25, 0.25, 0.75, 0.25, 0.75, 0.25, 0.75, 0.25, 0.25, 0.75, 0.25, 0.75,
    0.25, 0.75, 0.75, 0.75, 0.75, 0.75, 0.75, 0.75,
];
pub(super) const PAIR_ERROR: &str =
    "unsupported asset feature: external image dependencies in buffer-only glTF inspection";
const SOURCE_DENIAL: &str = "Open a supported local static triangle-mesh GLB with visible meshes.";
const VIEW: [u32; 2] = [128, 96];

pub(super) struct Fixture {
    pub trio: String,
    pub pair: String,
    pub embedded: String,
    pub bin: Vec<u8>,
    pub png: Vec<u8>,
}

pub(super) fn fixtures() -> Fixture {
    let mut bin = Vec::new();
    for n in POS {
        bin.extend_from_slice(&n.to_le_bytes());
    }
    for _ in 0..12 {
        for n in [0.0_f32, 0.0, 1.0] {
            bin.extend_from_slice(&n.to_le_bytes());
        }
    }
    for n in UV {
        bin.extend_from_slice(&n.to_le_bytes());
    }
    for n in 0_u16..12 {
        bin.extend_from_slice(&n.to_le_bytes());
    }
    assert_eq!(bin.len(), 408);
    let trio = SOURCE.to_owned();
    let pair = trio.replace(PNG_NAME, PNG_URI);
    let embedded = pair.replace(BIN_NAME, BIN_URI);
    assert_eq!([trio.len(), pair.len(), embedded.len()], [1276, 1400, 1966]);
    Fixture {
        trio,
        pair,
        embedded,
        bin,
        png: PNG.to_vec(),
    }
}

pub(super) fn output() -> Option<std::path::PathBuf> {
    let out = std::env::var_os("TRIA_R99_STUDIO_NATIVE_EVIDENCE").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(dir.is_dir());
    }
    out
}

pub(super) fn save(out: &Option<std::path::PathBuf>, name: &str, bytes: &[u8]) {
    if let Some(dir) = out {
        let p = dir.join(name);
        assert!(!p.exists());
        std::fs::write(p, bytes).unwrap();
    }
}

fn exact_asset(parsed: &tria_assets::ParsedGltf, f: &Fixture) {
    let a = parsed.asset();
    assert_eq!(
        (
            a.nodes.len(),
            a.meshes.len(),
            a.materials.len(),
            a.images.len(),
            a.textures.len()
        ),
        (1, 1, 1, 1, 1)
    );
    assert!(a.animations.is_empty() && a.skins.is_empty());
    assert_eq!(a.nodes[0].name, NODE);
    assert_eq!(a.nodes[0].mesh, Some(0));
    assert_eq!(a.meshes[0].primitives.len(), 1);
    let p = &a.meshes[0].primitives[0];
    assert_eq!(p.mesh.topology(), Topology::TriangleList);
    assert_eq!(p.mesh.indices(), &(0_u32..12).collect::<Vec<_>>());
    assert_eq!(p.material, Some(0));
    for (i, v) in p.mesh.vertices().iter().enumerate() {
        assert_eq!(
            v.position,
            Vec3::new(POS[3 * i], POS[3 * i + 1], POS[3 * i + 2])
        );
        assert_eq!(v.normal, Vec3::Z);
        assert_eq!(v.uv, [UV[2 * i], UV[2 * i + 1]]);
    }
    assert_eq!(p.mesh.vertices().len(), 12);
    assert!(a.materials[0].unlit && a.materials[0].base_color_texture == Some(0));
    assert_eq!(a.materials[0].base_color, [1.0; 4]);
    assert_eq!(a.textures[0].image, 0);
    assert!(matches!(&a.images[0],tria_assets::Image::Encoded(bytes) if bytes == &f.png));
    assert_eq!(
        parsed.texture_filters(),
        &[tria_assets::GltfTextureFilter::Nearest]
    );
    assert_eq!(parsed.texture_linear_level_zero(), &[false]);
}

fn pixels(frame: &Frame, fresh: bool) -> (Vec<u8>, Vec<u8>) {
    assert_eq!(frame.draws.len(), 1);
    let d = &frame.draws[0];
    assert_eq!(d.mesh.triangle_count(), 4);
    assert_eq!(d.mesh.vertices().len(), 12);
    let t = d
        .material
        .texture
        .as_ref()
        .expect("actual decoded renderer texture");
    assert_eq!((t.width(), t.height()), (2, 2));
    assert_eq!(
        t.rgba(),
        &[
            255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 255, 255, 0, 255
        ]
    );
    assert_eq!(t.filter(), tria::render::TextureFilter::Nearest);
    let mut fb = SoftwareFramebuffer::new(VIEW[0], VIEW[1]).unwrap();
    fb.render(frame).unwrap();
    let rgba = fb.rgba8().to_vec();
    let depth: Vec<u8> = fb.depth().iter().flat_map(|x| x.to_le_bytes()).collect();
    assert_eq!(rgba.len(), 49152);
    assert_eq!(depth.len(), rgba.len());
    assert!(fb.depth().iter().any(|x| *x < 1.0) && fb.depth().iter().all(|x| x.is_finite()));
    if fresh {
        let mut counts = [0_usize; 4];
        for p in rgba.as_chunks::<4>().0 {
            let [r, g, b, _] = p.map(u16::from);
            counts[0] += usize::from(r > 100 && r > 2 * g && r > 2 * b);
            counts[1] += usize::from(g > 100 && g > 2 * r && g > 2 * b);
            counts[2] += usize::from(b > 100 && b > 2 * r && b > 2 * g);
            counts[3] += usize::from(r > 100 && g > 100 && r > 2 * b && g > 2 * b);
        }
        assert!(
            counts.iter().all(|n| *n > 8),
            "four high-margin actual sampled colors: {counts:?}"
        );
    }
    (rgba, depth)
}

#[derive(Debug, PartialEq)]
pub(super) struct Shot {
    pub rgba: Vec<u8>,
    pub depth: Vec<u8>,
    pub document: String,
    pub tree: String,
    pub omissions: String,
    pub id: u64,
}

pub(super) fn shot(
    e: &mut Exhibit,
    out: &Option<std::path::PathBuf>,
    name: &str,
    fresh: bool,
) -> Shot {
    assert_eq!(e.mode(), SCENE_COUNT);
    assert_eq!(
        e.static_glb_export_readiness(),
        StaticGlbExportReadiness::UnsupportedSource
    );
    assert_eq!(
        e.export_static_glb().err().unwrap().to_string(),
        SOURCE_DENIAL
    );
    assert!(!e.static_local_glb && !e.gizmo_visible && !e.gizmo.is_dragging());
    let nodes = e.stage.scene.world_nodes().unwrap();
    assert_eq!(nodes.len(), 1);
    let id = nodes[0].id;
    assert!(nodes[0].visible && nodes[0].parent.is_none());
    assert_eq!(e.stage.scene.node(id).unwrap().name(), NODE);
    let chosen = e.chosen;
    let history = (e.history.undo_len(), e.history.redo_len());
    if fresh {
        assert_eq!(history, (0, 0));
        assert!(chosen.is_none());
    }
    let focus = e.focus;
    let distance = e.distance;
    let (frame, _) = e
        .frame_sized(VIEW[0], VIEW[1], 0.0, 0.0, 0.0, 1.0, -0.28)
        .unwrap();
    let (rgba, depth) = pixels(&frame, fresh);
    let (doc, omitted) = e.scene_document_for_export().unwrap();
    let document = doc.to_json().unwrap();
    assert_eq!(document, e.export_scene_json().unwrap());
    assert!(
        omitted
            .iter()
            .any(|m| m.code == "textures" && m.path == "materials[0]")
    );
    let omissions = omitted
        .iter()
        .map(|m| format!("{}|{}|{}\n", m.code, m.path, m.message))
        .collect::<String>();
    let tree = format!(
        r#"{{"tree":{},"parents":{}}}"#,
        e.scene_tree_json(),
        e.scene_tree_parents_json()
    );
    assert_eq!(e.chosen, chosen);
    assert_eq!((e.history.undo_len(), e.history.redo_len()), history);
    assert_eq!((e.focus, e.distance), (focus, distance));
    for (ext, b) in [
        ("rgba", rgba.as_slice()),
        ("depth", depth.as_slice()),
        ("json", document.as_bytes()),
        ("tree.json", tree.as_bytes()),
        ("omissions.txt", omissions.as_bytes()),
    ] {
        save(out, &format!("{name}.{ext}"), b);
    }
    println!(
        "R99_TRIO_NATIVE_SHOT {name} {} {} {} {}",
        history.0,
        history.1,
        id.get(),
        e.selected_raw_id()
    );
    Shot {
        rgba,
        depth,
        document,
        tree,
        omissions,
        id: id.get(),
    }
}

pub(super) fn twins(a: &Shot, b: &Shot) {
    assert_eq!(a.rgba, b.rgba);
    assert_eq!(a.depth, b.depth);
    assert_eq!(a.document, b.document);
    assert_eq!(a.omissions, b.omissions);
    assert!(a.id > 0 && b.id > a.id);
    let normalize = |s: &Shot| {
        s.tree
            .replace(&format!(r#""id":{}"#, s.id), r#""id":0"#)
            .replace(&format!(r#""nodeId":"{}""#, s.id), r#""nodeId":"0""#)
    };
    assert_eq!(normalize(a), normalize(b));
}

fn direct(parsed: &tria_assets::ParsedGltf, f: &Fixture) -> (Vec<u8>, Vec<u8>) {
    exact_asset(parsed, f);
    let imported = Imported::from_parsed_gltf(parsed).unwrap();
    let frame = imported
        .stage
        .extract(Mat4::IDENTITY, Vec3::Z * 2.0, false)
        .unwrap();
    pixels(&frame, true)
}

#[test]
fn r99_native_textured_trio_existing_reference() {
    let f = fixtures();
    let out = output();
    for (n, b) in [
        ("r99-textured-trio.gltf", f.trio.as_bytes()),
        (BIN_NAME, f.bin.as_slice()),
        (PNG_NAME, f.png.as_slice()),
        ("r99-textured-pair.gltf", f.pair.as_bytes()),
        ("r99-textured-embedded.gltf", f.embedded.as_bytes()),
    ] {
        save(&out, n, b);
    }
    let limits = Limits::default();
    assert_eq!(
        tria_assets::inspect_gltf_dependencies(f.trio.as_bytes(), limits).unwrap(),
        [BIN_NAME, PNG_NAME]
    );
    assert_eq!(
        tria_assets::inspect_gltf_buffer_dependencies(f.pair.as_bytes(), limits).unwrap(),
        [BIN_NAME]
    );
    assert!(
        tria_assets::inspect_gltf_dependencies(f.embedded.as_bytes(), limits)
            .unwrap()
            .is_empty()
    );
    let mut calls = Vec::new();
    let (rgba, depth) = direct(
        &tria_assets::load_gltf_with_sampler_filters(f.trio.as_bytes(), limits, |uri| {
            calls.push(uri.to_owned());
            match uri {
                BIN_NAME => Some(Cow::Borrowed(f.bin.as_slice())),
                PNG_NAME => Some(Cow::Borrowed(f.png.as_slice())),
                _ => panic!("unexpected resolver call {uri}"),
            }
        })
        .unwrap(),
        &f,
    );
    assert_eq!(calls, [BIN_NAME, PNG_NAME]);
    let embedded = direct(
        &tria_assets::load_gltf_with_sampler_filters(f.embedded.as_bytes(), limits, |uri| {
            panic!("embedded unexpectedly resolved {uri}")
        })
        .unwrap(),
        &f,
    );
    assert_eq!((&rgba, &depth), (&embedded.0, &embedded.1));
    for (n, b) in [
        ("direct-external.rgba", &rgba),
        ("direct-external.depth", &depth),
        ("direct-embedded.rgba", &embedded.0),
        ("direct-embedded.depth", &embedded.1),
    ] {
        save(&out, n, b);
    }
    let mut paired = Exhibit::load_gltf_pair(f.pair.as_bytes(), BIN_NAME, &f.bin).unwrap();
    let a = shot(&mut paired, &out, "old-pair", true);
    let mut one = Exhibit::load(f.embedded.as_bytes()).unwrap();
    let b = shot(&mut one, &out, "old-embedded", true);
    twins(&a, &b);
    println!(
        "R99_TRIO_NATIVE_REFERENCE resolver=2 embedded_resolver=0 triangles=4 texture=2x2 nearest=1 paired=1 embedded=1"
    );
}

pub(super) fn anchor(f: &Fixture) -> Exhibit {
    let mut e = Exhibit::load_gltf_pair(f.pair.as_bytes(), BIN_NAME, &f.bin).unwrap();
    let id = e.stage.scene.world_nodes().unwrap()[0].id;
    assert_eq!(e.select_node_raw(id.get()), NODE);
    e.history
        .execute(
            &mut e.stage,
            EditCommand::SetVisibility {
                node: id,
                before: true,
                after: false,
            },
        )
        .unwrap();
    assert!(e.undo().unwrap());
    assert!(e.can_redo() && !e.can_undo() && e.selected_raw_id() == id.get());
    e
}

#[test]
fn r99_native_textured_trio_old_denial_atomic() {
    let f = fixtures();
    let out = output();
    let mut e = anchor(&f);
    let before = shot(&mut e, &out, "old-before", false);
    let error = Exhibit::load_gltf_pair(f.trio.as_bytes(), BIN_NAME, &f.bin)
        .err()
        .expect("old pair truly denies external PNG")
        .to_string();
    assert_eq!(error, PAIR_ERROR);
    assert_eq!(
        Exhibit::load(f.trio.as_bytes()).err().unwrap().to_string(),
        r#"missing resource "R99Geometry.bin""#
    );
    let after = shot(&mut e, &out, "old-after", false);
    assert_eq!(before, after);
    assert!(e.can_redo() && !e.can_undo() && e.selected_raw_id() == before.id);
    save(&out, "old-denial.txt", format!("{error}\n").as_bytes());
    println!("R99_TRIO_NATIVE_OLD_GAP pair_denied=1 single_missing=1 retained_anchor=1");
}
