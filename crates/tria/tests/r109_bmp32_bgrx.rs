//! R109 ordinary Windows BITMAPINFOHEADER 32-bit BI_RGB BGRX import controls.
//! Historical R87 exact relabeled wire is legal BGRX: high byte is unused,
//! never inferred alpha. Microsoft BITMAPINFOHEADER contract; no writer.
#![cfg(feature = "assets")]

use std::fmt::Write as _;
use tria::{
    ImportError,
    assets::{self, Asset, AssetError, Limits, RgbaImage},
    export::GlbExport,
    prelude::*,
};

const CORPUS: &str = include_str!("r109-bmp32-bgrx.tsv");
const OBJ: &str = "mtllib bgrx.mtl\no R109\nv -.8 -.8 .25\nv .8 -.8 .25\nv .8 .8 .25\nv -.8 .8 .25\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Ink\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n";
const MTL: &str = "newmtl Ink\nKd 1 1 1\nPm 0\nPr 1\nd .75\nmap_Kd ./color map.bmp\n";
const OLD: &str = "U:BMP image layout (expected 24-bit BI_RGB)";

#[derive(Clone, Copy)]
struct Row<'a> {
    name: &'a str,
    group: &'a str,
    model: bool,
    width: u32,
    height: u32,
    byte_cap: usize,
    dimension_cap: u32,
    pixel_cap: usize,
    wire: &'a str,
    rgba: &'a str,
    png: &'a str,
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
            model,
            w,
            h,
            bytes,
            dim,
            pixels,
            wire,
            rgba,
            png,
            old_error,
            new_error,
        ] = fields.as_slice()
        else {
            panic!("R109 frozen corpus structure");
        };
        Row {
            name,
            group,
            model: model == "1",
            width: w.parse().unwrap(),
            height: h.parse().unwrap(),
            byte_cap: bytes.parse().unwrap(),
            dimension_cap: dim.parse().unwrap(),
            pixel_cap: pixels.parse().unwrap(),
            wire,
            rgba,
            png,
            old_error,
            new_error,
        }
    })
}

fn decode_hex(s: &str) -> Vec<u8> {
    let (chunks, rem) = s.as_bytes().as_chunks::<2>();
    assert!(rem.is_empty());
    chunks
        .iter()
        .map(|v| u8::from_str_radix(std::str::from_utf8(v).unwrap(), 16).unwrap())
        .collect()
}

fn hex(bytes: &[u8]) -> String {
    let mut s = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        write!(&mut s, "{b:02x}").unwrap();
    }
    s
}

fn error_kind(error: &AssetError) -> String {
    match error {
        AssetError::Unsupported(s) => format!("U:{s}"),
        AssetError::Decode(s) => format!("D:{s}"),
        AssetError::Limit(s) => format!("L:{s}"),
        _ => panic!("R109 unexpected typed error: {error:?}"),
    }
}

fn limits(row: Row<'_>) -> Limits {
    Limits {
        max_buffer_bytes: row.byte_cap,
        max_image_dimension: row.dimension_cap,
        max_image_pixels: row.pixel_cap,
        ..Limits::default()
    }
}

fn exact(row: Row<'_>, image: &RgbaImage) {
    assert_eq!([image.width, image.height], [row.width, row.height]);
    assert_eq!(image.pixels, decode_hex(row.rgba));
    assert_eq!(
        image.pixels.len(),
        row.width as usize * row.height as usize * 4
    );
}

fn exercise(row: Row<'_>) -> bool {
    let mut bytes = decode_hex(row.wire);
    let result = assets::decode_image(&bytes, limits(row));
    assert_eq!(hex(&bytes), row.wire);
    bytes.fill(0xa5);
    let (old, rgba, error) = match result {
        Ok(image) => {
            assert!(matches!(row.group, "legacy" | "target-legal"));
            exact(row, &image);
            (false, hex(&image.pixels), "-".into())
        }
        Err(error) => {
            let e = error_kind(&error);
            let old = e != row.new_error;
            if old {
                assert!(matches!(row.group, "target-legal" | "target-denial"));
                assert_eq!(e, row.old_error);
            } else {
                assert!(matches!(row.group, "target-denial" | "retained-denial"));
                assert_eq!(e, row.new_error);
            }
            (old, "-".into(), hex(e.as_bytes()))
        }
    };
    println!(
        "R109_BMP_NATIVE case={} group={} old={} width={} height={} bytes_cap={} dim_cap={} pixels_cap={} wire={} rgba={} error={} source_owned=true",
        row.name,
        row.group,
        old,
        row.width,
        row.height,
        row.byte_cap,
        row.dimension_cap,
        row.pixel_cap,
        row.wire,
        rgba,
        error
    );
    old
}

#[test]
fn r109_bgrx_legacy_and_unselected_controls() {
    let controls: Vec<_> = rows()
        .filter(|r| matches!(r.group, "legacy" | "retained-denial"))
        .collect();
    assert_eq!(controls.len(), 33);
    for row in controls {
        assert!(!exercise(row));
    }
}

#[test]
fn r109_bgrx_valid_owned_pixels() {
    let mut missing = 0;
    let cases: Vec<_> = rows().filter(|r| r.group == "target-legal").collect();
    assert_eq!(cases.len(), 12);
    for row in cases {
        missing += usize::from(exercise(row));
    }
    println!("R109_BMP_TERMINAL group=valid missing={missing} total=12");
    assert_eq!(missing, 0, "R109_BMP32_BGRX_REQUIRED valid");
}

#[test]
fn r109_bgrx_typed_boundaries() {
    let mut missing = 0;
    let cases: Vec<_> = rows().filter(|r| r.group == "target-denial").collect();
    assert_eq!(cases.len(), 13);
    for row in cases {
        missing += usize::from(exercise(row));
    }
    println!("R109_BMP_TERMINAL group=denial missing={missing} total=13");
    assert_eq!(missing, 0, "R109_BMP32_BGRX_REQUIRED denial");
}

fn asset(bytes: &[u8]) -> (Asset, usize) {
    let mut requests = Vec::new();
    let a = assets::load_obj_with(OBJ, Limits::default(), |uri| {
        requests.push(uri.to_owned());
        match uri {
            "bgrx.mtl" => Some(MTL.as_bytes()),
            "./color map.bmp" => Some(bytes),
            _ => panic!("R109 unexpected resolver path {uri:?}"),
        }
    })
    .unwrap();
    assert_eq!(requests, ["bgrx.mtl", "./color map.bmp"]);
    assert_eq!(a.meshes.len(), 1);
    assert_eq!(a.meshes[0].primitives.len(), 1);
    let p = &a.meshes[0].primitives[0];
    assert_eq!(p.material, Some(0));
    assert_eq!(p.mesh.indices(), [0, 1, 2, 0, 2, 3]);
    let m = &a.materials[0];
    assert_eq!(m.name, "Ink");
    assert_eq!(m.base_color, [1., 1., 1., 0.75]);
    assert_eq!(m.alpha_mode, assets::AlphaMode::Blend);
    assert_eq!(a.images.len(), 1);
    assert_eq!(a.textures.len(), 1);
    let slot = m.base_color_texture.unwrap();
    let tx = &a.textures[slot];
    assert_eq!(tx.wrap_s, assets::WrapMode::Repeat);
    assert_eq!(tx.wrap_t, assets::WrapMode::Repeat);
    assert!(matches!(&a.images[tx.image], assets::Image::Encoded(b) if b == bytes));
    (a, slot)
}

fn material(model: &Imported) -> &Material {
    let mut found = None;
    for &node in model.nodes.iter().flatten() {
        for b in model.stage.node_bindings(node) {
            assert!(found.is_none());
            found = Some(model.stage.materials.get(b.material).unwrap());
        }
    }
    found.unwrap()
}

fn exact_stage(model: &Imported, row: Row<'_>) {
    let m = material(model);
    assert_eq!(m.base_color, [1., 1., 1., 0.75]);
    let tx = m.texture.as_ref().unwrap();
    assert_eq!([tx.width(), tx.height()], [row.width, row.height]);
    assert_eq!(tx.rgba(), decode_hex(row.rgba));
    assert_eq!(tx.color_space(), ColorSpace::Srgb);
    assert_eq!(tx.address_modes(), [AddressMode::Repeat; 2]);
    assert_eq!(tx.filter(), TextureFilter::Linear);
}

fn render(model: &Imported) -> (Vec<u8>, Vec<u8>) {
    let mut f = model
        .stage
        .extract(Mat4::IDENTITY, Vec3::Z * 2., false)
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

fn stage_snapshot(a: &Asset, model: &Imported, row: Row<'_>) -> (Vec<u8>, Vec<u8>, Vec<u8>) {
    exact_stage(model, row);
    let budget = row.width as usize * row.height as usize * 4;
    assert!(matches!(
        Imported::from_asset_with_texture_budget(a, budget - 1),
        Err(ImportError::Asset(AssetError::Limit(
            "decoded stage textures"
        )))
    ));
    exact_stage(
        &Imported::from_asset_with_texture_budget(a, budget).unwrap(),
        row,
    );
    let (frame, depth) = render(model);
    let glb = GlbExport::new(&model.stage).to_bytes().unwrap();
    let parsed = assets::load_glb(&glb).unwrap();
    let m = &parsed.materials[0];
    exact(
        row,
        &parsed
            .decode_texture(m.base_color_texture.unwrap())
            .unwrap(),
    );
    let reopened = Imported::glb(&glb).unwrap();
    exact_stage(&reopened, row);
    assert_eq!(render(&reopened), (frame.clone(), depth.clone()));
    (frame, depth, glb)
}

#[test]
fn r109_bgrx_owned_mtl_stage_glb() {
    let mut missing = 0;
    let cases: Vec<_> = rows().filter(|r| r.model).collect();
    assert_eq!(cases.len(), 5);
    for row in cases {
        let mut wire = decode_hex(row.wire);
        let (a, slot) = asset(&wire);
        assert_eq!(hex(&wire), row.wire);
        wire.fill(0xa5); // Asset must retain owned encoded input.
        let observed = a.decode_texture(slot);
        let model = Imported::from_asset(&a);
        let control = decode_hex(row.png);
        let (reference, ref_slot) = asset(&control);
        exact(row, &reference.decode_texture(ref_slot).unwrap());
        let reference_snapshot =
            stage_snapshot(&reference, &Imported::from_asset(&reference).unwrap(), row);
        match (observed, model) {
            (Ok(image), Ok(model)) => {
                exact(row, &image);
                let (frame, depth, glb) = stage_snapshot(&a, &model, row);
                assert_eq!(
                    (frame.clone(), depth.clone(), glb.clone()),
                    reference_snapshot
                );
                println!(
                    "R109_BMP_MODEL case={} old=false wire={} rgba={} frame={} depth={} glb={} owned=true reference_exact=true roundtrip_exact=true",
                    row.name,
                    row.wire,
                    row.rgba,
                    hex(&frame),
                    hex(&depth),
                    hex(&glb)
                );
            }
            (Err(error), Err(ImportError::Asset(stage_error))) => {
                assert_eq!(row.group, "target-legal");
                assert_eq!(error_kind(&error), OLD);
                assert_eq!(error, stage_error);
                missing += 1;
                println!(
                    "R109_BMP_MODEL case={} old=true wire={} error={} reference_rgba={} owned=true",
                    row.name,
                    row.wire,
                    hex(error_kind(&error).as_bytes()),
                    row.rgba
                );
            }
            _ => panic!("R109 model and native decoder diverged"),
        }
    }
    println!("R109_BMP_TERMINAL group=model missing={missing} total=5");
    assert_eq!(missing, 0, "R109_BMP32_BGRX_REQUIRED model");
}
