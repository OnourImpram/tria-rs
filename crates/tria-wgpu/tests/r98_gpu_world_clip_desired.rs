//! Explicit native world-space sections and exact typed atomic denials.
#![cfg(not(target_arch = "wasm32"))]
mod r98_gpu_world_clip_support;
use r98_gpu_world_clip_support::{Denial, Request};
use tria_render::Frame;
use tria_wgpu::{
    GpuClipKeep, GpuDrawClipVolume, GpuError, GpuWorldClipPlane, GpuWorldClipVolumeError as E,
    Renderer, Stats, wgpu,
};

fn call(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
    requests: &[Request],
) -> Result<Stats, Denial> {
    let planes: Vec<Vec<_>> = requests
        .iter()
        .map(|q| {
            q.planes
                .iter()
                .map(|p| GpuWorldClipPlane {
                    normal: p.normal,
                    constant: p.constant,
                })
                .collect()
        })
        .collect();
    let qs: Vec<_> = requests
        .iter()
        .zip(&planes)
        .map(|(q, p)| GpuDrawClipVolume {
            draw_index: q.draw,
            planes: p,
            keep: if q.any {
                GpuClipKeep::Any
            } else {
                GpuClipKeep::All
            },
        })
        .collect();
    r.render_with_world_clip_volumes(f, t, &qs).map_err(|e| {
        let (kind, ordinal, element) = match e {
            E::UnsupportedTier => ("UnsupportedTier", None, None),
            E::UnsupportedProfile => ("UnsupportedProfile", None, None),
            E::ResourceBudget => ("ResourceBudget", None, None),
            E::InvalidDraw(i) => ("InvalidDraw", Some(i), None),
            E::DuplicateDraw(i) => ("DuplicateDraw", Some(i), None),
            E::InvalidPlaneCount(i) => ("InvalidPlaneCount", Some(i), None),
            E::InvalidPlane {
                draw_index,
                plane_index,
            } => ("InvalidPlane", Some(draw_index), Some(plane_index)),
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
            other => panic!("unexpected typed world section error: {other}"),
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
fn r98_gpu_world_clip_desired() {
    r98_gpu_world_clip_support::run(Some(call));
}
