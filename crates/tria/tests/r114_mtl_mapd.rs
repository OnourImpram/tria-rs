//! Bounded standalone MTL map_d coverage, literal green-channel oracle.
//! No paired diffuse-map, general MTL, or physical renderer claim.
#![cfg(feature = "assets")]

use std::{fmt::Write as _, sync::Arc};
use tria::{
    ImportError,
    assets::{self, AlphaMode, Asset, AssetError, Image, Limits, WrapMode},
    export::GlbExport,
    prelude::*,
    render::TextureTransform,
};

const CORPUS: &str = include_str!("r114-mtl-mapd.tsv");
const OBJ: &str = "mtllib opacity.mtl\no MaskQuad\nv -.8 -.8 .25\nv .8 -.8 .25\nv .8 .8 .25\nv -.8 .8 .25\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Ink\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n";
const LIB: &str = "opacity.mtl";
const IMG: &str = "./mask image.png";
const SOURCE: [u8; 16] = [
    12, 0, 231, 255, 13, 64, 145, 191, 245, 128, 0, 127, 0, 255, 8, 0,
];
const MASK: [u8; 16] = [
    255, 255, 255, 0, 255, 255, 255, 64, 255, 255, 255, 128, 255, 255, 255, 255,
];
const ENCODING: &str = "unrecognized image encoding (expected PNG, JPEG, WebP or TGA)";

#[derive(Clone, Copy)]
struct Case<'a> {
    name: &'a str,
    group: &'a str,
    old: &'a str,
    new: &'a str,
    opacity: f32,
    uv: [f32; 4],
    budget: &'a str,
    mtl: &'a str,
    image: &'a str,
}

fn rows() -> impl Iterator<Item = Case<'static>> {
    CORPUS.lines().skip(1).map(|line| {
        let fields: Vec<_> = line.split('\t').collect();
        let &[name, group, old, new, opacity, uv, budget, _, mtl, image] = fields.as_slice() else {
            panic!("R114 invalid frozen corpus");
        };
        Case {
            name,
            group,
            old,
            new,
            opacity: opacity.parse().unwrap(),
            uv: uv
                .split(',')
                .map(|n| n.parse().unwrap())
                .collect::<Vec<_>>()
                .try_into()
                .unwrap(),
            budget,
            mtl,
            image,
        }
    })
}

fn unhex(s: &str) -> Vec<u8> {
    assert_eq!(s.len() % 2, 0);
    s.as_bytes()
        .as_chunks::<2>()
        .0
        .iter()
        .map(|v| u8::from_str_radix(std::str::from_utf8(v).unwrap(), 16).unwrap())
        .collect()
}

fn hex(b: &[u8]) -> String {
    let mut s = String::with_capacity(2 * b.len());
    for v in b {
        write!(&mut s, "{v:02x}").unwrap();
    }
    s
}

fn transform(c: Case<'_>) -> TextureTransform {
    TextureTransform {
        scale: [c.uv[0], c.uv[1]],
        offset: [c.uv[2], c.uv[3]],
        rotation: 0.,
    }
}

fn err_kind(e: AssetError) -> &'static str {
    match e {
        AssetError::MissingResource(uri) if uri == IMG => "missing",
        AssetError::Unsupported(s) if s == ENCODING => "encoding",
        AssetError::Wavefront {
            line: 7,
            reason: "expected finite number",
        } => "syntax",
        AssetError::Limit("external image bytes") => "encoded",
        AssetError::Limit("decoded stage textures") => "decoded",
        _ => panic!("R114 unexpected typed error: {e:?}"),
    }
}

fn classify(c: Case<'_>, actual: &str) -> bool {
    let old = actual != c.new;
    assert_eq!(actual, if old { c.old } else { c.new });
    assert_eq!(old, old && c.group == "target");
    old
}

fn raw_asset(c: Case<'_>) -> (Result<Asset, AssetError>, Vec<String>) {
    let mut mtl = unhex(c.mtl);
    let mut image = (c.image != "-").then(|| unhex(c.image));
    let limits = Limits {
        max_buffer_bytes: match c.budget {
            "encoded-exact" => mtl.len() + image.as_ref().unwrap().len(),
            "encoded-short" => mtl.len() + image.as_ref().unwrap().len() - 1,
            _ => Limits::default().max_buffer_bytes,
        },
        ..Limits::default()
    };
    let mut calls = Vec::new();
    let a = assets::load_obj_with(OBJ, limits, |name| {
        calls.push(name.to_owned());
        match name {
            LIB => Some(mtl.as_slice()),
            IMG => image.as_deref(),
            _ => panic!("unexpected resolver name"),
        }
    });
    assert_eq!(hex(&mtl), c.mtl);
    if let Some(ref mut image) = image {
        assert_eq!(hex(image), c.image);
        image.fill(0xa5);
    }
    mtl.fill(0xa5); // the returned Asset must own its source bytes.
    (a, calls)
}

fn stage(a: &Asset, c: Case<'_>) -> Result<Imported, ImportError> {
    match c.budget {
        "stage-exact" => Imported::from_asset_with_texture_budget(a, 16),
        "stage-short" => Imported::from_asset_with_texture_budget(a, 15),
        _ => Imported::from_asset(a),
    }
}

fn material(m: &Imported) -> &Material {
    let mut found = None;
    for &n in m.nodes.iter().flatten() {
        for b in m.stage.node_bindings(n) {
            assert!(found.is_none());
            found = Some(m.stage.materials.get(b.material).unwrap());
        }
    }
    found.unwrap()
}

fn raw_shape(a: &Asset) {
    assert_eq!(a.meshes.len(), 1);
    let p = &a.meshes[0].primitives[0];
    assert_eq!(p.mesh.indices(), [0, 1, 2, 0, 2, 3]);
    assert_eq!(p.mesh.vertices().len(), 4);
    assert_eq!(
        p.mesh.vertices().iter().map(|v| v.uv).collect::<Vec<_>>(),
        [[0., 1.], [1., 1.], [1., 0.], [0., 0.]]
    );
    assert_eq!(a.materials.len(), 1);
}

fn actual_kind(m: &Material) -> &'static str {
    assert!(m.metallic_roughness_texture.is_none() && m.occlusion_texture.is_none());
    let count = [
        m.texture.is_some(),
        m.emissive_texture.is_some(),
        m.normal_texture.is_some(),
    ]
    .into_iter()
    .filter(|v| *v)
    .count();
    assert!(count <= 1);
    if let Some(ref t) = m.texture {
        if t.rgba() == &MASK[..] {
            "mask"
        } else {
            assert_eq!(t.rgba(), SOURCE);
            "base"
        }
    } else if m.emissive_texture.is_some() {
        "emissive"
    } else if m.normal_texture.is_some() {
        "normal"
    } else {
        "none"
    }
}

fn check_material(m: &Material, c: Case<'_>, kind: &str) {
    assert_eq!(m.base_color, [1., 1., 1., c.opacity]);
    assert_eq!(m.emissive, [0.25, 0.125, 0.0625]);
    assert_eq!(m.blend, kind == "mask" || c.opacity < 1.);
    assert!(m.alpha_cutoff.is_none());
    assert_eq!(m.metallic, 0.);
    assert_eq!(m.roughness, 1.);
    assert_eq!(actual_kind(m), kind);
    let (t, uv) = match kind {
        "mask" | "base" => (&m.texture, m.base_color_uv),
        "emissive" => (&m.emissive_texture, m.emissive_uv),
        "normal" => (&m.normal_texture, m.normal_uv),
        "none" => return,
        _ => panic!("invalid material kind"),
    };
    let t = t.as_ref().unwrap();
    assert_eq!((t.width(), t.height()), (2, 2));
    assert_eq!(t.rgba(), if kind == "mask" { &MASK } else { &SOURCE });
    assert_eq!(
        t.color_space(),
        if kind == "normal" {
            ColorSpace::Linear
        } else {
            ColorSpace::Srgb
        }
    );
    assert_eq!(t.address_modes(), [AddressMode::Repeat; 2]);
    assert_eq!(t.filter(), TextureFilter::Linear);
    assert_eq!(uv, transform(c));
}

fn raw_metadata(a: &Asset, c: Case<'_>, calls: &[String]) {
    raw_shape(a);
    assert_eq!(a.materials[0].base_color, [1., 1., 1., c.opacity]);
    assert_eq!(a.images.len(), a.textures.len());
    if a.images.is_empty() {
        assert_eq!(calls, [LIB]);
    } else {
        assert_eq!(calls, [LIB, IMG]);
        assert_eq!(a.images.len(), 1);
        assert_eq!(a.textures[0].image, 0);
        assert_eq!(
            (a.textures[0].wrap_s, a.textures[0].wrap_t),
            (WrapMode::Repeat, WrapMode::Repeat)
        );
        match &a.images[0] {
            Image::Encoded(b) => assert_eq!(hex(b), c.image),
            Image::External(n) => {
                assert_eq!(n, IMG);
                assert_eq!(c.image, "-");
            }
        }
    }
}

fn reference(c: Case<'_>, kind: &str) -> Imported {
    let mtl = format!(
        "newmtl Ink\nKd 1 1 1\nKe .25 .125 .0625\nPm 0\nPr 1\nd {}\n",
        c.opacity
    );
    let a = assets::load_obj_with(OBJ, Limits::default(), |uri| {
        (uri == LIB).then_some(mtl.as_bytes())
    })
    .unwrap();
    let mut imported = Imported::from_asset(&a).unwrap();
    if kind == "none" {
        return imported;
    }
    let mut material = material(&imported).clone();
    let pixels = if kind == "mask" { MASK } else { SOURCE };
    let t = Arc::new(
        Texture::new(2, 2, pixels.to_vec())
            .unwrap()
            .with_color_space(if kind == "normal" {
                ColorSpace::Linear
            } else {
                ColorSpace::Srgb
            })
            .with_address_modes(AddressMode::Repeat, AddressMode::Repeat),
    );
    match kind {
        "base" | "mask" => {
            material.texture = Some(t);
            material.base_color_uv = transform(c);
            if kind == "mask" {
                material.blend = true;
            }
        }
        "emissive" => {
            material.emissive_texture = Some(t);
            material.emissive_uv = transform(c);
        }
        "normal" => {
            material.normal_texture = Some(t);
            material.normal_uv = transform(c);
        }
        _ => panic!("invalid reference kind"),
    }
    let binding = imported
        .nodes
        .iter()
        .flatten()
        .find_map(|&n| imported.stage.node_bindings(n).first().copied())
        .unwrap();
    imported
        .stage
        .materials
        .replace(binding.material, material)
        .unwrap();
    imported
}

fn frame(m: &Imported) -> Vec<u8> {
    let mut f = m
        .stage
        .extract(Mat4::IDENTITY, Vec3::Z * 2., false)
        .unwrap();
    f.clear = [0.; 4];
    f.ambient = [0.5; 3];
    f.sun.direction = Vec3::Z;
    f.sun.color = [0.75; 3];
    f.lights.sun = Some(f.sun);
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.lights.directionals.clear();
    f.lights.points.clear();
    f.lights.spots.clear();
    f.environment = None;
    f.csm = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    let mut fb = SoftwareFramebuffer::new(24, 20).unwrap();
    fb.render(&f).unwrap();
    let pixels: Vec<_> = fb.pixels().iter().flatten().copied().collect();
    assert!(pixels.as_chunks::<4>().0.iter().any(|p| p[3] > 0));
    pixels
}

// Marker fields are frozen printable ASCII names, exact resolver paths and
// lowercase hex. Refuse an unsafe JSON string rather than escaping ambiguously.
fn json_string(s: &str) -> String {
    assert!(
        s.bytes()
            .all(|b| (b' '..=b'~').contains(&b) && b != b'"' && b != b'\\')
    );
    format!("\"{s}\"")
}

fn json_calls(calls: &[String]) -> String {
    format!(
        "[{}]",
        calls
            .iter()
            .map(|s| json_string(s))
            .collect::<Vec<_>>()
            .join(",")
    )
}

fn mark_error(c: Case<'_>, calls: &[String], error: &str) -> bool {
    let old = classify(c, error);
    assert_eq!(
        calls,
        if error == "syntax" {
            vec![LIB]
        } else {
            vec![LIB, IMG]
        }
    );
    println!(
        "R114_MAPD_NATIVE {{\"calls\":{},\"case\":{},\"group\":{},\"observed\":{},\"typed\":true}}",
        json_calls(calls),
        json_string(c.name),
        json_string(c.group),
        json_string(error)
    );
    old
}

fn run(c: Case<'_>) -> bool {
    let (a, calls) = raw_asset(c);
    let a = match a {
        Ok(a) => a,
        Err(e) => return mark_error(c, &calls, err_kind(e)),
    };
    raw_metadata(&a, c, &calls);
    let model = match stage(&a, c) {
        Ok(m) => m,
        Err(ImportError::Asset(e)) => return mark_error(c, &calls, err_kind(e)),
        Err(e) => panic!("R114 unexpected import failure {e:?}"),
    };
    let kind = actual_kind(material(&model));
    let old = classify(c, kind);
    assert_eq!(
        calls,
        if kind == "none" {
            vec![LIB]
        } else {
            vec![LIB, IMG]
        }
    );
    assert_eq!(
        a.materials[0].alpha_mode,
        if kind == "mask" || c.opacity < 1. {
            AlphaMode::Blend
        } else {
            AlphaMode::Opaque
        }
    );
    if kind != "none" {
        let original = a.decode_texture(0).unwrap();
        assert_eq!((original.width, original.height), (2, 2));
        assert_eq!(original.pixels, SOURCE);
    }
    check_material(material(&model), c, kind);
    let reference = reference(c, kind);
    check_material(material(&reference), c, kind);
    let pixels = frame(&model);
    let rp = frame(&reference);
    assert_eq!(pixels, rp);
    if kind == "mask" {
        assert!(
            pixels
                .as_chunks::<4>()
                .0
                .iter()
                .any(|p| p[3] > 0 && p[3] < 255)
        );
    }
    let glb = GlbExport::new(&model.stage).to_bytes().unwrap();
    let imported = Imported::glb(&glb).unwrap();
    check_material(material(&imported), c, kind);
    let reopened = assets::load_glb(&glb).unwrap();
    assert_eq!(reopened.materials.len(), 1);
    let m = &reopened.materials[0];
    assert_eq!(
        m.alpha_mode,
        if kind == "mask" || c.opacity < 1. {
            AlphaMode::Blend
        } else {
            AlphaMode::Opaque
        }
    );
    let slot = match kind {
        "mask" | "base" => m.base_color_texture,
        "emissive" => m.emissive_texture,
        "normal" => m.normal_texture,
        "none" => None,
        _ => unreachable!(),
    };
    if kind == "none" {
        assert!(reopened.images.is_empty() && reopened.textures.is_empty());
    } else {
        assert_eq!(
            reopened.decode_texture(slot.unwrap()).unwrap().pixels,
            if kind == "mask" { MASK } else { SOURCE }
        );
    }
    assert_eq!(frame(&imported), pixels);
    println!(
        "R114_MAPD_NATIVE {{\"calls\":{},\"case\":{},\"frame\":{},\"glb\":{},\"group\":{},\"observed\":{},\"owned\":true,\"reference\":{}}}",
        json_calls(&calls),
        json_string(c.name),
        json_string(&hex(&pixels)),
        json_string(&hex(&glb)),
        json_string(c.group),
        json_string(kind),
        json_string(&hex(&rp))
    );
    old
}

#[test]
fn r114_mapd_controls() {
    let r: Vec<_> = rows().filter(|c| c.group == "healthy").collect();
    assert_eq!(r.len(), 6);
    for c in r {
        assert!(!run(c));
    }
}
#[test]
fn r114_mapd_prior_denials() {
    let r: Vec<_> = rows().filter(|c| c.group == "deny").collect();
    assert_eq!(r.len(), 5);
    for c in r {
        assert!(!run(c));
    }
}
#[test]
fn r114_mapd_required() {
    let r: Vec<_> = rows().filter(|c| c.group == "target").collect();
    assert_eq!(r.len(), 12);
    let n: usize = r.into_iter().map(|c| usize::from(run(c))).sum();
    assert_eq!(n, 0, "R114_MAPD_REQUIRED");
}
