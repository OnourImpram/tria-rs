//! Native adapter compressed-format evidence. Every optional family is
//! exercised: real compressed sampling when advertised, or exact documented
//! white fallback when unavailable. The latter is not decoder coverage.
#![cfg(not(target_arch = "wasm32"))]
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, CompressedFormat as Format, CompressedMip, Draw, Frame, Material, Texture,
};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, Renderer};

fn solid_block(format: Format, value: u8) -> [u8; 16] {
    // Mid-tone flat blocks, using the same legal encoded bytes in each
    // linear/sRGB format pair, not format-specific recompression.
    match format {
        Format::Bc7RgbaUnorm | Format::Bc7RgbaUnormSrgb => {
            // BC7 mode 6: equal 7-bit RGB endpoint pair, equal alpha
            // endpoints, zero p-bits/selectors. The fixture values are even.
            let mut bits = 1_u128 << 6;
            for shift in [7, 14, 21, 28, 35, 42] {
                bits |= u128::from(value / 2) << shift;
            }
            for shift in [49, 56] {
                bits |= 127_u128 << shift;
            }
            bits.to_le_bytes()
        }
        Format::Etc2Rgba8Unorm | Format::Etc2Rgba8UnormSrgb => {
            // EAC alpha base 255, zero multiplier. ETC individual RGB
            // mode, equal 4-bit endpoints in both subblocks, zero selectors.
            let nibble = value >> 4;
            let c = (nibble << 4) | nibble;
            [255, 13, 0, 0, 0, 0, 0, 0, c, c, c, 0, 0, 0, 0, 0]
        }
        Format::Astc4x4RgbaUnorm | Format::Astc4x4RgbaUnormSrgb => {
            // ASTC LDR constant-color (void-extent) block.
            [
                0xfc, 0xfd, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, value, value, value, value, value,
                value, 255, 255,
            ]
        }
    }
}
fn mip(format: Format, w: u32, h: u32, value: u8) -> CompressedMip {
    CompressedMip {
        width: w,
        height: h,
        data: solid_block(format, value).repeat(format.expected_bytes(w, h).unwrap() / 16),
    }
}
fn full_chain(format: Format) -> Vec<CompressedMip> {
    // GPU-compatible block-aligned NPOT base with physical sub-block tail.
    // The terminal 1x1 stores a different color from EVERY earlier mip,
    // so merely rendering the base or a truncated upload cannot pass.
    let mut w = 12;
    let mut h = 20;
    let mut out = Vec::new();
    loop {
        out.push(mip(format, w, h, if w == 1 && h == 1 { 128 } else { 64 }));
        if w == 1 && h == 1 {
            break;
        }
        w = (w / 2).max(1);
        h = (h / 2).max(1);
    }
    out
}
fn identical(actual: &[u8], expected: &[u8], label: &str) {
    assert_eq!(actual.len(), expected.len());
    assert_eq!(
        actual.iter().zip(expected).filter(|(a, b)| a != b).count(),
        0,
        "{label}"
    );
}

#[test]
#[ignore = "requires WebGPU adapter; individual compression features optional"]
fn compressed_npot_full_chain_and_srgb_reinterpretation_match_actual_gpu_sampling() {
    let plane = MeshData::plane(2., 2.).unwrap();
    let mesh = Arc::new(
        MeshData::from_vertices(
            plane
                .vertices()
                .iter()
                .map(|v| Vertex {
                    uv: [v.uv[0] * 512., v.uv[1] * 512.],
                    ..*v
                })
                .collect(),
            plane.indices().to_vec(),
        )
        .unwrap(),
    );
    let node = Scene::new().add_root(Node::new("compressed NPOT")).unwrap();
    let frame = |texture: Texture| {
        let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.);
        f.clear = [0., 0., 0., 1.];
        f.draws.push(
            Draw::new(
                node,
                mesh.clone(),
                Arc::new(Material {
                    unlit: true,
                    texture: Some(Arc::new(texture)),
                    ..Default::default()
                }),
                Mat4::from_translation(Vec3::Z * 0.5),
            )
            .unwrap(),
        );
        f
    };
    let pairs = [
        (
            "bc7",
            Format::Bc7RgbaUnorm,
            Format::Bc7RgbaUnormSrgb,
            wgpu::Features::TEXTURE_COMPRESSION_BC,
        ),
        (
            "etc2",
            Format::Etc2Rgba8Unorm,
            Format::Etc2Rgba8UnormSrgb,
            wgpu::Features::TEXTURE_COMPRESSION_ETC2,
        ),
        (
            "astc",
            Format::Astc4x4RgbaUnorm,
            Format::Astc4x4RgbaUnormSrgb,
            wgpu::Features::TEXTURE_COMPRESSION_ASTC,
        ),
    ];
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        // The renderer requests exactly the adapter's advertised subset of
        // these optional features. Use the actual negotiated device feature
        // and actual render tier, not the requested force_tier1 option.
        let tier = match gpu.tier() {
            RenderTier::WebGpuFull => "full",
            RenderTier::WebGl2Downlevel => "downlevel",
        };
        let center = 4 * (32 * 64 + 32);
        for (family, linear, srgb, feature) in pairs {
            let blocks = full_chain(linear);
            assert_eq!(blocks.len(), 5);
            let source = |format| Texture::from_compressed(12, 20, format, blocks.clone()).unwrap();
            if !gpu.device().features().contains(feature) {
                // Sampling a format the device cannot decode is intentionally
                // a white 1x1 texture. Compare to a separate RGBA8 reference
                // with the matching encoding, for BOTH formats in the pair.
                // This tests the fallback, not compressed decoder support.
                for (format, color_space) in
                    [(linear, ColorSpace::Linear), (srgb, ColorSpace::Srgb)]
                {
                    let white = Texture::new(1, 1, vec![255; 4])
                        .unwrap()
                        .with_color_space(color_space);
                    let reference = gpu.render_to_rgba(&frame(white), 64, 64).unwrap().rgba;
                    assert_eq!(
                        &reference[center..center + 4],
                        &[255; 4],
                        "white reference must actually render"
                    );
                    let actual = gpu
                        .render_to_rgba(&frame(source(format)), 64, 64)
                        .unwrap()
                        .rgba;
                    identical(
                        &actual,
                        &reference,
                        "unavailable compressed format white fallback",
                    );
                }
                gpu.check_errors().unwrap();
                eprintln!(
                    "{} {linear:?}/{srgb:?}: device lacks {feature:?}; both white fallbacks exact, compressed sampling unavailable",
                    gpu.backend_label()
                );
                eprintln!(
                    "COMPRESSION_CAPABILITY tier={tier} family={family} advertised=false result=fallback-exact"
                );
                continue;
            }
            let lin = gpu
                .render_to_rgba(&frame(source(linear)), 64, 64)
                .unwrap()
                .rgba;
            let gamma = gpu
                .render_to_rgba(&frame(source(srgb)), 64, 64)
                .unwrap()
                .rgba;
            assert!(
                gamma[center] > 60 && gamma[center] < 210,
                "valid compressed midtone, not a fallback placeholder"
            );
            assert!(
                lin[center] > gamma[center].saturating_add(20),
                "linear reinterpretation must produce a visibly distinct midtone"
            );
            let actual = gpu
                .render_to_rgba(
                    &frame(source(srgb).with_color_space(ColorSpace::Linear)),
                    64,
                    64,
                )
                .unwrap()
                .rgba;
            identical(&actual, &lin, "sRGB->linear compressed reinterpretation");
            let actual = gpu
                .render_to_rgba(
                    &frame(source(linear).with_color_space(ColorSpace::Srgb)),
                    64,
                    64,
                )
                .unwrap()
                .rgba;
            identical(&actual, &gamma, "linear->sRGB compressed reinterpretation");
            // One valid base block (4x4) with the terminal color provides an
            // independent GPU-sampled reference with no mip upload or truncation.
            for (format, expected) in [(linear, &lin), (srgb, &gamma)] {
                let terminal =
                    Texture::from_compressed(4, 4, format, vec![mip(format, 4, 4, 128)]).unwrap();
                let reference = gpu.render_to_rgba(&frame(terminal), 64, 64).unwrap().rgba;
                identical(expected, &reference, "NPOT terminal 1x1 mip vs solid 4x4");
                let base =
                    Texture::from_compressed(4, 4, format, vec![mip(format, 4, 4, 64)]).unwrap();
                let base = gpu.render_to_rgba(&frame(base), 64, 64).unwrap().rgba;
                assert!(
                    expected[center] > base[center].saturating_add(20),
                    "wrong mip must visibly differ"
                );
            }
            gpu.check_errors().unwrap();
            eprintln!(
                "{} {linear:?}/{srgb:?}: actual linear/sRGB center={}/{}; terminal mip and both reinterpretations exact",
                gpu.backend_label(),
                lin[center],
                gamma[center]
            );
            eprintln!(
                "COMPRESSION_CAPABILITY tier={tier} family={family} advertised=true result=sampled-exact"
            );
        }
    }
}
