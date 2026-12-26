//! Independent authored emission-only CPU/GLB witness, no external assets.
#![cfg(feature = "assets")]

use std::fmt::Write as _;
use tria::{
    assets::{self, Asset, Limits, UvTransform},
    export::GlbExport,
    prelude::*,
};

const SIZE: [u32; 2] = [101, 81];
const LIB: &str = "night.mtl";
const IMG: &str = "./emissive.png";
const SITES: [[f32; 2]; 4] = [[-0.5, 0.45], [0.5, 0.45], [-0.5, -0.45], [0.5, -0.45]];
const PIXELS: [u8; 16] = [
    255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 255, 0, 255, 255,
];
// Authored OBJ vt (.25,.25) is bottom-left. The independently chosen
// coordinates below are its desired transformed top-left sample locations.
const RAW_UV: [f32; 2] = [0.25, 0.75];
const EXPECTED_TOP: [[f32; 2]; 4] = [[0.25, 0.75], [0.75, 0.25], [0.75, 0.75], [0.25, 0.25]];
const EXPECTED: [[u8; 4]; 4] = [
    [0, 0, 255, 255],
    [0, 255, 0, 255],
    [255, 0, 255, 255],
    [255, 0, 0, 255],
];
const BAKED: [[f32; 3]; 4] = [[0., 0., 1.], [0., 1., 0.], [1., 0., 1.], [1., 0., 0.]];
const OPTIONS: [&str; 4] = [
    "",
    "-s 2 .5 1 -o .25 .625 0",
    "-o 1 .5 0 -s -1 -1 1",
    "-s 0 0 1 -o .25 .75 0",
];
const SCALE: [[f32; 2]; 4] = [[1., 1.], [2., 0.5], [-1., -1.], [0., 0.]];
const OFFSET: [[f32; 2]; 4] = [[0., 0.], [0.25, -0.125], [1., 1.5], [0.25, 0.25]];

#[derive(Clone, Copy)]
enum Source {
    Baked,
    White,
    Mapped,
    Black,
    ZeroMapped,
}
fn obj() -> String {
    let mut text = format!("mtllib {LIB}\no signs\n");
    for [x, y] in SITES {
        for [dx, dy] in [[-0.3, -0.25], [0.3, -0.25], [0.3, 0.25], [-0.3, 0.25]] {
            writeln!(text, "v {} {} .25", x + dx, y + dy).unwrap();
        }
    }
    text.push_str("vt .25 .25\nvn 0 0 1\n");
    for i in 0..4 {
        let a = i * 4 + 1;
        writeln!(text, "usemtl glow_{i}").unwrap();
        writeln!(text, "f {a}/1/1 {}/1/1 {}/1/1 {}/1/1", a + 1, a + 2, a + 3).unwrap();
    }
    text
}
fn mtl(kind: Source) -> String {
    let mut text = String::new();
    for (i, option) in OPTIONS.iter().enumerate() {
        writeln!(text, "newmtl glow_{i}\nKd 0 0 0\nPm 0\nPr 1").unwrap();
        match kind {
            Source::Baked => {
                let [r, g, b] = BAKED[i];
                writeln!(text, "Ke {r} {g} {b}").unwrap();
            }
            Source::White | Source::Mapped => text.push_str("Ke 1 1 1\n"),
            Source::Black => text.push_str("Ke 0 0 0\n"),
            // No authored Ke on alternating materials; the other half
            // explicitly zero. A map must not create a white factor.
            Source::ZeroMapped if i % 2 == 0 => text.push_str("Ke 0 0 0\n"),
            Source::ZeroMapped => {}
        }
        if matches!(kind, Source::Mapped | Source::ZeroMapped) {
            if option.is_empty() {
                writeln!(text, "map_Ke {IMG}").unwrap();
            } else {
                writeln!(text, "map_Ke {option} {IMG}").unwrap();
            }
        }
    }
    text
}
fn parse(kind: Source) -> (Asset, Vec<String>) {
    let text = obj();
    let materials = mtl(kind);
    let image = tria::render::encode_png(2, 2, &PIXELS).unwrap();
    let mut calls = Vec::new();
    let asset = assets::load_obj_with(&text, Limits::default(), |uri| {
        calls.push(uri.to_owned());
        match uri {
            LIB => Some(materials.as_bytes()),
            IMG => Some(image.as_slice()),
            _ => panic!("R65 unexpected facade resolver URI {uri:?}"),
        }
    })
    .unwrap();
    assert_eq!(asset.meshes.len(), 1);
    assert_eq!(asset.meshes[0].primitives.len(), 4);
    assert_eq!(asset.materials.len(), 4);
    for (i, p) in asset.meshes[0].primitives.iter().enumerate() {
        assert_eq!(p.material, Some(i));
        assert_eq!(p.mesh.triangle_count(), 2);
        assert!(
            p.mesh
                .vertices()
                .iter()
                .all(|v| v.uv == RAW_UV && v.normal == Vec3::Z)
        );
    }
    (asset, calls)
}
fn frame(stage: &Stage) -> Frame {
    let mut f = stage.extract(Mat4::IDENTITY, Vec3::Z * 2., false).unwrap();
    f.clear = [0.; 4];
    f.ambient = [0.; 3];
    f.sun.color = [0.; 3];
    f.lights.sun = None;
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
    f
}
fn render(stage: &Stage, workers: usize) -> SoftwareFramebuffer {
    let mut fb = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    fb.render_with_workers(&frame(stage), workers).unwrap();
    fb
}
fn centers(im: &SoftwareFramebuffer) -> [[u8; 4]; 4] {
    SITES.map(|[x, y]| {
        let px = ((x + 1.) * 0.5 * SIZE[0] as f32) as usize;
        let py = ((1. - y) * 0.5 * SIZE[1] as f32) as usize;
        let i = py * SIZE[0] as usize + px;
        assert!(im.depth()[i] < 1.);
        im.pixels()[i]
    })
}
fn coverage(im: &SoftwareFramebuffer) -> usize {
    im.depth().iter().filter(|&&z| z < 1.).count()
}
fn difference(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) -> usize {
    assert_eq!(a.depth(), b.depth());
    a.pixels()
        .iter()
        .zip(b.pixels())
        .filter(|(a, b)| a != b)
        .count()
}
fn pick(stage: &Stage) {
    let f = frame(stage);
    for [x, y] in SITES {
        let hit = f
            .pick(Ray::new(Vec3::new(x, y, 2.), -Vec3::Z).unwrap())
            .unwrap();
        assert!((hit.position - Vec3::new(x, y, 0.25)).length() < 1e-6);
        assert!((hit.uv[0] - RAW_UV[0]).abs() < 1e-6);
        assert!((hit.uv[1] - RAW_UV[1]).abs() < 1e-6);
    }
}
fn reopen(stage: &Stage) -> (Vec<u8>, Imported) {
    let glb = GlbExport::new(stage).to_bytes().unwrap();
    let model = Imported::glb(&glb).unwrap();
    (glb, model)
}
fn desired_uv(i: usize) -> UvTransform {
    UvTransform {
        set: 0,
        scale: SCALE[i],
        offset: OFFSET[i],
        rotation: 0.,
    }
}
fn assert_render_metadata(model: &Imported) {
    let bindings = model.stage.node_bindings(model.nodes[0].unwrap());
    assert_eq!(bindings.len(), 4);
    for (i, binding) in bindings.iter().enumerate() {
        let m = model.stage.materials.get(binding.material).unwrap();
        assert!(m.texture.is_none());
        assert_eq!(m.emissive, [1.; 3]);
        assert_eq!(m.emissive_uv.apply(RAW_UV), EXPECTED_TOP[i]);
        let texture = m.emissive_texture.as_ref().unwrap();
        assert_eq!(texture.color_space(), ColorSpace::Srgb);
        assert_eq!(texture.address_modes(), [AddressMode::Repeat; 2]);
        assert_eq!(texture.filter(), TextureFilter::Linear);
        assert_eq!(
            texture.sample(EXPECTED_TOP[i]),
            EXPECTED[i].map(|x| f32::from(x) / 255.)
        );
    }
}

#[test]
fn r65_prior_independent_baked_and_white_cpu_glb() {
    let (baked, calls) = parse(Source::Baked);
    let (white, white_calls) = parse(Source::White);
    assert_eq!(calls, [LIB]);
    assert_eq!(white_calls, [LIB]);
    assert!(baked.images.is_empty() && baked.textures.is_empty());
    assert!(white.images.is_empty() && white.textures.is_empty());
    let baked = Imported::from_asset(&baked).unwrap();
    let white = Imported::from_asset(&white).unwrap();
    pick(&baked.stage);
    let reference = render(&baked.stage, 1);
    let ordinary = render(&white.stage, 1);
    let cov = coverage(&reference);
    assert!(cov > 1800);
    assert_eq!(centers(&reference), EXPECTED);
    assert_eq!(centers(&ordinary), [[255; 4]; 4]);
    assert_eq!(difference(&reference, &ordinary), cov);
    assert_eq!(difference(&reference, &render(&baked.stage, 4)), 0);
    let (_, back) = reopen(&baked.stage);
    pick(&back.stage);
    assert_eq!(difference(&reference, &render(&back.stage, 1)), 0);
    let (_, white_back) = reopen(&white.stage);
    assert_eq!(difference(&ordinary, &render(&white_back.stage, 1)), 0);
    println!(
        "R65_MTL_CPU_PRIOR coverage={cov} white_diff={cov} endpoints_exact=true workers_exact=true glb_exact=true"
    );
}

#[test]
fn r65_prior_zero_emission_is_not_promoted_by_map() {
    let (black, calls) = parse(Source::Black);
    let (mapped, _) = parse(Source::ZeroMapped);
    assert_eq!(calls, [LIB]);
    assert!(mapped.materials.iter().all(|m| m.emissive == [0.; 3]));
    let black = Imported::from_asset(&black).unwrap();
    let mapped = Imported::from_asset(&mapped).unwrap();
    let a = render(&black.stage, 1);
    let b = render(&mapped.stage, 1);
    assert!(coverage(&a) > 1800);
    assert_eq!(centers(&a), [[0, 0, 0, 255]; 4]);
    assert_eq!(difference(&a, &b), 0);
    let (_, back) = reopen(&mapped.stage);
    assert_eq!(difference(&a, &render(&back.stage, 1)), 0);
    println!(
        "R65_MTL_CPU_ZERO coverage={} no_factor_promotion=true rgba_depth_exact=true glb_exact=true",
        coverage(&a)
    );
}

#[test]
fn r65_desired_emissive_cpu_and_glb_match_baked() {
    let (a, calls) = parse(Source::Mapped);
    let (baked, _) = parse(Source::Baked);
    let (white, _) = parse(Source::White);
    let old = calls == [LIB]
        && a.textures.is_empty()
        && a.images.is_empty()
        && a.materials
            .iter()
            .all(|m| m.emissive_texture.is_none() && m.uv.emissive == UvTransform::default());
    let green = calls == [LIB, IMG, IMG, IMG, IMG]
        && a.textures.len() == 4
        && a.images.len() == 4
        && a.materials
            .iter()
            .enumerate()
            .all(|(i, m)| m.emissive_texture == Some(i) && m.uv.emissive == desired_uv(i));
    assert!(
        old || green,
        "R65 unexpected facade emissive resource shape"
    );
    assert!(
        a.materials
            .iter()
            .all(|m| m.emissive == [1.; 3] && m.base_color_texture.is_none())
    );
    let source = Imported::from_asset(&a).unwrap();
    let baked = Imported::from_asset(&baked).unwrap();
    let white = Imported::from_asset(&white).unwrap();
    pick(&source.stage);
    pick(&baked.stage);
    let actual = render(&source.stage, 1);
    let reference = render(&baked.stage, 1);
    let ordinary = render(&white.stage, 1);
    let cov = coverage(&reference);
    assert!(cov > 1800);
    assert_eq!(centers(&reference), EXPECTED);
    assert_eq!(centers(&ordinary), [[255; 4]; 4]);
    assert_eq!(difference(&ordinary, &reference), cov);
    let color_diff = difference(&actual, &reference);
    let plain_diff = difference(&actual, &ordinary);
    assert!(
        old && color_diff == cov && plain_diff == 0
            || green && color_diff == 0 && plain_diff == cov,
        "R65 unexpected emissive CPU image or reference"
    );
    println!(
        "R65_MTL_CPU_TARGET old={old} selected={green} coverage={cov} baked_diff={color_diff} plain_diff={plain_diff} depth_exact=true"
    );
    assert!(
        green,
        "R65 authored emissive texture must render the independent baked reference"
    );
    assert_eq!(centers(&actual), EXPECTED);
    assert_render_metadata(&source);
    assert_eq!(difference(&actual, &render(&source.stage, 4)), 0);
    let glb = GlbExport::new(&source.stage).to_bytes().unwrap();
    let len = u32::from_le_bytes(glb[12..16].try_into().unwrap()) as usize;
    let json = std::str::from_utf8(&glb[20..20 + len]).unwrap();
    assert!(json.contains("emissiveTexture") && json.contains("KHR_texture_transform"));
    let re = assets::load_gltf_with_sampler_filters(&glb, Limits::default(), |_| None).unwrap();
    for i in 0..4 {
        let matches: Vec<_> = re
            .asset()
            .materials
            .iter()
            .filter(|m| m.uv.emissive == desired_uv(i))
            .collect();
        assert_eq!(matches.len(), 1);
        assert_eq!(matches[0].emissive, [1.; 3]);
        let slot = matches[0].emissive_texture.unwrap();
        assert_eq!(re.asset().decode_texture(slot).unwrap().pixels, PIXELS);
        assert!(matches[0].base_color_texture.is_none());
    }
    let loaded = Imported::from_parsed_gltf(&re).unwrap();
    pick(&loaded.stage);
    assert_eq!(difference(&actual, &render(&loaded.stage, 1)), 0);
    assert_eq!(difference(&actual, &render(&loaded.stage, 4)), 0);
    println!(
        "R65_MTL_CPU_EXACT glb_bytes={} four_emissive_slots=true transform_exact=true workers_exact=true rgba_depth_exact=true",
        glb.len()
    );
}
