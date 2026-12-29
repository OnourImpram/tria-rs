//! Explicit native direct EON roughness and typed atomic admission.
#![cfg(not(target_arch = "wasm32"))]
mod r92_gpu_diffuse_roughness_support;
use r92_gpu_diffuse_roughness_support::{Denial, Map, Request};
use tria_render::Frame;
use tria_wgpu::{
    GpuDiffuseRoughnessError as E, GpuDiffuseRoughnessMap, GpuDrawDiffuseRoughness, GpuError,
    Renderer, Stats, wgpu,
};
fn bridge(m: Map<'_>) -> GpuDiffuseRoughnessMap<'_> {
    GpuDiffuseRoughnessMap {
        source: m.source,
        uv: m.uv,
        transform: m.transform,
    }
}
fn call(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
    requests: &[Request<'_>],
) -> Result<Stats, Denial> {
    let q: Vec<_> = requests
        .iter()
        .map(|v| GpuDrawDiffuseRoughness {
            draw_index: v.draw_index,
            roughness: v.roughness,
            map: v.map.map(bridge),
        })
        .collect();
    r.render_with_diffuse_roughness(f, t, &q).map_err(|e| {
        let (kind, ordinal) = match e {
            E::UnsupportedTier => ("UnsupportedTier", None),
            E::UnsupportedProfile => ("UnsupportedProfile", None),
            E::ResourceBudget => ("ResourceBudget", None),
            E::InvalidDraw(i) => ("InvalidDraw", Some(i)),
            E::DuplicateDraw(i) => ("DuplicateDraw", Some(i)),
            E::InvalidRoughness(i) => ("InvalidRoughness", Some(i)),
            E::UnsupportedSurface(i) => ("UnsupportedSurface", Some(i)),
            E::MissingSecondaryUv(i) => ("MissingSecondaryUv", Some(i)),
            E::UnsupportedSource(i) => ("UnsupportedSource", Some(i)),
            E::InvalidTransform(i) => ("InvalidTransform", Some(i)),
            E::Gpu(GpuError::InvalidTarget) => ("InvalidTarget", None),
            E::Gpu(GpuError::Frame(_)) => ("Frame", None),
            E::Gpu(GpuError::Backend(_)) => ("Backend", None),
            other => panic!("unexpected typed diffuse roughness error: {other}"),
        };
        Denial { kind, ordinal }
    })
}
#[test]
#[ignore = "requires native Full1/Full4 and forced Tier1"]
fn r92_gpu_diffuse_roughness_desired() {
    r92_gpu_diffuse_roughness_support::run(Some(call));
}
