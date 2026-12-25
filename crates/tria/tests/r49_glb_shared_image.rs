//! Independent stage authoring witness for shared image backing through GLB.
//! The current writer emits valid but redundant PNGs; the desired assertion
//! specifies resource preservation, not a glTF conformance failure.
#![cfg(feature = "assets")]

use std::sync::Arc;
use tria::{
    ImportError,
    assets::{self, AssetError, Image, Limits, WrapMode},
    export::GlbExport,
    prelude::*,
};

const SIZE: [u32; 2] = [101, 65];
const RGBA: [u8; 16] = [
    237, 13, 48, 255, 18, 144, 233, 255, 55, 225, 72, 255, 176, 65, 195, 255,
];
const UV0: [f32; 2] = [0.4, 0.25];
const UV1: [f32; 2] = [0.75, 0.75];
const XS: [f32; 3] = [-0.65, 0., 0.65];
const NAMES: [&str; 3] = ["nearest", "linear", "secondary"];

fn mesh() -> MeshData {
    let mut m = MeshData::from_vertices_with_topology(
        [
            [-0.23, -0.32, 0.25],
            [0.23, -0.32, 0.25],
            [0.23, 0.32, 0.25],
            [-0.23, 0.32, 0.25],
        ]
        .map(|p| Vertex {
            position: Vec3::from_array(p),
            normal: Vec3::Z,
            uv: UV0,
        })
        .to_vec(),
        vec![0, 1, 2, 0, 2, 3],
        Topology::TriangleList,
    )
    .unwrap();
    m.set_uv1(Some(vec![UV1; 4])).unwrap();
    m
}
fn attach_materials(materials: [Material; 3]) -> Stage {
    let mut stage = Stage::default();
    let g = stage.meshes.insert(mesh());
    for ((name, x), material) in NAMES.into_iter().zip(XS).zip(materials) {
        let material = stage.materials.insert(material);
        let mut node = Node::new(name);
        node.transform_mut().set_translation(Vec3::new(x, 0., 0.));
        let node = stage.scene.add_root(node).unwrap();
        stage.attach(node, g, material).unwrap();
    }
    stage
}
fn shared_stage(textured: bool) -> Stage {
    let storage = Texture::new(2, 2, RGBA.to_vec()).unwrap();
    let nearest = Arc::new(
        storage
            .clone()
            .with_filter(TextureFilter::Nearest)
            .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge),
    );
    let linear = Arc::new(
        storage
            .clone()
            .with_filter(TextureFilter::Linear)
            .with_linear_level_zero(true)
            .with_address_modes(AddressMode::Repeat, AddressMode::MirrorRepeat),
    );
    let secondary = Arc::new(nearest.as_ref().clone().with_secondary_uv(true));
    assert!(std::ptr::eq(nearest.rgba(), linear.rgba()));
    assert!(std::ptr::eq(nearest.rgba(), secondary.rgba()));
    assert!(!Arc::ptr_eq(&nearest, &linear) && !Arc::ptr_eq(&nearest, &secondary));
    attach_materials([
        Material {
            texture: textured.then(|| nearest.clone()),
            unlit: true,
            ..Default::default()
        },
        Material {
            texture: textured.then_some(linear),
            unlit: true,
            ..Default::default()
        },
        Material {
            base_color: [0., 0., 0., 1.],
            metallic: 0.,
            roughness: 1.,
            texture: textured.then_some(nearest),
            emissive: [1.; 3],
            emissive_texture: textured.then_some(secondary),
            ..Default::default()
        },
    ])
}
fn imported_material<'a>(stage: &'a Stage, name: &str) -> &'a Material {
    let node = stage
        .scene
        .roots()
        .iter()
        .copied()
        .find(|&id| stage.scene.node(id).unwrap().name() == name)
        .unwrap();
    let b = stage.node_bindings(node);
    assert_eq!(b.len(), 1);
    stage.materials.get(b[0].material).unwrap()
}
fn views(stage: &Stage) -> [&Arc<Texture>; 3] {
    let a = imported_material(stage, NAMES[0]);
    let b = imported_material(stage, NAMES[1]);
    let c = imported_material(stage, NAMES[2]);
    assert!(Arc::ptr_eq(
        a.texture.as_ref().unwrap(),
        c.texture.as_ref().unwrap()
    ));
    [
        a.texture.as_ref().unwrap(),
        b.texture.as_ref().unwrap(),
        c.emissive_texture.as_ref().unwrap(),
    ]
}
fn assert_view_semantics(stage: &Stage) {
    let [a, b, c] = views(stage);
    for v in [a, b, c] {
        assert_eq!(v.rgba(), RGBA);
        assert_eq!(v.color_space(), ColorSpace::Srgb);
    }
    assert_eq!(a.address_modes(), [AddressMode::ClampToEdge; 2]);
    assert_eq!(
        b.address_modes(),
        [AddressMode::Repeat, AddressMode::MirrorRepeat]
    );
    assert_eq!(c.address_modes(), a.address_modes());
    assert_eq!(a.filter(), TextureFilter::Nearest);
    assert_eq!(b.filter(), TextureFilter::Linear);
    assert_eq!(c.filter(), TextureFilter::Nearest);
    assert!(b.linear_level_zero());
    assert!(!a.uses_secondary_uv() && !b.uses_secondary_uv() && c.uses_secondary_uv());
    assert!(!Arc::ptr_eq(a, b) && !Arc::ptr_eq(a, c) && !Arc::ptr_eq(b, c));
    assert_ne!(a.sample(UV0), b.sample(UV0));
    assert_ne!(a.sample(UV0), c.sample(UV1));
}
fn render(stage: &Stage) -> SoftwareFramebuffer {
    let mut f = stage.extract(Mat4::IDENTITY, Vec3::Z * 2., false).unwrap();
    f.clear = [0.; 4];
    f.ambient = [0.; 3];
    f.sun.color = [0.; 3];
    f.lights = Default::default();
    f.environment = None;
    f.csm = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    let mut im = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    im.render_with_workers(&f, 1).unwrap();
    im
}
fn centers(im: &SoftwareFramebuffer) -> [[u8; 4]; 3] {
    XS.map(|x| {
        let px = ((x + 1.) * 0.5 * SIZE[0] as f32) as usize;
        let i = (SIZE[1] as usize / 2) * SIZE[0] as usize + px;
        assert!(im.depth()[i] < 1.);
        im.pixels()[i]
    })
}
fn diff(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) -> usize {
    assert_eq!(a.depth(), b.depth());
    a.pixels()
        .iter()
        .zip(b.pixels())
        .filter(|(a, b)| a != b)
        .count()
}
fn bin_size(glb: &[u8]) -> usize {
    assert_eq!(&glb[..4], b"glTF");
    let json = u32::from_le_bytes(glb[12..16].try_into().unwrap()) as usize;
    assert_eq!(&glb[16..20], b"JSON");
    let p = 20 + json;
    assert_eq!(&glb[p + 4..p + 8], b"BIN\0");
    let n = u32::from_le_bytes(glb[p..p + 4].try_into().unwrap()) as usize;
    assert_eq!(p + 8 + n, glb.len());
    n
}
fn encoded_bytes(asset: &assets::Asset) -> usize {
    asset
        .images
        .iter()
        .map(|img| match img {
            Image::Encoded(b) => b.len(),
            Image::External(_) => panic!("export must embed images"),
        })
        .sum()
}
fn load_budget(glb: &[u8], encoded: usize, decoded: usize) -> Result<Imported, ImportError> {
    Imported::glb_with_limits(
        glb,
        Limits {
            max_buffer_bytes: encoded,
            ..Limits::default()
        },
        decoded,
    )
}

#[test]
fn r49_image_prior_roundtrip_sampling_uv_and_logical_view_budget() {
    let stage = shared_stage(true);
    assert_view_semantics(&stage);
    let glb = GlbExport::new(&stage).to_bytes().unwrap();
    let asset = assets::load_glb(&glb).unwrap();
    assert_eq!(asset.textures.len(), 3);
    let ai = asset.materials[0].base_color_texture.unwrap();
    let bi = asset.materials[1].base_color_texture.unwrap();
    let ci = asset.materials[2].emissive_texture.unwrap();
    assert_eq!(asset.textures[ai].wrap_s, WrapMode::ClampToEdge);
    assert_eq!(asset.textures[bi].wrap_s, WrapMode::Repeat);
    assert_eq!(asset.textures[bi].wrap_t, WrapMode::MirroredRepeat);
    assert_eq!(asset.textures[ci].wrap_s, WrapMode::ClampToEdge);
    assert_eq!(asset.materials[2].uv.emissive.set, 1);
    for i in 0..3 {
        assert_eq!(asset.decode_texture(i).unwrap().pixels, RGBA);
    }
    let actual_bound = bin_size(&glb) + encoded_bytes(&asset);
    let back = load_budget(&glb, actual_bound, 48).unwrap();
    assert_eq!(back.stage.textures.len(), 3);
    assert_view_semantics(&back.stage);
    assert!(matches!(
        load_budget(&glb, actual_bound, 47),
        Err(ImportError::Asset(AssetError::Limit(
            "decoded stage textures"
        )))
    ));
    assert!(matches!(
        load_budget(&glb, actual_bound - 1, 48),
        Err(ImportError::Asset(AssetError::Limit(
            "embedded image bytes"
        )))
    ));
    let a = render(&stage);
    let b = render(&back.stage);
    let d = diff(&a, &b);
    let c = centers(&a);
    assert_ne!(c[0], c[1]);
    assert_ne!(c[0], c[2]);
    assert_ne!(c[1], c[2]);
    assert!(c.iter().all(|p| p[3] == 255));
    assert_eq!(d, 0);
    println!(
        "R49_IMAGE/positive views=3 budget48=true reject47=true exact_encoded_bound=true roundtrip_diff={d} centers={c:?}"
    );
}

#[test]
fn r49_image_prior_independent_backing_and_conversion_stay_distinct() {
    let a = Arc::new(
        Texture::new(2, 2, RGBA.to_vec())
            .unwrap()
            .with_filter(TextureFilter::Nearest),
    );
    let independent = Arc::new(
        Texture::new(2, 2, RGBA.to_vec())
            .unwrap()
            .with_filter(TextureFilter::Linear),
    );
    assert!(!std::ptr::eq(a.rgba(), independent.rgba()));
    let linear_source = Arc::new(a.as_ref().clone().with_color_space(ColorSpace::Linear));
    assert!(std::ptr::eq(a.rgba(), linear_source.rgba()));
    let stage = attach_materials([
        Material {
            texture: Some(a.clone()),
            unlit: true,
            ..Default::default()
        },
        Material {
            texture: Some(independent),
            unlit: true,
            ..Default::default()
        },
        Material {
            texture: Some(linear_source),
            metallic_roughness_texture: Some(a),
            ..Default::default()
        },
    ]);
    let glb = GlbExport::new(&stage).to_bytes().unwrap();
    let asset = assets::load_glb(&glb).unwrap();
    assert_eq!(asset.images.len(), 4);
    let idx = [
        asset.materials[0].base_color_texture.unwrap(),
        asset.materials[1].base_color_texture.unwrap(),
        asset.materials[2].base_color_texture.unwrap(),
        asset.materials[2].metallic_roughness_texture.unwrap(),
    ];
    let ids = idx.map(|i| asset.textures[i].image);
    for i in 0..ids.len() {
        for j in 0..i {
            assert_ne!(ids[i], ids[j]);
        }
    }
    let decode = |i: usize| asset.decode_texture(idx[i]).unwrap().pixels;
    assert_eq!(decode(0), RGBA);
    assert_eq!(decode(1), RGBA);
    let mut to_srgb = RGBA;
    let mut to_linear = RGBA;
    for texel in 0..4 {
        for band in 0..3 {
            let i = texel * 4 + band;
            let v = f64::from(RGBA[i]) / 255.;
            let oetf = if v <= 0.0031308 {
                v * 12.92
            } else {
                1.055 * v.powf(1. / 2.4) - 0.055
            };
            let eotf = if v <= 0.04045 {
                v / 12.92
            } else {
                ((v + 0.055) / 1.055).powf(2.4)
            };
            to_srgb[i] = (oetf * 255.).round() as u8;
            to_linear[i] = (eotf * 255.).round() as u8;
        }
    }
    assert_eq!(decode(2), to_srgb);
    assert_eq!(decode(3), to_linear);
    assert_ne!(decode(2), decode(0));
    assert_ne!(decode(3), decode(0));
    assert!(Imported::glb(&glb).is_ok());
    println!(
        "R49_IMAGE/positive independent_equal_bytes=true source_conversion=true target_conversion=true images=4"
    );
}

#[test]
fn r49_image_desired_single_png_preserves_shared_backing_on_roundtrip() {
    let stage = shared_stage(true);
    let glb = GlbExport::new(&stage).to_bytes().unwrap();
    let asset = assets::load_glb(&glb).unwrap();
    let back = Imported::glb(&glb).unwrap();
    assert_view_semantics(&back.stage);
    let [a, b, c] = views(&back.stage);
    let shared = std::ptr::eq(a.rgba(), b.rgba()) && std::ptr::eq(a.rgba(), c.rgba());
    let all_source = asset.textures.len() == 3
        && asset
            .textures
            .iter()
            .all(|t| t.image == asset.textures[0].image);
    let png = tria::render::encode_png(2, 2, &RGBA).unwrap();
    let bare = GlbExport::new(&shared_stage(false)).to_bytes().unwrap();
    let expected_bin = bin_size(&bare) + png.len().next_multiple_of(4);
    let expected_bound = expected_bin + png.len();
    let tight_ok = load_budget(&glb, expected_bound, 48).is_ok();
    let tight_reject = matches!(
        load_budget(&glb, expected_bound - 1, 48),
        Err(ImportError::Asset(AssetError::Limit(_)))
    );
    let exact_png =
        asset.images.len() == 1 && matches!(&asset.images[0], Image::Encoded(b) if *b == png);
    println!(
        "R49_IMAGE/desired images={} textures={} all_source={all_source} backing_shared={shared} bin={} expected_bin={expected_bin} tight_ok={tight_ok} tight_reject={tight_reject} exact_png={exact_png}",
        asset.images.len(),
        asset.textures.len(),
        bin_size(&glb)
    );
    assert!(
        all_source
            && shared
            && bin_size(&glb) == expected_bin
            && tight_ok
            && tight_reject
            && exact_png,
        "R49 desired single shared PNG and preserved decoded backing with independent sampling views"
    );
}
