//! Independently authored OBJ/MTL RGB normal-image interoperability contract.
//! The explicit lower-case `norm` convention is distinct from scalar height bump maps.
use image::ImageEncoder;
use tria_assets::{Asset, AssetError, Image, Limits, UvTransform, WrapMode, load_obj_with};

const LIB: &str = "relief.mtl";
const DIFF: &str = "./paint.png";
const EMISSIVE: &str = "./lamp.png";
const NORMAL: &str = "../normal%20A  B.png?rev=2";
const SECOND: &str = "folder -o 1 2 3  normal.png";
const MISSING: &str = "missing normal.png";
const OBJ: &str = "mtllib relief.mtl\no relief\nv -0.5 -0.5 .25\nv .5 -0.5 .25\nv .5 .5 .25\nv -0.5 .5 .25\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Relief\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n";
const PIXELS: [u8; 16] = [
    230, 128, 255, 255, 128, 230, 255, 255, 25, 128, 255, 255, 128, 25, 255, 255,
];

fn png() -> Vec<u8> {
    let mut out = Vec::new();
    image::codecs::png::PngEncoder::new(&mut out)
        .write_image(&PIXELS, 2, 2, image::ExtendedColorType::Rgba8)
        .unwrap();
    out
}
fn mtl(body: &str) -> String {
    format!("newmtl Relief\nKd .75 .5 .25\nKe .125 .25 .375\nPm .125\nPr .625\n{body}\n")
}
fn load(text: &str, limits: Limits, image: &[u8]) -> (Result<Asset, AssetError>, Vec<String>) {
    let mut calls = Vec::new();
    let result = load_obj_with(OBJ, limits, |name| {
        calls.push(name.to_owned());
        match name {
            LIB => Some(text.as_bytes()),
            DIFF | EMISSIVE | NORMAL | SECOND => Some(image),
            MISSING => None,
            _ => panic!("R68 unexpected resolver name: {name:?}"),
        }
    });
    (result, calls)
}
fn uv(scale: [f32; 2], offset: [f32; 2]) -> UvTransform {
    UvTransform {
        set: 0,
        scale,
        offset,
        rotation: 0.,
    }
}
fn ordinary(asset: &Asset) {
    assert_eq!(asset.materials.len(), 1);
    assert_eq!(asset.meshes.len(), 1);
    let p = &asset.meshes[0].primitives[0];
    assert_eq!(asset.meshes[0].primitives.len(), 1);
    assert_eq!(p.material, Some(0));
    assert_eq!(p.mesh.indices(), &[0, 1, 2, 0, 2, 3]);
    assert_eq!(p.mesh.vertices().len(), 4);
    for (v, (position, texcoord)) in p.mesh.vertices().iter().zip([
        ([-0.5, -0.5, 0.25], [0., 1.]),
        ([0.5, -0.5, 0.25], [1., 1.]),
        ([0.5, 0.5, 0.25], [1., 0.]),
        ([-0.5, 0.5, 0.25], [0., 0.]),
    ]) {
        assert_eq!(v.position.to_array(), position);
        assert_eq!(v.normal.to_array(), [0., 0., 1.]);
        assert_eq!(v.uv, texcoord);
    }
    let m = &asset.materials[0];
    assert_eq!(m.base_color, [0.75, 0.5, 0.25, 1.]);
    assert_eq!(m.emissive, [0.125, 0.25, 0.375]);
    assert_eq!(m.metallic, 0.125);
    assert_eq!(m.roughness, 0.625);
    assert_eq!(m.normal_scale, 1.);
    assert!(m.metallic_roughness_texture.is_none() && m.occlusion_texture.is_none());
}
fn texture(asset: &Asset, id: usize, image: &[u8]) {
    let t = &asset.textures[id];
    assert_eq!(t.image, id);
    assert_eq!(t.wrap_s, WrapMode::Repeat);
    assert_eq!(t.wrap_t, WrapMode::Repeat);
    assert!(matches!(&asset.images[id], Image::Encoded(bytes) if bytes == image));
    let decoded = asset.decode_texture(id).unwrap();
    assert_eq!((decoded.width, decoded.height), (2, 2));
    assert_eq!(decoded.pixels, PIXELS);
}
fn peers(asset: &Asset, image: &[u8]) {
    ordinary(asset);
    let m = &asset.materials[0];
    assert_eq!(m.base_color_texture, Some(0));
    assert_eq!(m.uv.base_color, uv([2., 1.], [0., -0.25]));
    assert_eq!(m.emissive_texture, Some(1));
    assert_eq!(m.uv.emissive, uv([1., 0.5], [0.25, 0.125]));
    texture(asset, 0, image);
    texture(asset, 1, image);
}
fn peer_lines() -> String {
    format!("map_Kd -s 2 1 1 -o 0 .25 0 {DIFF}\nmap_Ke -o .25 .375 0 -s 1 .5 1 {EMISSIVE}")
}
fn absent(asset: &Asset, count: usize) -> bool {
    let m = &asset.materials[0];
    m.normal_texture.is_none()
        && m.uv.normal == UvTransform::default()
        && asset.textures.len() == count
        && asset.images.len() == count
}
fn selected(asset: &Asset, index: usize, expected: UvTransform, image: &[u8]) -> bool {
    let m = &asset.materials[0];
    if m.normal_texture != Some(index) || m.uv.normal != expected {
        return false;
    }
    texture(asset, index, image);
    true
}

#[test]
fn r68_prior_diffuse_emissive_and_height_omission() {
    let image = png();
    let peers_text = peer_lines();
    for (case, suffix) in [
        ("none", String::new()),
        ("empty", "norm".into()),
        ("bump", format!("bump {NORMAL}")),
        ("map_bump", format!("map_bump {NORMAL}")),
        ("map_Bump", format!("map_Bump {NORMAL}")),
        ("bm", format!("norm -bm .5 {NORMAL}")),
        ("short", format!("norm -s 2 {NORMAL}")),
        ("unknown", format!("norm -clamp on {NORMAL}")),
        ("prefix_unknown", format!("norm -s 2 1 1 -t 1 1 1 {NORMAL}")),
    ] {
        let (result, calls) = load(
            &mtl(&format!("{peers_text}\n{suffix}")),
            Limits::default(),
            &image,
        );
        let asset = result.unwrap();
        peers(&asset, &image);
        assert!(absent(&asset, 2));
        assert_eq!(calls, [LIB, DIFF, EMISSIVE]);
        println!(
            "R68_NORM_PRIOR case={case} geometry=true diffuse=true emissive=true absent=true calls=3"
        );
    }
}

#[test]
fn r68_desired_independent_normal_slot_and_complete_uv() {
    let image = png();
    let peers_text = peer_lines();
    let cases = [
        ("literal", "", UvTransform::default()),
        (
            "combined",
            "-s 2 .5 1 -o .25 .625 0",
            uv([2., 0.5], [0.25, -0.125]),
        ),
        (
            "reverse_order",
            "-o .25 .625 0 -s 2 .5 1",
            uv([2., 0.5], [0.25, -0.125]),
        ),
        ("scale", "-s 2 .5 7", uv([2., 0.5], [0., 0.5])),
        ("offset", "-o 0 .75 0", uv([1., 1.], [0., -0.75])),
        ("reflect", "-s -1 1 -2 -o 1 0 9", uv([-1., 1.], [1., 0.])),
        ("zero", "-s 0 0 1 -o .25 .75 0", uv([0., 0.], [0.25, 0.25])),
    ];
    let mut accepted = 0;
    for (case, options, expected) in cases {
        let (result, calls) = load(
            &mtl(&format!("{peers_text}\nnorm {options} {NORMAL}")),
            Limits::default(),
            &image,
        );
        let asset = result.unwrap();
        peers(&asset, &image);
        let old = absent(&asset, 2) && calls == [LIB, DIFF, EMISSIVE];
        let green = calls == [LIB, DIFF, EMISSIVE, NORMAL]
            && asset.textures.len() == 3
            && asset.images.len() == 3
            && selected(&asset, 2, expected, &image);
        assert!(
            old ^ green,
            "R68 unexpected normal slot/transform shape: {case}"
        );
        accepted += usize::from(green);
        println!("R68_NORM_SLOT case={case} old={old} selected={green} geometry=true peers=true");
    }
    assert_eq!(
        accepted, 7,
        "R68 complete explicit normal slot must be retained"
    );
}

#[test]
fn r68_desired_last_accepted_and_unresolved_literal() {
    let image = png();
    let (result, calls) = load(
        &mtl(&format!(
            "norm {NORMAL}\nnorm -o .25 .5 0 {SECOND}\nnorm -clamp on {MISSING}"
        )),
        Limits::default(),
        &image,
    );
    let asset = result.unwrap();
    ordinary(&asset);
    let old = absent(&asset, 0) && calls == [LIB];
    let green = calls == [LIB, NORMAL, SECOND]
        && asset.textures.len() == 2
        && asset.images.len() == 2
        && selected(&asset, 1, uv([1., 1.], [0.25, -0.5]), &image);
    assert!(old ^ green, "R68 last-map selection unexpected");
    if green {
        texture(&asset, 0, &image);
    }
    println!("R68_NORM_LAST old={old} selected={green} ignored_later=true");
    let (result, calls) = load(&mtl(&format!("norm {MISSING}")), Limits::default(), &image);
    let asset = result.unwrap();
    ordinary(&asset);
    let old_missing = absent(&asset, 0) && calls == [LIB];
    let green_missing = calls == [LIB, MISSING]
        && asset.materials[0].normal_texture == Some(0)
        && asset.materials[0].uv.normal == UvTransform::default()
        && asset.textures.len() == 1
        && matches!(asset.images.as_slice(), [Image::External(name)] if name == MISSING)
        && matches!(asset.decode_texture(0), Err(AssetError::MissingResource(ref name)) if name == MISSING);
    assert!(
        old_missing ^ green_missing,
        "R68 unresolved source unexpected"
    );
    println!("R68_NORM_MISSING old={old_missing} selected={green_missing} literal=true");
    assert!(
        green && green_missing,
        "R68 independent normal map resolution and last accepted selection"
    );
}

#[test]
fn r68_desired_malformed_prefix_and_resource_bounds() {
    let image = png();
    let mut accepted = 0;
    for (case, body, expected) in [
        (
            "duplicate_scale",
            format!("norm -s 1 1 1 -s 2 2 2 {NORMAL}"),
            "duplicate norm option",
        ),
        (
            "duplicate_offset",
            format!("norm -o 1 1 1 -o 2 2 2 {NORMAL}"),
            "duplicate norm option",
        ),
        ("missing", "norm -s 1 1 1".into(), "missing norm image name"),
        (
            "nonfinite",
            format!("norm -s nan 1 1 {NORMAL}"),
            "expected finite number",
        ),
        (
            "offset_overflow",
            format!("norm -s 1 3.4028235e38 1 -o 0 3.4028235e38 0 {NORMAL}"),
            "norm UV offset out of range",
        ),
    ] {
        let (r, calls) = load(&mtl(&body), Limits::default(), &image);
        assert_eq!(
            calls,
            [LIB],
            "R68 malformed normal prefix must not resolve image"
        );
        let old = r.as_ref().is_ok_and(|a| absent(a, 0));
        let green =
            matches!(&r, Err(AssetError::Wavefront { line: 6, reason }) if *reason == expected);
        assert!(old ^ green, "R68 unexpected prefix result: {case}");
        if let Ok(a) = r {
            ordinary(&a);
        }
        accepted += usize::from(green);
        println!("R68_NORM_INVALID case={case} old={old} rejected={green} no_image_request=true");
    }

    let body = mtl(&format!("norm {NORMAL}"));
    let exact = Limits {
        max_entries: 3,
        max_buffer_bytes: body.len() + image.len(),
        ..Limits::default()
    };
    let (a, calls) = load(&body, exact, &image);
    let a = a.unwrap();
    ordinary(&a);
    let old = absent(&a, 0) && calls == [LIB];
    let green = calls == [LIB, NORMAL]
        && a.textures.len() == 1
        && selected(&a, 0, UvTransform::default(), &image);
    assert!(old ^ green);
    accepted += usize::from(green);
    println!("R68_NORM_LIMIT case=exact old={old} selected={green}");
    let (a, calls) = load(
        &body,
        Limits {
            max_entries: 2,
            ..exact
        },
        &image,
    );
    let old = a.as_ref().is_ok_and(|a| absent(a, 0)) && calls == [LIB];
    let green = matches!(&a, Err(AssetError::Limit("OBJ batches"))) && calls == [LIB, NORMAL];
    assert!(old ^ green);
    accepted += usize::from(green);
    println!("R68_NORM_LIMIT case=batch_one_short old={old} selected={green}");
    let (a, calls) = load(
        &body,
        Limits {
            max_entries: 1,
            ..exact
        },
        &image,
    );
    assert_eq!(calls, [LIB]);
    let old = matches!(&a, Err(AssetError::Limit("OBJ batches")));
    let green = matches!(&a, Err(AssetError::Limit("texture count")));
    assert!(old ^ green);
    accepted += usize::from(green);
    println!("R68_NORM_LIMIT case=entry_before_request old={old} selected={green}");
    let (a, calls) = load(
        &body,
        Limits {
            max_buffer_bytes: exact.max_buffer_bytes - 1,
            ..exact
        },
        &image,
    );
    let old = a.as_ref().is_ok_and(|a| absent(a, 0)) && calls == [LIB];
    let green =
        matches!(&a, Err(AssetError::Limit("external image bytes"))) && calls == [LIB, NORMAL];
    assert!(old ^ green);
    accepted += usize::from(green);
    println!("R68_NORM_LIMIT case=encoded_one_short old={old} selected={green}");
    assert_eq!(
        accepted, 9,
        "R68 explicit normal prefix and resource admission"
    );
}
