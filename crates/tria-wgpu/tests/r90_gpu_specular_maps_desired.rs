//! New explicit native two independent dielectric specular map slots.
#![cfg(not(target_arch = "wasm32"))]
mod r90_gpu_specular_maps_support;
use r90_gpu_specular_maps_support::{Denial, Map, Request};
use tria_render::Frame;
use tria_wgpu::{
    GpuDrawSpecularMaps, GpuError, GpuSpecularMap, GpuSpecularMapsError as E, Renderer, Stats, wgpu,
};

fn bridge(m: Map<'_>) -> GpuSpecularMap<'_> {
    GpuSpecularMap {
        source: m.source,
        uv: m.uv,
        transform: m.transform,
    }
}
fn request(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
    requests: &[Request<'_>],
) -> Result<Stats, Denial> {
    let q: Vec<_> = requests
        .iter()
        .map(|v| GpuDrawSpecularMaps {
            draw_index: v.draw_index,
            intensity: v.intensity.map(bridge),
            color: v.color.map(bridge),
        })
        .collect();
    r.render_with_specular_maps(f, t, &q).map_err(|e| {
        let (kind, ordinal, slot) = match e {
            E::UnsupportedTier => ("UnsupportedTier", None, None),
            E::UnsupportedProfile => ("UnsupportedProfile", None, None),
            E::ResourceBudget => ("ResourceBudget", None, None),
            E::InvalidDraw(i) => ("InvalidDraw", Some(i), None),
            E::DuplicateDraw(i) => ("DuplicateDraw", Some(i), None),
            E::MissingMaps(i) => ("MissingMaps", Some(i), None),
            E::UnsupportedSurface(i) => ("UnsupportedSurface", Some(i), None),
            E::MissingSecondaryUv(i, s) => ("MissingSecondaryUv", Some(i), Some(s)),
            E::UnsupportedSource(i, s) => ("UnsupportedSource", Some(i), Some(s)),
            E::InvalidTransform(i, s) => ("InvalidTransform", Some(i), Some(s)),
            E::Gpu(GpuError::InvalidTarget) => ("InvalidTarget", None, None),
            E::Gpu(GpuError::Frame(_)) => ("Frame", None, None),
            E::Gpu(GpuError::Backend(_)) => ("Backend", None, None),
            other => panic!("unexpected typed specular map error: {other}"),
        };
        Denial {
            kind,
            ordinal,
            slot,
        }
    })
}
#[test]
#[ignore = "requires native Full1/Full4 and forced Tier1"]
fn r90_gpu_specular_maps_desired() {
    r90_gpu_specular_maps_support::run(Some(request));
}
