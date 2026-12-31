//! Original single-level DDS DXT5/BC3 wire and independent literal RGBA8.
//! Existing native memory decoder and OBJ/MTL surface are the test-first API.
#![cfg(feature = "assets")]

use std::{fmt::Write as _, path::Path};
use tria::{
    ImportError,
    assets::{self, Asset, AssetError, Limits, RgbaImage},
    export::GlbExport,
    prelude::*,
};

#[derive(Clone, Copy)]
struct Sample {
    name: &'static str,
    width: u32,
    height: u32,
    wire: &'static [u8],
    rgba: &'static [u8],
}

const SAMPLES: [Sample; 5] = [
    Sample {
        name: "one",
        width: 4,
        height: 4,
        wire: include_bytes!("../fixtures/r79-dds-bc3/one.dds"),
        rgba: include_bytes!("../fixtures/r79-dds-bc3/one.rgba"),
    },
    Sample {
        name: "crop",
        width: 5,
        height: 3,
        wire: include_bytes!("../fixtures/r79-dds-bc3/crop.dds"),
        rgba: include_bytes!("../fixtures/r79-dds-bc3/crop.rgba"),
    },
    Sample {
        name: "tiny",
        width: 1,
        height: 1,
        wire: include_bytes!("../fixtures/r79-dds-bc3/tiny.dds"),
        rgba: include_bytes!("../fixtures/r79-dds-bc3/tiny.rgba"),
    },
    Sample {
        name: "rows",
        width: 8,
        height: 8,
        wire: include_bytes!("../fixtures/r79-dds-bc3/rows.dds"),
        rgba: include_bytes!("../fixtures/r79-dds-bc3/rows.rgba"),
    },
    Sample {
        name: "endpoints",
        width: 4,
        height: 1,
        wire: include_bytes!("../fixtures/r79-dds-bc3/endpoints.dds"),
        rgba: include_bytes!("../fixtures/r79-dds-bc3/endpoints.rgba"),
    },
];

const OBJ: &str = "mtllib sheet.mtl\no sheet\nv -.8 -.8 .25\nv .8 -.8 .25\nv .8 .8 .25\nv -.8 .8 .25\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Sheet\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n";
const MTL: &[u8] = b"newmtl Sheet\nKd 1 1 1\nPm 0\nPr 1\nd .75\nmap_Kd ./sheet payload\n";
const SIZE: [u32; 2] = [65, 49];

fn fnv(bytes: &[u8]) -> u64 {
    bytes.iter().fold(0xcbf29ce484222325, |hash, &b| {
        (hash ^ u64::from(b)).wrapping_mul(0x100000001b3)
    })
}

fn hex(bytes: &[u8]) -> String {
    let mut output = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        write!(&mut output, "{b:02x}").unwrap();
    }
    output
}

fn write_raw(name: &str, bytes: &[u8]) {
    if let Some(dir) = std::env::var_os("TRIA_R79_DDS_RAW") {
        let path = Path::new(&dir);
        std::fs::create_dir_all(path).unwrap();
        std::fs::write(path.join(name), bytes).unwrap();
    }
}

fn bounds(s: Sample, encoded: usize) -> Limits {
    Limits {
        max_buffer_bytes: encoded,
        max_image_dimension: s.width.max(s.height),
        max_image_pixels: (s.width * s.height) as usize,
        ..Default::default()
    }
}

fn exact_image(image: &RgbaImage, s: Sample) {
    assert_eq!([image.width, image.height], [s.width, s.height]);
    assert_eq!(image.pixels, s.rgba);
}

fn tga(s: Sample) -> Vec<u8> {
    // Independent ordinary raw truecolor control: top-left B,G,R,A records.
    let mut b = vec![0; 18];
    b[2] = 2;
    b[12..14].copy_from_slice(&(s.width as u16).to_le_bytes());
    b[14..16].copy_from_slice(&(s.height as u16).to_le_bytes());
    b[16] = 32;
    b[17] = 0x28;
    for &[r, g, blue, a] in s.rgba.as_chunks::<4>().0 {
        b.extend([blue, g, r, a]);
    }
    b
}

fn error_kind(error: &AssetError) -> &'static str {
    match error {
        AssetError::Decode(_) => "decode",
        AssetError::Unsupported(_) => "unsupported",
        AssetError::Invalid(_) => "invalid",
        AssetError::Limit(_) => "limit",
        AssetError::MissingResource(_) => "missing",
        AssetError::Wavefront { .. } => "wavefront",
        _ => panic!("unexpected R79 asset error variant: {error:?}"),
    }
}

fn old_missing_decoder(error: &AssetError) {
    // A previous decoder may report unsupported directly or wrap the image
    // library's error. Freeze its actual exact text/bytes only from hosted old.
    assert!(matches!(
        error,
        AssetError::Decode(_) | AssetError::Unsupported(_)
    ));
}

fn asset(bytes: &[u8]) -> (Asset, usize) {
    let mut calls = Vec::new();
    let a = assets::load_obj_with(OBJ, Limits::default(), |uri| {
        calls.push(uri.to_owned());
        match uri {
            "sheet.mtl" => Some(MTL),
            "./sheet payload" => Some(bytes),
            _ => panic!("unexpected R79 resolver URI {uri:?}"),
        }
    })
    .unwrap();
    assert_eq!(calls, ["sheet.mtl", "./sheet payload"]);
    assert_eq!(a.meshes.len(), 1);
    assert_eq!(a.meshes[0].primitives.len(), 1);
    let p = &a.meshes[0].primitives[0];
    assert_eq!(p.material, Some(0));
    assert_eq!(p.mesh.indices(), [0, 1, 2, 0, 2, 3]);
    assert_eq!(p.mesh.vertices().len(), 4);
    for (v, uv) in p
        .mesh
        .vertices()
        .iter()
        .zip([[0., 1.], [1., 1.], [1., 0.], [0., 0.]])
    {
        assert_eq!(v.uv, uv);
        assert_eq!(v.normal, Vec3::Z);
    }
    assert_eq!(a.materials.len(), 1);
    let m = &a.materials[0];
    assert_eq!(m.base_color, [1., 1., 1., 0.75]);
    assert_eq!(m.alpha_mode, assets::AlphaMode::Blend);
    assert_eq!(a.textures.len(), 1);
    assert_eq!(a.images.len(), 1);
    let slot = m.base_color_texture.unwrap();
    let tx = &a.textures[slot];
    assert_eq!(tx.wrap_s, assets::WrapMode::Repeat);
    assert_eq!(tx.wrap_t, assets::WrapMode::Repeat);
    assert!(matches!(&a.images[tx.image], assets::Image::Encoded(b) if b == bytes));
    (a, slot)
}

fn material(model: &Imported) -> &Material {
    let mut found = None;
    for &n in model.nodes.iter().flatten() {
        for b in model.stage.node_bindings(n) {
            assert!(found.is_none());
            found = Some(model.stage.materials.get(b.material).unwrap());
        }
    }
    found.unwrap()
}

fn stage_texture(model: &Imported, s: Sample) {
    let m = material(model);
    assert_eq!(m.base_color, [1., 1., 1., 0.75]);
    assert!(m.blend && m.alpha_cutoff.is_none());
    let texture = m.texture.as_ref().unwrap();
    assert_eq!([texture.width(), texture.height()], [s.width, s.height]);
    assert_eq!(texture.rgba(), s.rgba);
    assert_eq!(texture.color_space(), ColorSpace::Srgb);
    assert_eq!(texture.address_modes(), [AddressMode::Repeat; 2]);
    assert_eq!(texture.filter(), TextureFilter::Linear);
    assert!(!texture.uses_secondary_uv());
}

fn render(stage: &Stage, workers: usize) -> SoftwareFramebuffer {
    let mut f = stage.extract(Mat4::IDENTITY, Vec3::Z * 2., false).unwrap();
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
    let mut fb = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    fb.render_with_workers(&f, workers).unwrap();
    fb
}

#[derive(Debug, PartialEq, Eq)]
struct Snapshot {
    rgba: Vec<u8>,
    depth: Vec<u8>,
    glb: Vec<u8>,
    covered: usize,
}

fn snapshot(a: &Asset, model: &Imported, s: Sample) -> Snapshot {
    stage_texture(model, s);
    // The existing decoded logical stage budget remains exercised exactly.
    assert!(matches!(
        Imported::from_asset_with_texture_budget(a, s.rgba.len() - 1),
        Err(ImportError::Asset(AssetError::Limit(
            "decoded stage textures"
        )))
    ));
    let bounded = Imported::from_asset_with_texture_budget(a, s.rgba.len()).unwrap();
    stage_texture(&bounded, s);
    let f = render(&model.stage, 1);
    let parallel = render(&model.stage, 4);
    assert_eq!(f.pixels(), parallel.pixels());
    assert_eq!(f.depth(), parallel.depth());
    let covered = f
        .pixels()
        .iter()
        .filter(|p| p[..3].iter().any(|&v| v != 0))
        .count();
    assert!(covered > 100, "nonvacuous R79 blended surface");
    let glb = GlbExport::new(&model.stage).to_bytes().unwrap();
    let parsed = assets::load_glb(&glb).unwrap();
    let m = &parsed.materials[0];
    assert_eq!(m.alpha_mode, assets::AlphaMode::Blend);
    assert_eq!(m.base_color, [1., 1., 1., 0.75]);
    exact_image(
        &parsed
            .decode_texture(m.base_color_texture.unwrap())
            .unwrap(),
        s,
    );
    let reopened = Imported::glb(&glb).unwrap();
    stage_texture(&reopened, s);
    let back = render(&reopened.stage, 1);
    assert_eq!(back.pixels(), f.pixels());
    assert_eq!(back.depth(), f.depth());
    Snapshot {
        rgba: f.pixels().iter().flatten().copied().collect(),
        depth: f.depth().iter().flat_map(|d| d.to_le_bytes()).collect(),
        glb,
        covered,
    }
}

fn report_facade(label: &str, s: Sample, shot: &Snapshot) {
    write_raw(&format!("{label}.texture.rgba"), s.rgba);
    write_raw(&format!("{label}.frame.rgba"), &shot.rgba);
    write_raw(&format!("{label}.frame.depth"), &shot.depth);
    write_raw(&format!("{label}.glb"), &shot.glb);
    println!(
        "R79_DDS_FACADE case={label} selected=true rgba={} frame={} depth={} glb={} glb_bytes={} covered={} resource_exact=true stage_budget_exact=true workers_exact=true reopen_exact=true",
        hex(s.rgba),
        fnv(&shot.rgba),
        fnv(&shot.depth),
        fnv(&shot.glb),
        shot.glb.len(),
        shot.covered,
    );
}

#[test]
fn r79_prior_rgba_tga_and_mtl_glb_exact() {
    for s in SAMPLES {
        assert_eq!(s.rgba.len(), (s.width * s.height * 4) as usize);
        let wire = tga(s);
        let image = assets::decode_image(&wire, bounds(s, wire.len())).unwrap();
        exact_image(&image, s);
        write_raw(&format!("prior-{}.tga", s.name), &wire);
        write_raw(&format!("prior-{}.rgba", s.name), &image.pixels);
        println!(
            "R79_DDS_PRIOR case={} width={} height={} wire={} rgba={} exact=true",
            s.name,
            s.width,
            s.height,
            fnv(&wire),
            hex(&image.pixels)
        );
    }
    let s = SAMPLES[3];
    let wire = tga(s);
    let (a, slot) = asset(&wire);
    exact_image(&a.decode_texture(slot).unwrap(), s);
    let model = Imported::from_asset(&a).unwrap();
    report_facade("prior", s, &snapshot(&a, &model, s));
}

fn patch_u32(s: Sample, offset: usize, value: u32) -> Vec<u8> {
    let mut v = s.wire.to_vec();
    v[offset..offset + 4].copy_from_slice(&value.to_le_bytes());
    v
}

#[test]
fn r79_prior_dds_malformed_and_caps_deny() {
    let s = SAMPLES[1];
    let mut wrong_magic = s.wire.to_vec();
    wrong_magic[..4].copy_from_slice(b"XDDS");
    let mut extra = s.wire.to_vec();
    extra.push(0);
    // Valid containers outside the ordinary single-level legacy DDS profile.
    let a = SAMPLES[0];
    let mut mipped = a.wire.to_vec();
    mipped[8..12].copy_from_slice(&0x000a1007_u32.to_le_bytes());
    mipped[28..32].copy_from_slice(&2_u32.to_le_bytes());
    mipped[108..112].copy_from_slice(&0x00401008_u32.to_le_bytes());
    mipped.extend_from_slice(&a.wire[128..]);
    let mut dx10 = patch_u32(s, 84, u32::from_le_bytes(*b"DX10"));
    let extension = [77_u32, 3, 0, 1, 0]
        .into_iter()
        .flat_map(u32::to_le_bytes)
        .collect::<Vec<_>>();
    assert_eq!(dx10.splice(128..128, extension).count(), 0);
    let cases = [
        ("magic", wrong_magic),
        ("short-header", s.wire[..127].to_vec()),
        ("header-size", patch_u32(s, 4, 123)),
        ("missing-pixel-format-flag", patch_u32(s, 8, 0x80007)),
        ("zero-height", patch_u32(s, 12, 0)),
        ("zero-width", patch_u32(s, 16, 0)),
        ("huge-width", patch_u32(s, 16, u32::MAX)),
        ("linear-size", patch_u32(s, 20, 16)),
        ("depth", patch_u32(s, 24, 2)),
        ("mip-count", patch_u32(s, 28, 2)),
        ("pixel-format-size", patch_u32(s, 76, 31)),
        ("pixel-format-flags", patch_u32(s, 80, 0x40)),
        ("dxt1", patch_u32(s, 84, u32::from_le_bytes(*b"DXT1"))),
        ("dxt2", patch_u32(s, 84, u32::from_le_bytes(*b"DXT2"))),
        ("dxt4", patch_u32(s, 84, u32::from_le_bytes(*b"DXT4"))),
        ("dx10", patch_u32(s, 84, u32::from_le_bytes(*b"DX10"))),
        ("no-caps-texture", patch_u32(s, 108, 0)),
        ("cube", patch_u32(s, 112, 0x200)),
        ("volume", patch_u32(s, 112, 0x200000)),
        ("short-block", s.wire[..s.wire.len() - 1].to_vec()),
        ("extra-payload", extra),
        ("valid-mipped", mipped),
        ("valid-dx10", dx10),
    ];
    for (name, bytes) in cases {
        let e = assets::decode_image(&bytes, Limits::default()).unwrap_err();
        println!(
            "R79_DDS_DENY case={name} kind={} wire={} rejected=true",
            error_kind(&e),
            fnv(&bytes)
        );
        write_raw(&format!("deny-{name}.dds"), &bytes);
    }
    // R104 admits the exact former DXT3 denial wire: a BC3-sized
    // block grid relabeled DXT3 is ordinary BC2, not malformed.
    let dxt3 = patch_u32(s, 84, u32::from_le_bytes(*b"DXT3"));
    let decoded = assets::decode_image(&dxt3, bounds(s, dxt3.len())).unwrap();
    assert_eq!([decoded.width, decoded.height], [s.width, s.height]);
    assert_eq!(
        hex(&decoded.pixels),
        "ff00002200ff00ddaa55000055aa0000aa005500ff00008800ff0088aa55006655aa00ccaa005577ff0000aa00ff00ffaa55008855aa0088aa005511"
    );
    println!(
        "R79_DDS_RECLASSIFIED case=dxt3 wire={} rgba={} accepted=true",
        fnv(&dxt3),
        fnv(&decoded.pixels)
    );
    write_raw("r104-retained-dxt3.dds", &dxt3);
    write_raw("r104-retained-dxt3.rgba", &decoded.pixels);
    let cap = bounds(s, s.wire.len());
    for (name, lim) in [
        (
            "encoded-cap",
            Limits {
                max_buffer_bytes: s.wire.len() - 1,
                ..cap
            },
        ),
        (
            "dimension-cap",
            Limits {
                max_image_dimension: s.width - 1,
                ..cap
            },
        ),
        (
            "pixel-cap",
            Limits {
                max_image_pixels: s.rgba.len() / 4 - 1,
                ..cap
            },
        ),
    ] {
        let e = assets::decode_image(s.wire, lim).unwrap_err();
        if name == "encoded-cap" {
            assert!(matches!(e, AssetError::Limit(_)));
        }
        println!(
            "R79_DDS_DENY case={name} kind={} wire={} rejected=true",
            error_kind(&e),
            fnv(s.wire)
        );
    }
}

#[test]
fn r79_desired_dds_bc3_owned_rgba() {
    let mut missing = 0;
    for s in SAMPLES {
        let mut input = s.wire.to_vec();
        let decoded = assets::decode_image(&input, bounds(s, input.len()));
        assert_eq!(input, s.wire);
        // A borrowed view of the encoded source cannot be a decoded result.
        input.fill(0xA5);
        match decoded {
            Ok(image) => {
                exact_image(&image, s);
                write_raw(&format!("target-{}.rgba", s.name), &image.pixels);
                println!(
                    "R79_DDS_TARGET case={} selected=true width={} height={} wire={} rgba={} owned=true",
                    s.name,
                    s.width,
                    s.height,
                    fnv(s.wire),
                    hex(&image.pixels)
                );
            }
            Err(error) => {
                old_missing_decoder(&error);
                missing += 1;
                println!(
                    "R79_DDS_TARGET case={} selected=false width={} height={} wire={} kind={} error_hex={}",
                    s.name,
                    s.width,
                    s.height,
                    fnv(s.wire),
                    error_kind(&error),
                    hex(error.to_string().as_bytes())
                );
            }
        }
    }
    println!("R79_DDS_TARGET_TERMINAL missing={missing} total=5");
    assert_eq!(missing, 0, "R79 valid ordinary DDS DXT5 must decode");
}

#[test]
fn r79_desired_dds_mtl_glb_cpu() {
    let s = SAMPLES[3];
    let (a, slot) = asset(s.wire);
    let img = a.decode_texture(slot);
    let stage = Imported::from_asset(&a);
    match (img, stage) {
        (Ok(image), Ok(model)) => {
            exact_image(&image, s);
            let shot = snapshot(&a, &model, s);
            let wire = tga(s);
            let (prior, prior_slot) = asset(&wire);
            exact_image(&prior.decode_texture(prior_slot).unwrap(), s);
            let prior_model = Imported::from_asset(&prior).unwrap();
            assert_eq!(shot, snapshot(&prior, &prior_model, s));
            report_facade("target", s, &shot);
        }
        (Err(error), Err(ImportError::Asset(stage_error))) => {
            old_missing_decoder(&error);
            assert_eq!(error, stage_error);
            println!(
                "R79_DDS_FACADE case=target selected=false kind={} error_hex={} resource_exact=true",
                error_kind(&error),
                hex(error.to_string().as_bytes())
            );
            panic!("R79 ordinary DDS DXT5 material sidecar must decode");
        }
        _ => panic!("R79 decoder and actual stage admission disagree"),
    }
}
