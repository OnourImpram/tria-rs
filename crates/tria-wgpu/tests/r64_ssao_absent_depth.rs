//! Test-first actual Full GPU and forced downlevel SSAO absent-depth witness.
#![cfg(not(target_arch = "wasm32"))]

#[path = "../../tria-render/tests/r64_ssao_absent_depth_support/mod.rs"]
mod support;
use support::{Images, SIZE};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

#[test]
fn r64_ssao_absent_depth_analytic() {
    support::analytic_oracle();
}

#[test]
#[ignore = "requires actual native software Vulkan adapters"]
fn actual_ssao_absent_depth_gpu() {
    support::analytic_oracle();
    let mut total = 0;
    let mut red = 0;
    for (mode, tier1, samples, tier) in [
        ("full1", false, 1, RenderTier::WebGpuFull),
        ("full4", false, 4, RenderTier::WebGpuFull),
        ("tier1", true, 1, RenderTier::WebGl2Downlevel),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1: tier1,
            sample_count: samples,
            ..Options::default()
        }))
        .unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), samples);
        assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        let adapter = gpu.adapter_info();
        assert_eq!(adapter.backend, wgpu::Backend::Vulkan);
        assert_eq!(adapter.device_type, wgpu::DeviceType::Cpu);
        assert!(adapter.name.contains("llvmpipe"));
        println!(
            "R64_SSAO_ADAPTER mode={mode} tier={tier:?} samples={samples} hdr={:?} {adapter:?}",
            gpu.hdr_format()
        );
        let mut images = Images::new();
        for c in support::CASES {
            let frame = support::build_frame(c);
            let img = gpu
                .render_to_rgba(&frame, SIZE as u32, SIZE as u32)
                .unwrap();
            assert_eq!((img.width, img.height), (SIZE as u32, SIZE as u32));
            gpu.check_errors().unwrap();
            let count = if c.blocker { 2 } else { 1 };
            assert_eq!(
                (
                    img.stats.instances,
                    img.stats.triangles,
                    img.stats.color_draws,
                    img.stats.shadow_draws
                ),
                (count, u64::from(2 * count), count, 0)
            );
            let graph: Vec<_> = gpu.plan().ordered_names().collect();
            let a = graph.iter().position(|n| *n == "ssao");
            let b = graph.iter().position(|n| *n == "ssao_blur");
            assert_eq!(a.is_some(), c.enabled);
            assert_eq!(b.is_some(), c.enabled);
            if c.enabled {
                assert!(a.unwrap() < b.unwrap());
                assert_eq!(graph.iter().filter(|n| **n == "ssao").count(), 1);
                assert_eq!(graph.iter().filter(|n| **n == "ssao_blur").count(), 1);
            }
            support::validate_image(&img.rgba, c.blocker, !c.enabled || c.intensity == 0.0);
            support::put_raw(mode, c.name, "rgba", &img.rgba);
            println!(
                "R64_SSAO_ROW mode={mode} case={} far={:.1} slope={:.1} blocker={} enabled={} intensity={:.1} radius={:.1} bias={:.2} bytes={} depth_bytes=0 instances={} triangles={} color_draws={} shadow_draws={} graph={} native_stats=true",
                c.name,
                c.far,
                c.slope,
                c.blocker,
                c.enabled,
                c.intensity,
                support::RADIUS,
                support::BIAS,
                img.rgba.len(),
                img.stats.instances,
                img.stats.triangles,
                img.stats.color_draws,
                img.stats.shadow_draws,
                c.enabled
            );
            assert!(images.insert(c.name, img.rgba).is_none());
        }
        red += support::assess(mode, &images);
        total += images.len();
    }
    assert_eq!(total, 36);
    println!("R64_SSAO_DONE backend=gpu rows={total} red={red} workers_exact=none");
    assert_eq!(red, 0, "R64 SSAO absent-depth occlusion gap");
}
