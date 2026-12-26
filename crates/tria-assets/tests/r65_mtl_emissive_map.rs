//! Original tiny OBJ/MTL fixtures for explicit emissive-map interchange.
//! Unadorned diffuse maps and the existing bounded triplet grammar are controls.
use image::ImageEncoder;
use tria_assets::{Asset, AssetError, Image, Limits, UvTransform, WrapMode, load_obj_with};

const LIB: &str = "night.mtl";
const DIFF: &str = "./diffuse.png";
const GLOW: &str = "../glow%20A  B.png?rev=2";
const LATER: &str = "folder -s 1 1 1  glow.png";
const OBJ: &str = "mtllib night.mtl\no plate\nv 0 0 .25\nv 1 0 .25\nv 0 1 .25\nvt .25 .25\nvn 0 0 1\nusemtl Glow\nf 1/1/1 2/1/1 3/1/1\n";
const GLOW_PIXELS: [u8; 16] = [
    255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 255, 0, 255, 255,
];
const DIFF_PIXELS: [u8; 16] = [
    0, 255, 255, 255, 0, 255, 255, 255, 0, 255, 255, 255, 0, 255, 255, 255,
];

fn png(pixels: &[u8; 16]) -> Vec<u8> {
    let mut out = Vec::new();
    image::codecs::png::PngEncoder::new(&mut out)
        .write_image(pixels, 2, 2, image::ExtendedColorType::Rgba8)
        .unwrap();
    out
}
fn mtl(body: &str) -> String {
    format!("newmtl Glow\nKd 0 0 0\nKe 1 1 1\n{body}\n")
}
fn load(
    text: &str,
    limits: Limits,
    diffuse: Option<&[u8]>,
    glow: Option<&[u8]>,
) -> (Result<Asset, AssetError>, Vec<String>) {
    let mut calls = Vec::new();
    let asset = load_obj_with(OBJ, limits, |uri| {
        calls.push(uri.to_owned());
        match uri {
            LIB => Some(text.as_bytes()),
            DIFF => diffuse,
            GLOW | LATER => glow,
            _ => panic!("R65 unexpected resolver URI {uri:?}"),
        }
    });
    (asset, calls)
}
fn uv(scale: [f32; 2], offset: [f32; 2]) -> UvTransform {
    UvTransform {
        set: 0,
        scale,
        offset,
        rotation: 0.,
    }
}
fn geometry(asset: &Asset) {
    assert_eq!(asset.materials.len(), 1);
    assert_eq!(asset.meshes.len(), 1);
    assert_eq!(asset.meshes[0].primitives.len(), 1);
    let p = &asset.meshes[0].primitives[0];
    assert_eq!(p.material, Some(0));
    assert_eq!(p.mesh.triangle_count(), 1);
    assert_eq!(p.mesh.vertices().len(), 3);
    assert!(
        p.mesh
            .vertices()
            .iter()
            .all(|v| { v.uv == [0.25, 0.75] && v.normal.to_array() == [0., 0., 1.] })
    );
}
fn texture(asset: &Asset, id: usize, png: &[u8], pixels: [u8; 16]) {
    let t = &asset.textures[id];
    assert_eq!(t.wrap_s, WrapMode::Repeat);
    assert_eq!(t.wrap_t, WrapMode::Repeat);
    assert_eq!(t.image, id);
    assert!(matches!(&asset.images[t.image], Image::Encoded(b) if b == png));
    let decoded = asset.decode_texture(id).unwrap();
    assert_eq!((decoded.width, decoded.height), (2, 2));
    assert_eq!(decoded.pixels, pixels);
}
fn prior_diffuse(asset: &Asset, diffuse: &[u8]) {
    geometry(asset);
    let m = &asset.materials[0];
    assert_eq!(&m.base_color[..3], &[0.; 3]);
    assert_eq!(m.base_color_texture, Some(0));
    assert_eq!(m.uv.base_color, uv([2., 1.], [0., -0.25]));
    texture(asset, 0, diffuse, DIFF_PIXELS);
}
fn absent(asset: &Asset, count: usize) -> bool {
    let m = &asset.materials[0];
    m.emissive_texture.is_none()
        && m.uv.emissive == UvTransform::default()
        && asset.textures.len() == count
        && asset.images.len() == count
}
fn selected(asset: &Asset, id: usize, transform: UvTransform, glow: &[u8]) -> bool {
    let m = &asset.materials[0];
    if m.emissive_texture != Some(id) || m.uv.emissive != transform {
        return false;
    }
    texture(asset, id, glow, GLOW_PIXELS);
    true
}

#[test]
fn r65_prior_diffuse_and_omitted_emissive_options() {
    let d = png(&DIFF_PIXELS);
    let g = png(&GLOW_PIXELS);
    let base = format!("map_Kd -s 2 1 1 -o 0 .25 0 {DIFF}");
    for (label, suffix) in [
        ("none", String::new()),
        ("empty", "map_Ke".into()),
        ("short_scale", format!("map_Ke -s 2 {GLOW}")),
        ("short_offset", format!("map_Ke -o .5 .2 {GLOW}")),
        ("unknown", format!("map_Ke -clamp on {GLOW}")),
        ("prefix_unknown", format!("map_Ke -s 2 1 1 -t 1 1 1 {GLOW}")),
    ] {
        let (a, calls) = load(
            &mtl(&format!("{base}\n{suffix}")),
            Limits::default(),
            Some(&d),
            Some(&g),
        );
        let a = a.unwrap();
        prior_diffuse(&a, &d);
        assert_eq!(a.materials[0].emissive, [1.; 3]);
        assert!(absent(&a, 1));
        assert_eq!(calls, [LIB, DIFF]);
        println!("R65_MTL_PRIOR case={label} diffuse_exact=true omitted=true calls=2");
    }
}

#[test]
fn r65_desired_independent_slots_and_literal_names() {
    let d = png(&DIFF_PIXELS);
    let g = png(&GLOW_PIXELS);
    let text = mtl(&format!(
        "map_Kd -s 2 1 1 -o 0 .25 0 {DIFF}\nmap_Ke -o .25 .625 0 -s 2 .5 1 {GLOW}"
    ));
    let (a, calls) = load(&text, Limits::default(), Some(&d), Some(&g));
    let a = a.unwrap();
    prior_diffuse(&a, &d);
    let m = &a.materials[0];
    assert_eq!(m.emissive, [1.; 3]);
    let old = absent(&a, 1) && calls == [LIB, DIFF];
    let green = calls == [LIB, DIFF, GLOW]
        && a.textures.len() == 2
        && a.images.len() == 2
        && selected(&a, 1, uv([2., 0.5], [0.25, -0.125]), &g);
    assert!(old || green, "R65 unexpected mixed slot shape");
    println!("R65_MTL_SLOTS old={old} selected={green} diffuse_exact=true raw_uv_exact=true");
    let (plain, paths) = load(
        &mtl(&format!("map_Ke {LATER}")),
        Limits::default(),
        Some(&d),
        Some(&g),
    );
    let plain = plain.unwrap();
    geometry(&plain);
    let old_plain = absent(&plain, 0) && paths == [LIB];
    let green_plain = paths == [LIB, LATER]
        && plain.textures.len() == 1
        && plain.images.len() == 1
        && selected(&plain, 0, UvTransform::default(), &g);
    assert!(
        old_plain || green_plain,
        "R65 unexpected literal slot shape"
    );
    println!("R65_MTL_LITERAL old={old_plain} selected={green_plain} unchanged_geometry=true");
    assert!(
        green && green_plain,
        "R65 explicit emissive map slots must retain literal names"
    );
}

#[test]
fn r65_desired_complete_triplet_transforms() {
    let g = png(&GLOW_PIXELS);
    let cases = [
        ("plain", "", UvTransform::default()),
        (
            "combined",
            "-s 2 .5 1 -o .25 .625 0",
            uv([2., 0.5], [0.25, -0.125]),
        ),
        (
            "reversed",
            "-o .25 .625 0 -s 2 .5 1",
            uv([2., 0.5], [0.25, -0.125]),
        ),
        ("offset", "-o 0 .75 0", uv([1., 1.], [0., -0.75])),
        ("scale", "-s 2 .5 7", uv([2., 0.5], [0., 0.5])),
        (
            "reflection",
            "-s -1 -1 -2 -o 1 .5 -5",
            uv([-1., -1.], [1., 1.5]),
        ),
        (
            "zero_scale",
            "-s 0 0 1 -o .25 .75 0",
            uv([0., 0.], [0.25, 0.25]),
        ),
        (
            "wide_cancel",
            "-s 1 3e38 1 -o 0 -3e38 0",
            uv([1., 3e38], [0., 1.]),
        ),
    ];
    let mut gaps = 0;
    for (label, args, expected) in cases {
        let (a, calls) = load(
            &mtl(&format!("map_Ke {args} {GLOW}")),
            Limits::default(),
            None,
            Some(&g),
        );
        let a = a.unwrap();
        geometry(&a);
        assert_eq!(a.materials[0].base_color_texture, None);
        let old = calls == [LIB] && absent(&a, 0);
        let green = calls == [LIB, GLOW]
            && a.textures.len() == 1
            && a.images.len() == 1
            && selected(&a, 0, expected, &g);
        assert!(old || green, "R65 unexpected transform shape {label}");
        println!("R65_MTL_TRANSFORM case={label} old={old} selected={green} geometry_exact=true");
        gaps += usize::from(!green);
    }
    assert_eq!(
        gaps, 0,
        "R65 complete emissive triplets must preserve the independent UV transform"
    );
}

#[test]
fn r65_desired_unresolved_and_zero_factor() {
    let g = png(&GLOW_PIXELS);
    let mut gaps = 0;
    for (label, factor) in [("absent", ""), ("zero", "Ke 0 0 0\n")] {
        let (a, calls) = load(
            &format!("newmtl Glow\nKd 0 0 0\n{factor}map_Ke {GLOW}\n"),
            Limits::default(),
            None,
            Some(&g),
        );
        let a = a.unwrap();
        geometry(&a);
        assert_eq!(a.materials[0].emissive, [0.; 3]);
        let old = calls == [LIB] && absent(&a, 0);
        let green = calls == [LIB, GLOW]
            && a.images.len() == 1
            && a.textures.len() == 1
            && selected(&a, 0, UvTransform::default(), &g);
        assert!(old || green, "R65 unexpected zero-factor shape {label}");
        println!("R65_MTL_ZERO case={label} old={old} selected={green} factor_zero=true");
        gaps += usize::from(!green);
    }
    let (a, calls) = load(
        &mtl(&format!("map_Ke -s 2 .5 1 -o .25 .625 0 {GLOW}")),
        Limits::default(),
        None,
        None,
    );
    let a = a.unwrap();
    geometry(&a);
    let old = calls == [LIB] && absent(&a, 0);
    let green = calls == [LIB, GLOW]
        && a.textures.len() == 1
        && a.images.len() == 1
        && a.materials[0].emissive_texture == Some(0)
        && a.materials[0].uv.emissive == uv([2., 0.5], [0.25, -0.125])
        && a.textures[0].image == 0
        && matches!(&a.images[0], Image::External(uri) if uri == GLOW)
        && matches!(a.decode_texture(0), Err(AssetError::MissingResource(uri)) if uri == GLOW);
    assert!(
        old || green,
        "R65 unexpected external emissive resource shape"
    );
    println!("R65_MTL_EXTERNAL old={old} selected={green} geometry_exact=true");
    gaps += usize::from(!green);
    assert_eq!(
        gaps, 0,
        "R65 emissive selection must retain zero factor and unresolved literal resource"
    );
}

#[test]
fn r65_desired_replacement_is_slot_local() {
    let d = png(&DIFF_PIXELS);
    let g = png(&GLOW_PIXELS);
    let transform = uv([2., 0.5], [0.25, -0.125]);
    let mapped = format!("map_Ke -s 2 .5 1 -o .25 .625 0 {GLOW}");
    let plain = format!("map_Ke {LATER}");
    let cases = [
        (
            "reset",
            format!("{mapped}\n{plain}"),
            vec![LIB, DIFF, GLOW, LATER],
            2,
            UvTransform::default(),
        ),
        (
            "replace",
            format!("{plain}\n{mapped}"),
            vec![LIB, DIFF, LATER, GLOW],
            2,
            transform,
        ),
        (
            "unknown_after",
            format!("{mapped}\nmap_Ke -clamp on {LATER}"),
            vec![LIB, DIFF, GLOW],
            1,
            transform,
        ),
        (
            "short_after",
            format!("{mapped}\nmap_Ke -s 2 {LATER}"),
            vec![LIB, DIFF, GLOW],
            1,
            transform,
        ),
    ];
    let mut gaps = 0;
    for (label, rest, expected_calls, id, expected_uv) in cases {
        let (a, calls) = load(
            &mtl(&format!("map_Kd -s 2 1 1 -o 0 .25 0 {DIFF}\n{rest}")),
            Limits::default(),
            Some(&d),
            Some(&g),
        );
        let a = a.unwrap();
        prior_diffuse(&a, &d);
        let old = calls == [LIB, DIFF] && absent(&a, 1);
        let green = calls == expected_calls
            && a.images.len() == id + 1
            && a.textures.len() == id + 1
            && selected(&a, id, expected_uv, &g);
        assert!(
            old || green,
            "R65 unexpected emissive replacement shape {label}"
        );
        if green {
            for i in 1..=id {
                texture(&a, i, &g, GLOW_PIXELS);
            }
        }
        println!("R65_MTL_REPLACE case={label} old={old} selected={green} base_exact=true");
        gaps += usize::from(!green);
    }
    assert_eq!(
        gaps, 0,
        "R65 accepted emissive map replacement must be slot-local"
    );
}

#[test]
fn r65_desired_malformed_triplets_reject_before_resolver() {
    let d = png(&DIFF_PIXELS);
    let g = png(&GLOW_PIXELS);
    let cases = [
        (
            "duplicate_scale",
            format!("-s 1 1 1 -s 2 2 1 {GLOW}"),
            "duplicate map_Ke option",
        ),
        (
            "duplicate_offset",
            format!("-o 0 0 0 -o 1 1 0 {GLOW}"),
            "duplicate map_Ke option",
        ),
        (
            "nan_first",
            format!("-s NaN 1 1 {GLOW}"),
            "expected finite number",
        ),
        (
            "inf_second",
            format!("-o 0 inf 0 {GLOW}"),
            "expected finite number",
        ),
        (
            "overflow_third",
            format!("-s 1 1 1e100 {GLOW}"),
            "expected finite number",
        ),
        (
            "missing_image",
            "-s 1 1 1".into(),
            "missing map_Ke image name",
        ),
        (
            "wide_overflow",
            format!("-s 1 3.4e38 1 -o 0 3.4e38 0 {GLOW}"),
            "map_Ke UV offset out of range",
        ),
    ];
    let mut gaps = 0;
    for (label, args, reason) in cases {
        let (result, calls) = load(
            &mtl(&format!("map_Kd -s 2 1 1 -o 0 .25 0 {DIFF}\nmap_Ke {args}")),
            Limits::default(),
            Some(&d),
            Some(&g),
        );
        assert_eq!(
            calls,
            [LIB, DIFF],
            "R65 rejected emissive-map must not resolve"
        );
        let old = if let Ok(a) = &result {
            prior_diffuse(a, &d);
            absent(a, 1)
        } else {
            false
        };
        let green = result.as_ref().err() == Some(&AssetError::Wavefront { line: 5, reason });
        assert!(old || green, "R65 unexpected malformed-map outcome {label}");
        println!("R65_MTL_MALFORMED case={label} old={old} typed_line5={green} calls=2");
        gaps += usize::from(!green);
    }
    assert_eq!(
        gaps, 0,
        "R65 malformed emissive triplets must fail before their resolver request"
    );
}

#[test]
fn r65_desired_mixed_map_resource_limits() {
    let d = png(&DIFF_PIXELS);
    let g = png(&GLOW_PIXELS);
    let text = mtl(&format!("map_Kd -s 2 1 1 -o 0 .25 0 {DIFF}\nmap_Ke {GLOW}"));
    let bytes = text.len() + d.len() + g.len();
    let cases = [
        (
            "exact",
            4,
            bytes,
            None,
            vec![LIB, DIFF, GLOW],
            None,
            vec![LIB, DIFF],
        ),
        (
            "second_bytes",
            4,
            bytes - 1,
            Some(AssetError::Limit("external image bytes")),
            vec![LIB, DIFF, GLOW],
            None,
            vec![LIB, DIFF],
        ),
        (
            "second_entry",
            2,
            bytes,
            Some(AssetError::Limit("texture count")),
            vec![LIB, DIFF],
            Some(AssetError::Limit("OBJ batches")),
            vec![LIB, DIFF],
        ),
        (
            "batch_entry",
            3,
            bytes,
            Some(AssetError::Limit("OBJ batches")),
            vec![LIB, DIFF, GLOW],
            None,
            vec![LIB, DIFF],
        ),
        (
            "library_bytes",
            4,
            text.len() - 1,
            Some(AssetError::Limit("material library bytes")),
            vec![LIB],
            Some(AssetError::Limit("material library bytes")),
            vec![LIB],
        ),
    ];
    let mut gaps = 0;
    for (label, entries, encoded, expected, expected_calls, legacy, legacy_calls) in cases {
        let (result, calls) = load(
            &text,
            Limits {
                max_entries: entries,
                max_buffer_bytes: encoded,
                ..Limits::default()
            },
            Some(&d),
            Some(&g),
        );
        let err = result.as_ref().err();
        let old = err == legacy.as_ref()
            && calls == legacy_calls
            && match &result {
                Ok(a) => {
                    prior_diffuse(a, &d);
                    absent(a, 1)
                }
                Err(_) => true,
            };
        let green = err == expected.as_ref()
            && calls == expected_calls
            && match &result {
                Ok(a) => {
                    prior_diffuse(a, &d);
                    a.images.len() == 2
                        && a.textures.len() == 2
                        && selected(a, 1, UvTransform::default(), &g)
                }
                Err(_) => true,
            };
        assert!(
            old || green,
            "R65 unexpected resource-limit outcome {label}"
        );
        println!(
            "R65_MTL_LIMIT case={label} old={old} selected={green} calls={}",
            calls.len()
        );
        gaps += usize::from(!green);
    }
    assert_eq!(
        gaps, 0,
        "R65 mixed emissive maps must charge both exact budgets"
    );
}
