//! Desired native mapped directional highlights and exact typed atomic admission.
#![cfg(not(target_arch = "wasm32"))]
mod r95_gpu_anisotropy_maps_support;
use r95_gpu_anisotropy_maps_support::{Denial, Request};
use tria_render::Frame;
use tria_wgpu::{
    GpuAnisotropyMapsError as E, GpuDrawAnisotropyMap, GpuError, Renderer, Stats, wgpu,
};

fn call(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
    requests: &[Request<'_>],
) -> Result<Stats, Denial> {
    let qs: Vec<_> = requests
        .iter()
        .map(|q| GpuDrawAnisotropyMap {
            draw_index: q.draw_index,
            source: q.source,
            uv: q.uv,
            transform: q.transform,
        })
        .collect();
    r.render_with_anisotropy_maps(f, t, &qs).map_err(|e| {
        let (kind, ordinal) = match e {
            E::UnsupportedTier => ("UnsupportedTier", None),
            E::UnsupportedProfile => ("UnsupportedProfile", None),
            E::ResourceBudget => ("ResourceBudget", None),
            E::InvalidDraw(i) => ("InvalidDraw", Some(i)),
            E::DuplicateDraw(i) => ("DuplicateDraw", Some(i)),
            E::UnsupportedSurface(i) => ("UnsupportedSurface", Some(i)),
            E::InvalidTangentBasis(i) => ("InvalidTangentBasis", Some(i)),
            E::MissingSecondaryUv(i) => ("MissingSecondaryUv", Some(i)),
            E::UnsupportedSource(i) => ("UnsupportedSource", Some(i)),
            E::InvalidTransform(i) => ("InvalidTransform", Some(i)),
            E::Gpu(GpuError::InvalidTarget) => ("InvalidTarget", None),
            E::Gpu(GpuError::Size { .. }) => ("Size", None),
            E::Gpu(GpuError::Frame(_)) => ("Frame", None),
            E::Gpu(GpuError::Backend(_)) => ("Backend", None),
            other => panic!("unexpected typed anisotropy map error: {other}"),
        };
        Denial { kind, ordinal }
    })
}
#[test]
#[ignore = "requires native Full1/Full4 and forced Tier1"]
fn r95_gpu_anisotropy_maps_desired() {
    r95_gpu_anisotropy_maps_support::run(Some(call));
}
