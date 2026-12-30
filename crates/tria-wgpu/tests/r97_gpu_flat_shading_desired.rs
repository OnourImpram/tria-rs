//! Explicit native indexed flat normals and exact typed atomic denials.
#![cfg(not(target_arch = "wasm32"))]
mod r97_gpu_flat_shading_support;
use r97_gpu_flat_shading_support::Denial;
use tria_render::Frame;
use tria_wgpu::{GpuDrawFlatShading, GpuError, GpuFlatShadingError as E, Renderer, Stats, wgpu};

fn call(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
    ordinals: &[usize],
) -> Result<Stats, Denial> {
    let qs: Vec<_> = ordinals
        .iter()
        .map(|&draw_index| GpuDrawFlatShading { draw_index })
        .collect();
    r.render_with_flat_shading(f, t, &qs).map_err(|e| {
        let (kind, ordinal, element) = match e {
            E::UnsupportedTier => ("UnsupportedTier", None, None),
            E::UnsupportedProfile => ("UnsupportedProfile", None, None),
            E::ResourceBudget => ("ResourceBudget", None, None),
            E::InvalidDraw(i) => ("InvalidDraw", Some(i), None),
            E::DuplicateDraw(i) => ("DuplicateDraw", Some(i), None),
            E::UnsupportedSurface(i) => ("UnsupportedSurface", Some(i), None),
            E::InvalidVertex {
                draw_index,
                vertex_index,
            } => ("InvalidVertex", Some(draw_index), Some(vertex_index)),
            E::InvalidTriangle {
                draw_index,
                triangle_index,
            } => ("InvalidTriangle", Some(draw_index), Some(triangle_index)),
            E::Gpu(GpuError::InvalidTarget) => ("InvalidTarget", None, None),
            E::Gpu(GpuError::Frame(_)) => ("Frame", None, None),
            E::Gpu(GpuError::Backend(_)) => ("Backend", None, None),
            other => panic!("unexpected typed flat shading error: {other}"),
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
fn r97_gpu_flat_shading_desired() {
    r97_gpu_flat_shading_support::run(Some(call));
}
