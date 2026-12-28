//! Explicit native packed clearcoat factors against independent scalar-baked full frames.
#![cfg(not(target_arch = "wasm32"))]
mod r89_gpu_clearcoat_factors_support;

use r89_gpu_clearcoat_factors_support::{Denial, Request};
use tria_render::Frame;
use tria_wgpu::{
    GpuClearcoatFactorsError as E, GpuDrawClearcoatFactors, GpuError, Renderer, Stats, wgpu,
};

fn request(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
    requests: &[Request<'_>],
) -> Result<Stats, Denial> {
    let q: Vec<_> = requests
        .iter()
        .map(|v| GpuDrawClearcoatFactors {
            draw_index: v.draw_index,
            source: v.source,
            uv: v.uv,
            transform: v.transform,
        })
        .collect();
    r.render_with_clearcoat_factors(f, t, &q).map_err(|e| {
        let (kind, ordinal) = match e {
            E::UnsupportedTier => ("UnsupportedTier", None),
            E::UnsupportedProfile => ("UnsupportedProfile", None),
            E::ResourceBudget => ("ResourceBudget", None),
            E::InvalidDraw(i) => ("InvalidDraw", Some(i)),
            E::DuplicateDraw(i) => ("DuplicateDraw", Some(i)),
            E::MissingSecondaryUv(i) => ("MissingSecondaryUv", Some(i)),
            E::UnsupportedSource(i) => ("UnsupportedSource", Some(i)),
            E::UnsupportedSurface(i) => ("UnsupportedSurface", Some(i)),
            E::InvalidTransform(i) => ("InvalidTransform", Some(i)),
            E::Gpu(GpuError::InvalidTarget) => ("InvalidTarget", None),
            E::Gpu(GpuError::Frame(_)) => ("Frame", None),
            E::Gpu(GpuError::Backend(_)) => ("Backend", None),
            other => panic!("unexpected typed clearcoat factors error: {other}"),
        };
        Denial { kind, ordinal }
    })
}

#[test]
#[ignore = "requires native Full1/Full4 and forced Tier1"]
fn r89_gpu_clearcoat_factors_desired() {
    r89_gpu_clearcoat_factors_support::run(Some(request));
}
