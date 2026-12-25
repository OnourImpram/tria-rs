//! Four independently baked OBJ UV references for the original MTL triplet
//! options. Same-backend CPU and ordinary GLB export; no third-party assets.
#![cfg(feature = "assets")]

use tria::{
    assets::{self, Asset, Limits, UvTransform},
    export::GlbExport,
    prelude::*,
};

const SIZE: [u32; 2] = [101, 81];
const LIB: &str = "palette.mtl";
const IMG: &str = "../tile%20A  B.png?rev=1";
const SITES: [[f32; 2]; 4] = [[-0.48, 0.44], [0.48, 0.44], [-0.48, -0.44], [0.48, -0.44]];
const RAW_BOTTOM: [[f32; 2]; 4] = [[0.25, 0.25], [0.25, 0.], [0.25, 0.25], [0.25, 0.25]];
// Independent authored target coordinates; not computed with the parser or its
// transform implementation. Each lies at one exact 2×2 texel center.
const BAKED_BOTTOM: [[f32; 2]; 4] = [[0.75, 0.75], [0.25, 0.75], [0.75, 0.25], [0.25, 0.25]];
const RAW_TOP: [[f32; 2]; 4] = [[0.25, 0.75], [0.25, 1.], [0.25, 0.75], [0.25, 0.75]];
const BAKED_TOP: [[f32; 2]; 4] = [[0.75, 0.25], [0.25, 0.25], [0.75, 0.75], [0.25, 0.75]];
const SCALE: [[f32; 2]; 4] = [[2., 0.5], [1., 1.], [-1., -1.], [0., 0.]];
const OFFSET: [[f32; 2]; 4] = [[0.25, -0.125], [0., -0.75], [1., 1.5], [0.25, 0.75]];
const OPTIONS: [&str; 4] = [
    "-s 2 .5 1 -o .25 .625 0",
    "-o 0 .75 0",
    "-o 1 .5 0 -s -1 -1 1",
    "-s 0 0 1 -o .25 .25 0",
];
const PIXELS: [u8; 16] = [
    255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 255, 255, 0, 255,
];
const EXPECTED: [[u8; 4]; 4] = [
    [0, 255, 0, 255],
    [255, 0, 0, 255],
    [255, 255, 0, 255],
    [0, 0, 255, 255],
];

fn obj(baked: bool) -> String {
    use std::fmt::Write as _;
    let mut text = format!("mtllib {LIB}\no plates\n");
    for [x, y] in SITES {
        for [dx, dy] in [[-0.31, -0.28], [0.31, -0.28], [0.31, 0.28], [-0.31, 0.28]] {
            writeln!(text, "v {} {} 0.25", x + dx, y + dy).unwrap();
        }
    }
    for [u, v] in if baked { BAKED_BOTTOM } else { RAW_BOTTOM } {
        writeln!(text, "vt {u} {v}").unwrap();
    }
    text.push_str("vn 0 0 1\n");
    for i in 0..4 {
        let first = i * 4 + 1;
        let t = i + 1;
        writeln!(text, "usemtl plate_{i}").unwrap();
        writeln!(
            text,
            "f {first}/{t}/1 {}/{t}/1 {}/{t}/1 {}/{t}/1",
            first + 1,
            first + 2,
            first + 3
        )
        .unwrap();
    }
    text
}
fn mtl(baked: bool) -> String {
    use std::fmt::Write as _;
    let mut text = String::new();
    for (i, options) in OPTIONS.iter().enumerate() {
        writeln!(text, "newmtl plate_{i}\nKd 1 1 1").unwrap();
        if baked {
            writeln!(text, "map_Kd {IMG}").unwrap();
        } else {
            writeln!(text, "map_Kd {options} {IMG}").unwrap();
        }
    }
    text
}
fn parse(baked: bool) -> (Asset, Vec<String>) {
    let source = obj(baked);
    let material = mtl(baked);
    let image = tria::render::encode_png(2, 2, &PIXELS).unwrap();
    let mut requested = Vec::new();
    let asset = assets::load_obj_with(&source, Limits::default(), |uri| {
        requested.push(uri.to_owned());
        match uri {
            LIB => Some(material.as_bytes()),
            IMG => Some(image.as_slice()),
            _ => panic!("unexpected URI {uri}"),
        }
    })
    .unwrap();
    (asset, requested)
}
fn frame(stage: &Stage) -> Frame {
    let mut f = stage.extract(Mat4::IDENTITY, Vec3::Z * 2., false).unwrap();
    f.clear = [0.; 4];
    f.ambient = [0.18; 3];
    f.sun.direction = Vec3::new(0.2, 0.15, 1.).try_normalize().unwrap();
    f.sun.color = [0.8; 3];
    f.lights.sun = Some(f.sun);
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f
}
fn render(stage: &Stage) -> SoftwareFramebuffer {
    let mut im = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    im.render_with_workers(&frame(stage), 1).unwrap();
    im
}
fn centers(im: &SoftwareFramebuffer) -> [[u8; 4]; 4] {
    SITES.map(|[x, y]| {
        let px = ((x + 1.) * 0.5 * SIZE[0] as f32) as usize;
        let py = ((1. - y) * 0.5 * SIZE[1] as f32) as usize;
        let idx = py * SIZE[0] as usize + px;
        assert!(im.depth()[idx] < 1.);
        im.pixels()[idx]
    })
}
fn unlit(model: &mut Imported) {
    let bindings = model.stage.node_bindings(model.nodes[0].unwrap()).to_vec();
    for binding in bindings {
        let mut material = (**model.stage.materials.get(binding.material).unwrap()).clone();
        material.unlit = true;
        material.shading_model = ShadingModel::Unlit;
        model
            .stage
            .materials
            .replace(binding.material, material)
            .unwrap();
    }
}
fn pick(stage: &Stage, expected: &[[f32; 2]; 4]) {
    let f = frame(stage);
    for (i, [x, y]) in SITES.into_iter().enumerate() {
        let hit = f
            .pick(Ray::new(Vec3::new(x, y, 2.), -Vec3::Z).unwrap())
            .unwrap();
        assert!((hit.position - Vec3::new(x, y, 0.25)).length() < 1e-6);
        assert!((hit.uv[0] - expected[i][0]).abs() < 1e-6);
        assert!((hit.uv[1] - expected[i][1]).abs() < 1e-6);
    }
}
fn json_text(glb: &[u8]) -> &str {
    let len = u32::from_le_bytes(glb[12..16].try_into().unwrap()) as usize;
    std::str::from_utf8(&glb[20..20 + len]).unwrap()
}
fn assert_uv(asset: &Asset, baked: bool) {
    let primitives = &asset.meshes[0].primitives;
    assert_eq!(primitives.len(), 4);
    for (i, p) in primitives.iter().enumerate() {
        let m = &asset.materials[p.material.unwrap()];
        assert_eq!(
            m.uv.base_color,
            if baked {
                UvTransform::default()
            } else {
                UvTransform {
                    set: 0,
                    offset: OFFSET[i],
                    rotation: 0.,
                    scale: SCALE[i],
                }
            }
        );
        let raw = if baked { BAKED_TOP[i] } else { RAW_TOP[i] };
        assert!(p.mesh.vertices().iter().all(|v| v.uv == raw));
        assert_eq!(m.uv.base_color.apply(raw), BAKED_TOP[i]);
    }
}
fn exact_lit(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer, label: &str) {
    let coverage = a.depth().iter().filter(|&&z| z < 1.).count();
    let diff = a
        .pixels()
        .iter()
        .zip(b.pixels())
        .filter(|(a, b)| a != b)
        .count();
    println!(
        "R56 {label}: coverage={coverage} centers={:?} baked_centers={:?} lit_diff={diff}",
        centers(a),
        centers(b)
    );
    assert!(coverage > 1200);
    assert_eq!(a.depth(), b.depth());
    assert_eq!(a.pixels(), b.pixels());
}
#[test]
fn independent_baked_ordinary_map_proves_texture_and_pixel_witness() {
    let (asset, requested) = parse(true);
    assert_eq!(requested, [LIB, IMG, IMG, IMG, IMG]);
    assert_uv(&asset, true);
    let mut source = Imported::from_asset(&asset).unwrap();
    pick(&source.stage, &BAKED_TOP);
    let lit = render(&source.stage);
    let flat = GlbExport::new(&source.stage).to_bytes().unwrap();
    let back = Imported::glb(&flat).unwrap();
    exact_lit(&render(&back.stage), &lit, "ordinary baked roundtrip");
    unlit(&mut source);
    let colors = centers(&render(&source.stage));
    println!("R56 ordinary baked unlit analytic centers={colors:?}");
    assert_eq!(colors, EXPECTED);
}
#[test]
fn complete_mtl_options_match_independent_baked_uv_and_ordinary_glb_reimport() {
    let (asset, calls) = parse(false);
    let (reference, reference_calls) = parse(true);
    let mut source = Imported::from_asset(&asset).unwrap();
    let mut baked = Imported::from_asset(&reference).unwrap();
    let actual = render(&source.stage);
    let expected = render(&baked.stage);
    println!(
        "R56 targeted calls={calls:?} reference_calls={reference_calls:?} textures={} image_count={}",
        asset.textures.len(),
        asset.images.len()
    );
    // Compare real images even on old product where the maps are absent.
    exact_lit(&actual, &expected, "complete options");
    assert_eq!(calls, [LIB, IMG, IMG, IMG, IMG]);
    assert_eq!(asset.textures.len(), 4);
    assert_eq!(asset.images.len(), 4);
    assert_uv(&asset, false);
    pick(&source.stage, &RAW_TOP);
    pick(&baked.stage, &BAKED_TOP);
    for (i, binding) in source
        .stage
        .node_bindings(source.nodes[0].unwrap())
        .iter()
        .enumerate()
    {
        let m = source.stage.materials.get(binding.material).unwrap();
        let tex = m.texture.as_ref().unwrap();
        assert_eq!(tex.address_modes(), [AddressMode::Repeat; 2]);
        assert_eq!(tex.filter(), TextureFilter::Linear);
        let sample = tex.sample(m.base_color_uv.apply(RAW_TOP[i]));
        assert_eq!(sample, EXPECTED[i].map(|x| f32::from(x) / 255.));
    }
    let flat = GlbExport::new(&source.stage).to_bytes().unwrap();
    let json = json_text(&flat);
    assert!(json.contains("KHR_texture_transform"));
    let re = assets::load_gltf_with_sampler_filters(&flat, Limits::default(), |_| None).unwrap();
    assert_uv(re.asset(), false);
    assert!(
        re.texture_filters()
            .iter()
            .all(|&f| f == assets::GltfTextureFilter::Linear)
    );
    let loaded = Imported::from_parsed_gltf(&re).unwrap();
    exact_lit(&render(&loaded.stage), &actual, "transformed GLB roundtrip");
    pick(&loaded.stage, &RAW_TOP);
    unlit(&mut source);
    unlit(&mut baked);
    let a = render(&source.stage);
    let b = render(&baked.stage);
    assert_eq!(a.pixels(), b.pixels());
    assert_eq!(centers(&a), EXPECTED);
    println!(
        "R56 corrected unlit analytic centers={:?} wire_bytes={} exact_rgba_depth_roundtrip=true",
        centers(&a),
        flat.len()
    );
}
