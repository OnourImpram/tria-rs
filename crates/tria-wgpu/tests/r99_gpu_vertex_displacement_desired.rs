//! Actual explicit native GPU displaced images and strict typed atomic denials.
#![cfg(not(target_arch = "wasm32"))]
mod r99_gpu_vertex_displacement_support;
use r99_gpu_vertex_displacement_support::{Chart, Denial, Request};
use tria_render::Frame;
use tria_wgpu::{
    GpuDisplacementMapError as E, GpuDisplacementMapUv, GpuDrawDisplacementMap, GpuError, Renderer,
    Stats, wgpu,
};

fn call(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
    requests: &[Request],
) -> Result<Stats, Denial> {
    let qs: Vec<_> = requests
        .iter()
        .map(|q| GpuDrawDisplacementMap {
            draw_index: q.draw_index,
            source: &q.source,
            uv: match q.chart {
                Chart::Primary => GpuDisplacementMapUv::Primary,
                Chart::Complementary => GpuDisplacementMapUv::Complementary,
            },
            transform: q.transform,
            scale: q.scale,
            bias: q.bias,
        })
        .collect();
    r.render_with_displacement_maps(f, t, &qs).map_err(|e| {
        let (kind, ordinal, element) = match e {
            E::UnsupportedTier => ("UnsupportedTier", None, None),
            E::UnsupportedProfile => ("UnsupportedProfile", None, None),
            E::ResourceBudget => ("ResourceBudget", None, None),
            E::InvalidDraw(i) => ("InvalidDraw", Some(i), None),
            E::DuplicateDraw(i) => ("DuplicateDraw", Some(i), None),
            E::UnsupportedSurface(i) => ("UnsupportedSurface", Some(i), None),
            E::MissingSecondaryUv(i) => ("MissingSecondaryUv", Some(i), None),
            E::UnsupportedSource(i) => ("UnsupportedSource", Some(i), None),
            E::InvalidTransform(i) => ("InvalidTransform", Some(i), None),
            E::InvalidScale(i) => ("InvalidScale", Some(i), None),
            E::InvalidBias(i) => ("InvalidBias", Some(i), None),
            E::InvalidNormal {
                draw_index,
                vertex_index,
            } => ("InvalidNormal", Some(draw_index), Some(vertex_index)),
            E::InvalidPosition {
                draw_index,
                vertex_index,
            } => ("InvalidPosition", Some(draw_index), Some(vertex_index)),
            E::Gpu(GpuError::InvalidTarget) => ("InvalidTarget", None, None),
            E::Gpu(GpuError::Frame(_)) => ("Frame", None, None),
            E::Gpu(GpuError::Backend(_)) => ("Backend", None, None),
            other => panic!("unexpected typed displacement error: {other}"),
        };
        Denial {
            kind,
            ordinal,
            element,
        }
    })
}
#[test]
#[ignore = "requires native Full1/Full4 and forced Tier1"]
fn r99_gpu_vertex_displacement_desired() {
    r99_gpu_vertex_displacement_support::run(Some(call));
}
