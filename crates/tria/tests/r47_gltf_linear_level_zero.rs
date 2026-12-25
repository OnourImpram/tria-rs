//! Exact explicit glTF LINEAR/LINEAR sampler semantics. Independently authored
//! 8x1 texture, no external fixture. CPU level-zero sampling is a prior
//! positive; the desired parser/view distinction and GLB metadata may fail.
#![cfg(feature = "assets")]
use std::sync::Arc;
use tria::{
    ImportError,
    assets::{self, AssetError, Limits},
    export::GlbExport,
    prelude::*,
};

const LV0: &str = r#""magFilter":9729,"minFilter":9729"#;
const MIP: &str = r#""magFilter":9729,"minFilter":9987"#;
const NEAREST: &str = r#""magFilter":9728,"minFilter":9728"#;
const WARN: &str = "non-default sampler filter";
const RGBA: [u8; 32] = [
    255, 0, 0, 255, 0, 0, 255, 255, 255, 0, 0, 255, 0, 0, 255, 255, 255, 0, 0, 255, 0, 0, 255, 255,
    255, 0, 0, 255, 0, 0, 255, 255,
];
const UV: [f32; 2] = [0.09375, 0.5];

fn geometry(varying: bool) -> Vec<u8> {
    let p = [
        [-0.75_f32, -0.75, 0.25],
        [0.75, -0.75, 0.25],
        [0., 0.75, 0.25],
    ];
    let uv = if varying {
        [[UV[0], 0.], [UV[0], 0.], [UV[0], 8192.]]
    } else {
        [UV; 3]
    };
    let mut b = Vec::new();
    b.extend(p.into_iter().flatten().flat_map(f32::to_le_bytes));
    b.extend(
        [[0_f32, 0., 1.]; 3]
            .into_iter()
            .flatten()
            .flat_map(f32::to_le_bytes),
    );
    b.extend(uv.into_iter().flatten().flat_map(f32::to_le_bytes));
    assert_eq!(b.len(), 96);
    b
}
fn document(pairs: &[Option<&str>]) -> String {
    let samplers = pairs
        .iter()
        .map(|p| format!("{{{}}}", p.unwrap_or("")))
        .collect::<Vec<_>>()
        .join(",");
    let textures = pairs
        .iter()
        .enumerate()
        .map(|(i, p)| {
            if p.is_some() {
                format!(r#"{{"source":0,"sampler":{i}}}"#)
            } else {
                r#"{"source":0}"#.into()
            }
        })
        .collect::<Vec<_>>()
        .join(",");
    let materials=(0..pairs.len()).map(|i| format!(r#"{{"name":"M{i}","pbrMetallicRoughness":{{"baseColorTexture":{{"index":{i}}}}},"extensions":{{"KHR_materials_unlit":{{}}}}}}"#)).collect::<Vec<_>>().join(",");
    let meshes=(0..pairs.len()).map(|i| format!(r#"{{"primitives":[{{"attributes":{{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2}},"material":{i}}}]}}"#)).collect::<Vec<_>>().join(",");
    let nodes = (0..pairs.len())
        .map(|i| format!(r#"{{"name":"View{i}","mesh":{i}}}"#))
        .collect::<Vec<_>>()
        .join(",");
    let roots = (0..pairs.len())
        .map(|i| i.to_string())
        .collect::<Vec<_>>()
        .join(",");
    format!(
        r#"{{"asset":{{"version":"2.0"}},"extensionsUsed":["KHR_materials_unlit"],
    "buffers":[{{"uri":"mesh.bin","byteLength":96}}],"bufferViews":[
      {{"buffer":0,"byteLength":36}},{{"buffer":0,"byteOffset":36,"byteLength":36}},{{"buffer":0,"byteOffset":72,"byteLength":24}}],
    "accessors":[{{"bufferView":0,"componentType":5126,"type":"VEC3","count":3,"min":[-0.75,-0.75,0.25],"max":[0.75,0.75,0.25]}},
      {{"bufferView":1,"componentType":5126,"type":"VEC3","count":3}},{{"bufferView":2,"componentType":5126,"type":"VEC2","count":3}}],
    "images":[{{"uri":"stripe.png"}}],"samplers":[{samplers}],"textures":[{textures}],
    "materials":[{materials}],"meshes":[{meshes}],"nodes":[{nodes}],"scenes":[{{"nodes":[{roots}]}}],"scene":0}}"#
    )
}
fn import(pairs: &[Option<&str>], budget: usize, varying: bool) -> Result<Imported, ImportError> {
    let png = tria::render::encode_png(8, 1, &RGBA).unwrap();
    let bin = geometry(varying);
    Imported::gltf_with_limits(
        &document(pairs),
        Limits::default(),
        budget,
        |uri| match uri {
            "mesh.bin" => Some(bin.clone()),
            "stripe.png" => Some(png.clone()),
            _ => panic!("unexpected URI {uri}"),
        },
    )
}
fn texture(m: &Imported, i: usize) -> Arc<Texture> {
    let n = m.nodes[i].unwrap();
    let b = m.stage.node_bindings(n)[0];
    let mat = m.stage.materials.get(b.material).unwrap();
    assert!(mat.unlit);
    let g = m.stage.meshes.get(b.mesh).unwrap();
    assert_eq!(g.triangle_count(), 1);
    let t = mat.texture.as_ref().unwrap().clone();
    assert_eq!((t.width(), t.height()), (8, 1));
    assert_eq!(t.rgba(), RGBA.as_slice());
    assert_eq!(t.color_space(), ColorSpace::Srgb);
    assert_eq!(t.address_modes(), [AddressMode::Repeat; 2]);
    t
}
fn warnings(model: &Imported) -> usize {
    model.warnings.iter().filter(|w| w.contains(WARN)).count()
}
fn assert_linear(t: &Texture) {
    let wanted = [0.75, 0., 0.25, 1.];
    for (got, want) in t.sample(UV).into_iter().zip(wanted) {
        assert!((got - want).abs() < 1e-6);
    }
}
fn json(bytes: &[u8]) -> &str {
    assert_eq!(&bytes[..4], b"glTF");
    let n = u32::from_le_bytes(bytes[12..16].try_into().unwrap()) as usize;
    assert_eq!(&bytes[16..20], b"JSON");
    std::str::from_utf8(&bytes[20..20 + n]).unwrap()
}
fn render(s: &Stage) -> SoftwareFramebuffer {
    let mut f = s.extract(Mat4::IDENTITY, Vec3::Z * 2., false).unwrap();
    f.clear = [0.; 4];
    f.post_process.tone_map = ToneMapMode::Linear;
    let mut im = SoftwareFramebuffer::new(81, 63).unwrap();
    im.render_with_workers(&f, 1).unwrap();
    im
}

#[test]
fn r47_linear_level0_ordinary_default_mip_and_omission_controls() {
    for pair in [Some(MIP), Some(""), None] {
        let m = import(&[pair, Some(MIP)], 32, true).unwrap();
        assert_eq!(warnings(&m), 0);
        let a = texture(&m, 0);
        let b = texture(&m, 1);
        assert_linear(&a);
        assert!(Arc::ptr_eq(&a, &b));
        assert_eq!(m.stage.textures.len(), 1);
        let glb = GlbExport::new(&m.stage).to_bytes().unwrap();
        assert!(json(&glb).contains(MIP));
        assert!(!json(&glb).contains(LV0));
    }
    println!("R47_LINEAR/positive ordinary=3");
}
#[test]
fn r47_linear_level0_nearest_legacy_and_mixed_controls() {
    let m = import(&[Some(NEAREST), Some(MIP)], 64, true).unwrap();
    let a = texture(&m, 0);
    let b = texture(&m, 1);
    assert_eq!(a.filter(), TextureFilter::Nearest);
    assert_eq!(a.sample(UV), [1., 0., 0., 1.]);
    assert_linear(&b);
    assert!(!Arc::ptr_eq(&a, &b));
    assert_eq!(warnings(&m), 0);
    for pair in [
        r#""magFilter":9728,"minFilter":9729"#,
        r#""minFilter":9729"#,
        r#""magFilter":9729,"minFilter":9985"#,
        r#""magFilter":9729,"minFilter":9728"#,
    ] {
        let m = import(&[Some(pair), Some(MIP)], 32, true).unwrap();
        assert_eq!(warnings(&m), 1);
        assert!(Arc::ptr_eq(&texture(&m, 0), &texture(&m, 1)));
        assert_linear(&texture(&m, 0));
    }
    // Wrapping-only native Asset remains the old public literal API; it must
    // still warn and alias both views even after filter-aware admission.
    let png = tria::render::encode_png(8, 1, &RGBA).unwrap();
    let bin = geometry(true);
    let doc = document(&[Some(LV0), Some(MIP)]);
    let raw = assets::load_gltf_with(doc.as_bytes(), Limits::default(), |uri| match uri {
        "mesh.bin" => Some(bin.as_slice()),
        "stripe.png" => Some(png.as_slice()),
        _ => None,
    })
    .unwrap();
    assert_eq!(raw.warnings.iter().filter(|w| w.contains(WARN)).count(), 1);
    let legacy = Imported::from_asset(&raw).unwrap();
    assert!(Arc::ptr_eq(&texture(&legacy, 0), &texture(&legacy, 1)));
    println!("R47_LINEAR/positive nearest_mixed_legacy=6");
}
#[test]
fn r47_linear_level0_cpu_analytic_bilinear_and_shared_identical_views() {
    let m = import(&[Some(LV0), Some(LV0)], 32, true).unwrap();
    assert!(Arc::ptr_eq(&texture(&m, 0), &texture(&m, 1)));
    assert_eq!(m.stage.textures.len(), 1);
    assert!(matches!(
        import(&[Some(LV0), Some(LV0)], 31, true),
        Err(ImportError::Asset(AssetError::Limit(
            "decoded stage textures"
        )))
    ));
    assert_linear(&texture(&m, 0));
    let varying = import(&[Some(LV0)], 32, true).unwrap();
    let fixed = import(&[Some(MIP)], 32, false).unwrap();
    let a = render(&varying.stage);
    let b = render(&fixed.stage);
    assert_eq!(a.depth(), b.depth());
    assert_eq!(a.pixels(), b.pixels());
    let center = a.pixels()[(63 / 2 * 81 + 81 / 2) as usize];
    assert!(center[0] > center[2] + 50 && center[2] > 100 && center[3] == 255);
    println!(
        "R47_LINEAR/positive cpu center={center:?} coverage={}",
        a.depth().iter().filter(|d| **d < 1.).count()
    );
}
#[test]
fn r47_linear_level0_desired_no_filter_warning_for_explicit_pair() {
    let m = import(&[Some(LV0)], 32, true).unwrap();
    assert_linear(&texture(&m, 0));
    let count = warnings(&m);
    println!(
        "R47_LINEAR/warning count={count} views={}",
        m.stage.textures.len()
    );
    assert_eq!(count, 0, "R47 desired explicit LINEAR/LINEAR is supported");
}
#[test]
fn r47_linear_level0_desired_distinct_policy_views_and_budget() {
    let p = [Some(LV0), Some(MIP)];
    let m = import(&p, 64, true).unwrap();
    let a = texture(&m, 0);
    let b = texture(&m, 1);
    assert_linear(&a);
    assert_linear(&b);
    let shared = std::ptr::eq(a.rgba().as_ptr(), b.rgba().as_ptr());
    let distinct = !Arc::ptr_eq(&a, &b);
    let reject = matches!(
        import(&p, 63, true),
        Err(ImportError::Asset(AssetError::Limit(
            "decoded stage textures"
        )))
    );
    println!(
        "R47_LINEAR/budget shared={shared} distinct={distinct} rejected63={reject} views={}",
        m.stage.textures.len()
    );
    assert!(
        shared && distinct && reject && m.stage.textures.len() == 2,
        "R47 desired explicit level-zero distinct logical sampling view"
    );
}
#[test]
fn r47_linear_level0_desired_glb_export_keeps_exact_pair() {
    let m = import(&[Some(LV0), Some(MIP)], 64, true).unwrap();
    let bytes = GlbExport::new(&m.stage).to_bytes().unwrap();
    let j = json(&bytes);
    let level0 = j.contains(LV0);
    let mip = j.contains(MIP);
    let raw = assets::load_glb(&bytes).unwrap();
    for material in &raw.materials {
        let t = raw
            .decode_texture(material.base_color_texture.unwrap())
            .unwrap();
        assert_eq!(t.pixels, RGBA);
    }
    let back = Imported::glb(&bytes).unwrap();
    let a = texture(&back, 0);
    let b = texture(&back, 1);
    let distinct = !Arc::ptr_eq(&a, &b);
    assert_linear(&a);
    assert_linear(&b);
    println!(
        "R47_LINEAR/export level0={level0} mip={mip} distinct={distinct} warnings={}",
        warnings(&back)
    );
    assert!(
        level0 && mip && distinct && warnings(&back) == 0,
        "R47 desired GLB preserves level-zero and mip sampler pairs"
    );
}
