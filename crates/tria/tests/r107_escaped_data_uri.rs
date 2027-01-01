//! R107 strict percent-escaped standard Base64 glTF body and resource ownership.
#![cfg(feature = "assets")]

use std::fmt::Write as _;
use tria::{
    ImportError,
    assets::{self, Asset, AssetError, Image, Limits},
    export::GlbExport,
    prelude::*,
};

const CORPUS: &str = include_str!("r107-escaped-data-uri.tsv");
const BUFFER: &str =
    "0000000000000000000000000000803f0000000000000000000000000000803f00000000fbffff2b";
const PNG: &str = "89504e470d0a1a0a0000000d4948445200000002000000010806000000f4227f8a0000001149444154789c63e01291fbfffbbf3603000dd30361e0eed0200000000049454e44ae426082";
const PIXELS: [u8; 8] = [10, 20, 30, 255, 251, 255, 43, 0];
const BUFFER_URI: &str =
    "data:application/octet-stream;base64,AAAAAAAAAAAAAAAAAACAPwAAAAAAAAAAAAAAAAAAgD8AAAAA+///Kw==";
const PNG_URI: &str = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAIAAAABCAYAAAD0In+KAAAAEUlEQVR4nGPgEpH7//u/NgMADdMDYeDu0CAAAAAASUVORK5CYII=";
const EXTERNAL_BUFFER: &str = "./shape%20one.bin";
const EXTERNAL_IMAGE: &str = "./color%2Braw.png";

#[derive(Clone, Copy)]
struct Row<'a> {
    name: &'a str,
    group: &'a str,
    cap: usize,
    declared: usize,
    image: bool,
    buffer_uri: &'a str,
    image_uri: &'a str,
    deps: &'a str,
    doc: &'a str,
    old_error: &'a str,
    new_error: &'a str,
}

fn rows() -> impl Iterator<Item = Row<'static>> {
    CORPUS.lines().skip(1).map(|line| {
        let fields: Vec<_> = line.split('\t').collect();
        let &[
            name,
            group,
            _web,
            cap,
            declared,
            image,
            buffer_uri,
            image_uri,
            deps,
            doc,
            old_error,
            new_error,
        ] = fields.as_slice()
        else {
            panic!("R107 frozen corpus structure");
        };
        Row {
            name,
            group,
            cap: cap.parse().unwrap(),
            declared: declared.parse().unwrap(),
            image: image == "1",
            buffer_uri,
            image_uri,
            deps,
            doc,
            old_error,
            new_error,
        }
    })
}

fn decode_hex(s: &str) -> Vec<u8> {
    assert!(s.len().is_multiple_of(2));
    s.as_bytes()
        .as_chunks::<2>()
        .0
        .iter()
        .map(|v| u8::from_str_radix(std::str::from_utf8(v).unwrap(), 16).unwrap())
        .collect()
}

fn hex(bytes: &[u8]) -> String {
    let mut s = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        write!(s, "{byte:02x}").unwrap();
    }
    s
}

fn kind(error: &AssetError) -> String {
    match error {
        AssetError::Invalid(why) => format!("I:{why}"),
        AssetError::Unsupported(why) => format!("U:{why}"),
        AssetError::Limit(why) => format!("L:{why}"),
        _ => panic!("unexpected R107 asset error: {error:?}"),
    }
}

fn geometry(mesh: &tria::geometry::MeshData) {
    assert_eq!(mesh.vertices().len(), 3);
    assert_eq!(mesh.indices(), [0, 1, 2]);
    let positions = mesh
        .vertices()
        .iter()
        .map(|v| v.position)
        .collect::<Vec<_>>();
    assert_eq!(positions, [Vec3::ZERO, Vec3::X, Vec3::Y]);
}

fn exact_asset(asset: &Asset, row: Row<'_>, png: &[u8], source_image: bool) {
    assert_eq!(asset.meshes.len(), 1);
    assert_eq!(asset.meshes[0].primitives.len(), 1);
    geometry(&asset.meshes[0].primitives[0].mesh);
    assert_eq!(asset.images.len(), usize::from(row.image));
    assert_eq!(asset.textures.len(), usize::from(row.image));
    if row.image {
        if source_image {
            let Image::Encoded(bytes) = &asset.images[0] else {
                panic!("R107 encoded image missing");
            };
            assert_eq!(bytes, png);
        }
        let texture = asset.decode_texture(0).unwrap();
        assert_eq!([texture.width, texture.height], [2, 1]);
        assert_eq!(texture.pixels, PIXELS);
    }
}

fn exact_stage(model: &Imported, row: Row<'_>) {
    let mut found = None;
    for &node in model.nodes.iter().flatten() {
        for b in model.stage.node_bindings(node) {
            assert!(found.is_none());
            found = Some(b);
        }
    }
    let b = found.unwrap();
    let mesh = model.stage.meshes.get(b.mesh).unwrap();
    geometry(mesh);
    let m = model.stage.materials.get(b.material).unwrap();
    assert_eq!(m.base_color, [1., 1., 1., 1.]);
    assert_eq!(m.texture.is_some(), row.image);
    if let Some(tx) = &m.texture {
        assert_eq!([tx.width(), tx.height()], [2, 1]);
        assert_eq!(tx.rgba(), PIXELS);
        assert_eq!(tx.color_space(), ColorSpace::Srgb);
    }
}

fn render(model: &Imported) -> (Vec<u8>, Vec<u8>) {
    let mut f = model
        .stage
        .extract(
            Mat4::from_translation(Vec3::new(-0.5, -0.5, 0.25)),
            Vec3::Z * 2.,
            false,
        )
        .unwrap();
    f.clear = [0.; 4];
    f.ambient = [0.3; 3];
    f.sun.direction = Vec3::Z;
    f.sun.color = [0.8; 3];
    f.lights.sun = Some(f.sun);
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.lights.directionals.clear();
    f.lights.points.clear();
    f.lights.spots.clear();
    f.lights.rects.clear();
    f.lights.point_shadows.clear();
    f.lights.spot_shadows.clear();
    f.environment = None;
    f.csm = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    let mut fb = SoftwareFramebuffer::new(32, 24).unwrap();
    fb.render_with_workers(&f, 1).unwrap();
    assert!(fb.pixels().iter().any(|p| p[..3].iter().any(|&v| v != 0)));
    let mut parallel = SoftwareFramebuffer::new(32, 24).unwrap();
    parallel.render_with_workers(&f, 4).unwrap();
    assert_eq!(fb.pixels(), parallel.pixels());
    assert_eq!(fb.depth(), parallel.depth());
    (
        fb.pixels().iter().flatten().copied().collect(),
        fb.depth().iter().flat_map(|d| d.to_le_bytes()).collect(),
    )
}

fn control_doc(row: Row<'_>) -> String {
    assert_eq!(row.doc.matches(row.buffer_uri).count(), 1);
    let mut d = row.doc.replace(row.buffer_uri, BUFFER_URI);
    if row.image {
        assert_eq!(d.matches(row.image_uri).count(), 1);
        d = d.replace(row.image_uri, PNG_URI);
    }
    d
}

fn expected_calls(row: Row<'_>) -> Vec<&'static str> {
    let mut calls = Vec::new();
    if row.buffer_uri == EXTERNAL_BUFFER {
        calls.push(EXTERNAL_BUFFER);
    }
    if row.image_uri == EXTERNAL_IMAGE {
        calls.push(EXTERNAL_IMAGE);
    }
    calls
}

fn joined_names(names: &[String]) -> String {
    if names.is_empty() {
        "-".into()
    } else {
        names.join("|")
    }
}

fn exercise(row: Row<'_>) -> bool {
    let buffer = decode_hex(BUFFER);
    let png = decode_hex(PNG);
    assert_eq!(buffer.len(), 40);
    assert_eq!(png.len(), 74);
    assert!(row.declared == 36 || row.declared == 40);
    let limits = Limits {
        max_buffer_bytes: row.cap,
        ..Limits::default()
    };
    // The manifest intentionally omits embedded resources, even malformed
    // ones; it does not decode them. Literal external names never unescape.
    let deps = assets::inspect_gltf_dependencies(row.doc.as_bytes(), limits).unwrap();
    assert_eq!(joined_names(&deps), row.deps);
    let mut owned = row.doc.as_bytes().to_vec();
    let mut calls = Vec::new();
    let parsed = assets::load_gltf_with(&owned, limits, |uri| {
        calls.push(uri.to_owned());
        match uri {
            EXTERNAL_BUFFER => Some(buffer.as_slice()),
            EXTERNAL_IMAGE => Some(png.as_slice()),
            _ => panic!("unexpected R107 resolver URI {uri:?}"),
        }
    });
    assert_eq!(owned, row.doc.as_bytes());
    owned.fill(0);
    let mut calls2 = Vec::new();
    let imported = Imported::gltf_with_limits(row.doc, limits, 8, |uri| {
        calls2.push(uri.to_owned());
        match uri {
            EXTERNAL_BUFFER => Some(buffer.clone()),
            EXTERNAL_IMAGE => Some(png.clone()),
            _ => panic!("unexpected R107 facade resolver URI {uri:?}"),
        }
    });
    assert_eq!(calls, calls2);
    assert_eq!(
        calls.iter().map(String::as_str).collect::<Vec<_>>(),
        expected_calls(row)
    );
    let wire = hex(row.doc.as_bytes());
    match (parsed, imported) {
        (Ok(asset), Ok(model)) => {
            assert_eq!(row.new_error, "OK");
            exact_asset(&asset, row, &png, true);
            exact_stage(&model, row);
            let control = Imported::gltf(&control_doc(row), |_| {
                panic!("embedded reference requested URI")
            })
            .unwrap();
            exact_stage(&control, row);
            let (frame, depth) = render(&model);
            assert_eq!(render(&control), (frame.clone(), depth.clone()));
            let glb = GlbExport::new(&model.stage).to_bytes().unwrap();
            assert_eq!(glb, GlbExport::new(&control.stage).to_bytes().unwrap());
            let roundtrip = assets::load_glb(&glb).unwrap();
            exact_asset(&roundtrip, row, &png, false);
            let reopened = Imported::glb(&glb).unwrap();
            exact_stage(&reopened, row);
            assert_eq!(render(&reopened), (frame.clone(), depth.clone()));
            println!(
                "R107_DATA_URI_NATIVE case={} group={} old=false wire={} deps={} calls={} error=- rgba={} glb={} frame={} depth={} owned=true reference_exact=true roundtrip_exact=true",
                row.name,
                row.group,
                wire,
                row.deps,
                joined_names(&calls),
                if row.image { hex(&PIXELS) } else { "-".into() },
                hex(&glb),
                hex(&frame),
                hex(&depth)
            );
            false
        }
        (Err(err), Err(ImportError::Asset(facade_err))) => {
            assert_eq!(err, facade_err);
            let outcome = kind(&err);
            let old = outcome != row.new_error;
            if old {
                assert!(row.group.starts_with("target-"));
                assert_eq!(outcome, row.old_error, "{}", row.name);
            } else {
                assert_eq!(outcome, row.new_error, "{}", row.name);
            }
            println!(
                "R107_DATA_URI_NATIVE case={} group={} old={} wire={} deps={} calls={} error={} rgba=- glb=- frame=- depth=- owned=true",
                row.name,
                row.group,
                old,
                wire,
                row.deps,
                joined_names(&calls),
                hex(outcome.as_bytes())
            );
            old
        }
        _ => panic!("R107 asset and facade diverged: {}", row.name),
    }
}

#[test]
fn r107_data_uri_controls() {
    let mut good = 0;
    let mut denied = 0;
    for row in rows() {
        if row.group == "healthy" {
            good += 1;
            assert!(!exercise(row));
        } else if row.group == "retained" {
            denied += 1;
            assert!(!exercise(row));
        }
    }
    assert_eq!((good, denied), (8, 13));
}

#[test]
fn r107_data_uri_valid() {
    let mut count = 0;
    let mut missing = 0;
    for row in rows().filter(|r| r.group == "target-legal") {
        count += 1;
        missing += usize::from(exercise(row));
    }
    assert_eq!(count, 18);
    println!("R107_DATA_URI_TERMINAL group=valid total={count} missing={missing}");
    assert_eq!(missing, 0, "R107_DATA_URI_REQUIRED valid");
}

#[test]
fn r107_data_uri_invalid() {
    let mut count = 0;
    let mut missing = 0;
    for row in rows().filter(|r| r.group == "target-denial") {
        count += 1;
        missing += usize::from(exercise(row));
    }
    assert_eq!(count, 16);
    println!("R107_DATA_URI_TERMINAL group=denial total={count} missing={missing}");
    assert_eq!(missing, 0, "R107_DATA_URI_REQUIRED denial");
}
