//! Proposed native explicit lightmap API contract. Separate compile-red
//! target: do not compile it during the old actual GPU baseline.
#![cfg(not(target_arch = "wasm32"))]
#[path = "r69_gpu_baked_lightmap_support/mod.rs"]
mod support;

use tria_wgpu::{GpuBakedLightmap, GpuBakedLightmapFallback, GpuBakedLightmapStatus};

#[test]
fn r69_baked_lightmap_cpu_reference_desired() {
    support::exercise_cpu();
}

#[test]
#[ignore = "requires a real native GPU adapter"]
fn r69_gpu_baked_lightmap_desired() {
    support::exercise_gpu(true, |gpu, fixture, _mode| {
        let requests: Vec<_> = fixture
            .active_request
            .then_some(GpuBakedLightmap {
                draw_index: 1,
                source: &fixture.source,
                uv: fixture.uv,
                transform: fixture.transform,
                intensity: fixture.intensity,
            })
            .into_iter()
            .collect();
        let (image, status) = gpu
            .render_to_rgba_with_baked_lightmaps(
                &fixture.ordinary,
                support::SIZE,
                support::SIZE,
                &requests,
            )
            .unwrap();
        let label = match status {
            GpuBakedLightmapStatus::Applied => "applied",
            GpuBakedLightmapStatus::NoActiveDraws => "no-active",
            GpuBakedLightmapStatus::LegacyFallback(GpuBakedLightmapFallback::UnsupportedTier) => {
                "unsupported-tier"
            }
            unexpected => panic!("R69 unexpected native baked lightmap status: {unexpected:?}"),
        };
        (image, label)
    });
}
