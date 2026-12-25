//! Original OBJ/MTL fixtures for bounded complete -s/-o diffuse-map options.
//! The old unadorned and unsupported-option behavior is a control, not a bug.
use image::ImageEncoder;
use tria_assets::{Asset, AssetError, Image, Limits, UvTransform, WrapMode, load_obj_with};

const LIB: &str = "palette.mtl";
const IMG: &str = "../tile%20A  B.png?rev=1";
const OTHER: &str = "./second  tile.png";
const PIXELS: [u8; 16] = [
    255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 255, 255, 0, 255,
];
const OBJ: &str = "mtllib palette.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nvt .25 .25\nvn 0 0 1\nusemtl painted\nf 1/1/1 2/1/1 3/1/1\n";

fn png() -> Vec<u8> {
    let mut out = Vec::new();
    image::codecs::png::PngEncoder::new(&mut out)
        .write_image(&PIXELS, 2, 2, image::ExtendedColorType::Rgba8)
        .unwrap();
    out
}
fn mtl(map: &str) -> String {
    format!("newmtl painted\nKd 1 1 1\nmap_Kd {map}\n")
}
fn load(
    text: &str,
    image: Option<&[u8]>,
    limits: Limits,
) -> (Result<Asset, AssetError>, Vec<String>) {
    let mut requested = Vec::new();
    let asset = load_obj_with(OBJ, limits, |uri| {
        requested.push(uri.to_owned());
        if uri == LIB {
            Some(text.as_bytes())
        } else if matches!(uri, IMG | OTHER) {
            image
        } else {
            panic!("unexpected path {uri:?}")
        }
    });
    (asset, requested)
}
fn uv(scale: [f32; 2], offset: [f32; 2]) -> UvTransform {
    UvTransform {
        set: 0,
        scale,
        offset,
        rotation: 0.,
    }
}
fn inspect(asset: &Asset, texture: usize, expected: UvTransform, png: &[u8]) {
    let material = &asset.materials[0];
    assert_eq!(material.base_color_texture, Some(texture));
    assert_eq!(material.uv.base_color, expected);
    assert_eq!(asset.textures[texture].wrap_s, WrapMode::Repeat);
    assert_eq!(asset.textures[texture].wrap_t, WrapMode::Repeat);
    let image = asset.textures[texture].image;
    assert!(matches!(&asset.images[image],Image::Encoded(bytes) if bytes==png));
    let decoded = asset.decode_texture(texture).unwrap();
    assert_eq!((decoded.width, decoded.height), (2, 2));
    assert_eq!(decoded.pixels, PIXELS);
    let p = &asset.meshes[0].primitives[0];
    assert_eq!(p.material, Some(0));
    assert_eq!(p.mesh.triangle_count(), 1);
    assert!(p.mesh.vertices().iter().all(|v| v.uv == [0.25, 0.75]));
}

#[test]
fn ordinary_literal_map_names_and_untransformed_geometry_remain_exact() {
    let png = png();
    let (asset, requested) = load(&mtl(IMG), Some(&png), Limits::default());
    assert_eq!(requested, [LIB, IMG]);
    let asset = asset.unwrap();
    inspect(&asset, 0, UvTransform::default(), &png);
    assert_eq!(asset.images.len(), 1);
    assert_eq!(asset.textures.len(), 1);
    println!(
        "R56 ordinary literal={requested:?} slot={:?} UV={:?}",
        asset.materials[0].base_color_texture, asset.materials[0].uv.base_color
    );

    let alt = "folder -s 1 1 1  literal.png";
    let mut paths = Vec::new();
    let m = mtl(alt);
    let asset = load_obj_with(OBJ, Limits::default(), |uri| {
        paths.push(uri.to_owned());
        (uri == LIB).then_some(m.as_bytes())
    })
    .unwrap();
    assert_eq!(paths, [LIB, alt]);
    assert!(matches!(&asset.images[0],Image::External(uri) if uri==alt));
    assert_eq!(asset.materials[0].uv.base_color, UvTransform::default());
}

#[test]
fn complete_triplets_resolve_exact_literal_and_convert_bottom_left_uv() {
    let p = png();
    let cases = [
        (
            "combined",
            "-s 2 .5 1 -o .25 .625 0",
            uv([2., 0.5], [0.25, -0.125]),
        ),
        (
            "reverse flags",
            "-o .25 .625 0 -s 2 .5 1",
            uv([2., 0.5], [0.25, -0.125]),
        ),
        ("offset only", "-o 0 .75 0", uv([1., 1.], [0., -0.75])),
        ("scale only", "-s 2 .5 7", uv([2., 0.5], [0., 0.5])),
        (
            "signed reflection",
            "-s -1 -1 -2 -o 1 .5 -5",
            uv([-1., -1.], [1., 1.5]),
        ),
        (
            "zero scale",
            "-s 0 0 1 -o .25 .25 0",
            uv([0., 0.], [0.25, 0.75]),
        ),
        (
            "widened cancellation",
            "-s 1 3e38 1 -o 0 -3e38 0",
            uv([1., 3e38], [0., 1.]),
        ),
    ];
    let mut failures = Vec::new();
    for (label, flags, expected) in cases {
        let text = mtl(&format!("{flags}\t{IMG}"));
        let (asset, requested) = load(&text, Some(&p), Limits::default());
        let asset = asset.unwrap();
        let m = &asset.materials[0];
        println!(
            "R56 transform {label}: calls={requested:?} slot={:?} scale={:?} offset={:?}",
            m.base_color_texture, m.uv.base_color.scale, m.uv.base_color.offset
        );
        if requested != [LIB, IMG] || m.base_color_texture != Some(0) || m.uv.base_color != expected
        {
            failures.push(label);
        } else {
            inspect(&asset, 0, expected, &p);
        }
    }
    assert!(failures.is_empty(), "complete-map gaps: {failures:?}");
}

#[test]
fn short_and_unknown_options_keep_prior_omission_without_texture_requests() {
    let p = png();
    for (label, flags) in [
        ("short scale one", "-s 2"),
        ("short scale two", "-s 2 3"),
        ("short offset one", "-o .25"),
        ("short offset two", "-o .25 .5"),
        ("short before another option", "-s 1 2 -o 0 0 0"),
        ("unsupported clamp", "-clamp on"),
        ("unsupported turbulence", "-t 1 1 1"),
        ("unsupported mm", "-mm 0 1"),
        ("unsupported bm", "-bm 2"),
        ("supported then unknown", "-s 2 2 1 -clamp off"),
        ("unknown then supported", "-clamp off -s 2 2 1"),
    ] {
        let (asset, requested) = load(&mtl(&format!("{flags} {IMG}")), Some(&p), Limits::default());
        let asset = asset.unwrap();
        println!(
            "R56 unsupported {label}: calls={requested:?} slot={:?}",
            asset.materials[0].base_color_texture
        );
        assert_eq!(requested, [LIB]);
        assert_eq!(asset.materials[0].base_color_texture, None);
        assert_eq!(asset.materials[0].uv.base_color, UvTransform::default());
        assert!(asset.images.is_empty() && asset.textures.is_empty());
    }
}

#[test]
fn malformed_complete_prefix_reports_mtl_line_before_image_request() {
    let p = png();
    let cases = [
        (
            "nonfinite first",
            format!("-s NaN 1 1 {IMG}"),
            "expected finite number",
        ),
        (
            "nonfinite second",
            format!("-o 0 inf 0 {IMG}"),
            "expected finite number",
        ),
        (
            "overflow third",
            format!("-s 1 1 1e100 {IMG}"),
            "expected finite number",
        ),
        (
            "invalid first",
            format!("-s nope 1 1 {IMG}"),
            "expected finite number",
        ),
        ("missing first", "-o".into(), "expected finite number"),
        (
            "duplicate scale",
            format!("-s 1 1 1 -s 2 2 1 {IMG}"),
            "duplicate map_Kd option",
        ),
        (
            "duplicate offset",
            format!("-o 0 0 0 -o 1 1 0 {IMG}"),
            "duplicate map_Kd option",
        ),
        (
            "complete missing image",
            "-s 1 1 1".into(),
            "missing map_Kd image name",
        ),
        (
            "short missing image",
            "-o 1 2".into(),
            "missing map_Kd image name",
        ),
        (
            "converted offset overflow",
            format!("-s 1 3.4e38 1 -o 0 3.4e38 0 {IMG}"),
            "map_Kd UV offset out of range",
        ),
    ];
    let mut failures = Vec::new();
    for (label, args, reason) in cases {
        let (asset, requested) = load(&mtl(&args), Some(&p), Limits::default());
        let err = asset.err();
        println!("R56 malformed {label}: error={err:?} calls={requested:?}");
        if err != Some(AssetError::Wavefront { line: 3, reason }) || requested != [LIB] {
            failures.push(label);
        }
    }
    assert!(failures.is_empty(), "malformed map gaps: {failures:?}");
}

#[test]
fn last_accepted_map_replaces_uv_transform_and_unknown_does_not_clear_it() {
    let p = png();
    let transformed = uv([2., 0.5], [0.25, -0.125]);
    let first = format!("-s 2 .5 1 -o .25 .625 0 {IMG}");
    let second = format!("-o .25 .625 0 -s 2 .5 1 {OTHER}");
    let mut failures = Vec::new();
    for (label, m, paths, idx, expected) in [
        (
            "ordinary supersedes",
            format!("{}map_Kd {OTHER}\n", mtl(&first)),
            vec![LIB, IMG, OTHER],
            1,
            UvTransform::default(),
        ),
        (
            "transformed supersedes",
            format!("{}map_Kd {second}\n", mtl(IMG)),
            vec![LIB, IMG, OTHER],
            1,
            transformed,
        ),
        (
            "unsupported retains",
            format!("{}map_Kd -clamp on {OTHER}\n", mtl(&first)),
            vec![LIB, IMG],
            0,
            transformed,
        ),
    ] {
        let (asset, requested) = load(&m, Some(&p), Limits::default());
        let asset = asset.unwrap();
        println!(
            "R56 replacement {label}: calls={requested:?} slot={:?} uv={:?}",
            asset.materials[0].base_color_texture, asset.materials[0].uv.base_color
        );
        if requested != paths
            || asset.textures.len() != idx + 1
            || asset.materials[0].base_color_texture != Some(idx)
            || asset.materials[0].uv.base_color != expected
        {
            failures.push(label);
        } else {
            inspect(&asset, idx, expected, &p);
        }
    }
    assert!(failures.is_empty(), "map replacement gaps: {failures:?}");
}

#[test]
fn transformed_unresolved_image_retains_exact_external_uri() {
    let (asset, requested) = load(&mtl(&format!("-s 2 .5 1 {IMG}")), None, Limits::default());
    let asset = asset.unwrap();
    println!(
        "R56 unresolved transformed: calls={requested:?} images={:?}",
        asset.images
    );
    assert_eq!(requested, [LIB, IMG]);
    assert_eq!(asset.materials[0].base_color_texture, Some(0));
    assert!(matches!(&asset.images[0],Image::External(uri)if uri==IMG));
    assert_eq!(
        asset.decode_texture(0).unwrap_err(),
        AssetError::MissingResource(IMG.into())
    );
}

#[test]
fn transformed_map_debits_existing_entry_and_image_byte_budgets() {
    let p = png();
    let text = mtl(&format!("-o .25 .625 0 -s 2 .5 1 {IMG}"));
    let exact = text.len() + p.len();
    let mut failures = Vec::new();
    for (label, entries, bytes, wanted, calls) in [
        ("exact", 3, exact, None, vec![LIB, IMG]),
        (
            "image bytes one short",
            3,
            exact - 1,
            Some(AssetError::Limit("external image bytes")),
            vec![LIB, IMG],
        ),
        (
            "library bytes one short",
            3,
            text.len() - 1,
            Some(AssetError::Limit("material library bytes")),
            vec![LIB],
        ),
        (
            "texture entry before resolve",
            1,
            exact,
            Some(AssetError::Limit("texture count")),
            vec![LIB],
        ),
        (
            "OBJ batch entry",
            2,
            exact,
            Some(AssetError::Limit("OBJ batches")),
            vec![LIB, IMG],
        ),
    ] {
        let limits = Limits {
            max_entries: entries,
            max_buffer_bytes: bytes,
            ..Limits::default()
        };
        let (asset, requested) = load(&text, Some(&p), limits);
        let err = asset.as_ref().err().cloned();
        println!(
            "R56 budget {label}: entries={entries} bytes={bytes} err={err:?} calls={requested:?}"
        );
        if err != wanted || requested != calls {
            failures.push(label);
        } else if let Ok(asset) = asset {
            inspect(&asset, 0, uv([2., 0.5], [0.25, -0.125]), &p);
        }
    }
    assert!(failures.is_empty(), "map budget gaps: {failures:?}");
}
