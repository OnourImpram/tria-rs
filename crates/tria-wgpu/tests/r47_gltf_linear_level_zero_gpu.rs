//! Actual software-adapter glTF level-zero bilinear witness. An 8x1 stripe
//! is invariant along V, but its V derivative is large. The independent
//! constant-UV reference uses the same exact bilinear U coordinate and texels
//! without minification. No cross-engine/hardware pixel claim.
#![cfg(not(target_arch = "wasm32"))]
use tria::{assets::Limits, export::GlbExport, prelude::*};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: [u32; 2] = [81, 63];
const LV0: &str = r#""magFilter":9729,"minFilter":9729"#;
const MIP: &str = r#""magFilter":9729,"minFilter":9987"#;
const NEAR: &str = r#""magFilter":9728,"minFilter":9728"#;
const RGBA: [u8; 32] = [
    255, 0, 0, 255, 0, 0, 255, 255, 255, 0, 0, 255, 0, 0, 255, 255, 255, 0, 0, 255, 0, 0, 255, 255,
    255, 0, 0, 255, 0, 0, 255, 255,
];
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];
fn model(pair: Option<&str>, varying: bool) -> Imported {
    let p = [
        [-0.75_f32, -0.75, 0.25],
        [0.75, -0.75, 0.25],
        [0., 0.75, 0.25],
    ];
    // Exact x=0.25 in texel coordinates: 75% red + 25% blue, neither
    // nearest red nor the 50/50 average of the full stripe mip.
    let uv = if varying {
        [[0.09375_f32, 0.], [0.09375, 0.], [0.09375, 8192.]]
    } else {
        [[0.09375, 0.5]; 3]
    };
    let mut bin = Vec::new();
    bin.extend(p.into_iter().flatten().flat_map(f32::to_le_bytes));
    bin.extend(
        [[0_f32, 0., 1.]; 3]
            .into_iter()
            .flatten()
            .flat_map(f32::to_le_bytes),
    );
    bin.extend(uv.into_iter().flatten().flat_map(f32::to_le_bytes));
    assert_eq!(bin.len(), 96);
    let png = tria::render::encode_png(8, 1, &RGBA).unwrap();
    let s = pair.unwrap_or("");
    let sampler = if pair.is_some() {
        r#","sampler":0"#
    } else {
        ""
    };
    let j = format!(
        r#"{{"asset":{{"version":"2.0"}},"extensionsUsed":["KHR_materials_unlit"],"buffers":[{{"uri":"mesh.bin","byteLength":96}}],
      "bufferViews":[{{"buffer":0,"byteLength":36}},{{"buffer":0,"byteOffset":36,"byteLength":36}},{{"buffer":0,"byteOffset":72,"byteLength":24}}],
      "accessors":[{{"bufferView":0,"componentType":5126,"type":"VEC3","count":3,"min":[-0.75,-0.75,0.25],"max":[0.75,0.75,0.25]}},
      {{"bufferView":1,"componentType":5126,"type":"VEC3","count":3}},{{"bufferView":2,"componentType":5126,"type":"VEC2","count":3}}],
      "images":[{{"uri":"stripe.png"}}],"samplers":[{{{s}}}],"textures":[{{"source":0{sampler}}}],
      "materials":[{{"pbrMetallicRoughness":{{"baseColorTexture":{{"index":0}}}},"extensions":{{"KHR_materials_unlit":{{}}}}}}],
      "meshes":[{{"primitives":[{{"attributes":{{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2}},"material":0}}]}}],
      "nodes":[{{"mesh":0}}],"scenes":[{{"nodes":[0]}}],"scene":0}}"#
    );
    let m = Imported::gltf_with_limits(&j, Limits::default(), 32, |uri| match uri {
        "mesh.bin" => Some(bin.clone()),
        "stripe.png" => Some(png.clone()),
        _ => None,
    })
    .unwrap();
    let b = m.stage.node_bindings(m.nodes[0].unwrap())[0];
    let mat = m.stage.materials.get(b.material).unwrap();
    assert!(mat.unlit);
    assert_eq!(mat.texture.as_ref().unwrap().rgba(), &RGBA);
    m
}
fn frame(m: &Imported) -> Frame {
    let mut f = m
        .stage
        .extract(Mat4::IDENTITY, Vec3::Z * 2., false)
        .unwrap();
    f.clear = [0.; 4];
    f.post_process.tone_map = ToneMapMode::Linear;
    f
}
fn diff(a: &[u8], b: &[u8]) -> usize {
    assert_eq!(a.len(), (SIZE[0] * SIZE[1] * 4) as usize);
    assert_eq!(a.len(), b.len());
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(a, b)| a != b)
        .count()
}
fn center(a: &[u8]) -> [u8; 4] {
    let i = ((SIZE[1] / 2 * SIZE[0] + SIZE[0] / 2) * 4) as usize;
    a[i..i + 4].try_into().unwrap()
}
fn coverage(a: &[u8]) -> usize {
    a.as_chunks::<4>().0.iter().filter(|c| c[3] != 0).count()
}

#[test]
#[ignore = "requires actual native WebGPU adapter"]
fn r47_gpu_desired_explicit_bilinear_level_zero_not_trilinear() {
    let varying_lv0 = model(Some(LV0), true);
    let mipped = model(Some(MIP), true);
    let omitted = model(None, true);
    let constant = model(Some(MIP), false);
    let nearest = model(Some(NEAR), true);
    let bytes = GlbExport::new(&varying_lv0.stage).to_bytes().unwrap();
    let back = Imported::glb(&bytes).unwrap();
    let mut ok = true;
    for (force_tier1, samples, tier) in MODES {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            sample_count: samples,
            shadow_size: 0,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), samples);
        if std::env::var_os("TRIA_R47_REQUIRE_SOFTWARE_VULKAN").is_some() {
            assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
            assert_eq!(gpu.adapter_info().driver, "llvmpipe");
            assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        }
        println!(
            "R47_LINEAR_GPU_ADAPTER {tier:?} samples={samples} hdr={:?} {:?}",
            gpu.hdr_format(),
            gpu.adapter_info()
        );
        let mut render = |m| {
            gpu.render_to_rgba(&frame(m), SIZE[0], SIZE[1])
                .unwrap()
                .rgba
        };
        let wanted = render(&constant);
        let legacy = render(&mipped);
        let near = render(&nearest);
        let wc = center(&wanted);
        let lc = center(&legacy);
        let nc = center(&near);
        let effect = diff(&wanted, &legacy);
        let near_effect = diff(&wanted, &near);
        assert!(effect > 500 && near_effect > 500 && coverage(&wanted) > 500);
        assert!(wc[0] > wc[2] + 50 && wc[2] > 100 && wc[3] == 255);
        assert!(i32::from(lc[0]).abs_diff(i32::from(lc[2])) <= 3 && lc[3] == 255);
        assert_eq!(nc, [255, 0, 0, 255]);
        assert_eq!(
            diff(&render(&omitted), &legacy),
            0,
            "omitted sampler uses existing mip fallback"
        );
        let actual = render(&varying_lv0);
        let returned = render(&back);
        let desired = diff(&actual, &wanted);
        let reimport_diff = diff(&returned, &wanted);
        let old = diff(&actual, &legacy) == 0;
        println!(
            "R47_LINEAR_GPU/case {tier:?} samples={samples} old_equal={old} desired_diff={desired} reimport_diff={reimport_diff} effect={effect} nearest_effect={near_effect} coverage={} desired_center={wc:?} mip_center={lc:?} nearest_center={nc:?} actual_center={:?}",
            coverage(&actual),
            center(&actual)
        );
        ok &= desired == 0 && reimport_diff == 0 && !old;
    }
    assert!(ok, "R47 desired exact actual GPU linear level-zero");
}
