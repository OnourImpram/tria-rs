//! Explicit native indirect IBL separation and typed atomic rejection.
#![cfg(not(target_arch = "wasm32"))]
mod r93_gpu_ibl_occlusion_support;
use r93_gpu_ibl_occlusion_support::Denial;
use tria_render::Frame;
use tria_wgpu::{GpuError, GpuIblOcclusionError as E, Renderer, Stats, wgpu};
fn call(r: &mut Renderer, f: &Frame, t: &wgpu::Texture, q: &[usize]) -> Result<Stats, Denial> {
    r.render_with_ibl_occlusion(f, t, q).map_err(|e| {
        let (kind, ordinal) = match e {
            E::UnsupportedTier => ("UnsupportedTier", None),
            E::UnsupportedProfile => ("UnsupportedProfile", None),
            E::InvalidSource => ("InvalidSource", None),
            E::SourceRange => ("SourceRange", None),
            E::ResourceBudget => ("ResourceBudget", None),
            E::InvalidDraw(i) => ("InvalidDraw", Some(i)),
            E::DuplicateDraw(i) => ("DuplicateDraw", Some(i)),
            E::UnsupportedSurface(i) => ("UnsupportedSurface", Some(i)),
            E::UnsupportedSource(i) => ("UnsupportedSource", Some(i)),
            E::InvalidTransform(i) => ("InvalidTransform", Some(i)),
            E::Gpu(GpuError::InvalidTarget) => ("InvalidTarget", None),
            E::Gpu(GpuError::Frame(_)) => ("Frame", None),
            E::Gpu(GpuError::Backend(_)) => ("Backend", None),
            other => panic!("unexpected typed IBL occlusion denial: {other}"),
        };
        Denial { kind, ordinal }
    })
}
#[test]
#[ignore = "requires native Full1/Full4 and forced Tier1"]
fn r93_gpu_ibl_occlusion_desired() {
    r93_gpu_ibl_occlusion_support::run(Some(call));
}
