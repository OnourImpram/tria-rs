//! Desired selected positive view depth fog and typed complete-target admission.
#![cfg(not(target_arch = "wasm32"))]
mod r96_gpu_view_depth_fog_support;
use r96_gpu_view_depth_fog_support::{Denial, Profile, Request};
use tria_render::Frame;
use tria_wgpu::{
    GpuDrawViewDepthFog, GpuError, GpuViewDepthFogError as E, GpuViewDepthFogProfile as P,
    Renderer, Stats, wgpu,
};

fn call(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
    requests: &[Request],
) -> Result<Stats, Denial> {
    let qs: Vec<_> = requests
        .iter()
        .map(|q| GpuDrawViewDepthFog {
            draw_index: q.draw_index,
            profile: match q.profile {
                Profile::Smoothstep { color, near, far } => P::Smoothstep { color, near, far },
                Profile::Exp2 { color, density } => P::Exp2 { color, density },
            },
        })
        .collect();
    r.render_with_view_depth_fog(f, t, &qs).map_err(|e| {
        let (kind, ordinal, vertex) = match e {
            E::UnsupportedTier => ("UnsupportedTier", None, None),
            E::UnsupportedProfile => ("UnsupportedProfile", None, None),
            E::ResourceBudget => ("ResourceBudget", None, None),
            E::InvalidDraw(i) => ("InvalidDraw", Some(i), None),
            E::DuplicateDraw(i) => ("DuplicateDraw", Some(i), None),
            E::InvalidColor(i) => ("InvalidColor", Some(i), None),
            E::InvalidRange(i) => ("InvalidRange", Some(i), None),
            E::InvalidDensity(i) => ("InvalidDensity", Some(i), None),
            E::UnsupportedSurface(i) => ("UnsupportedSurface", Some(i), None),
            E::InvalidDepth {
                draw_index,
                vertex_index,
            } => ("InvalidDepth", Some(draw_index), Some(vertex_index)),
            E::Gpu(GpuError::InvalidTarget) => ("InvalidTarget", None, None),
            E::Gpu(GpuError::Size { .. }) => ("Size", None, None),
            E::Gpu(GpuError::Frame(_)) => ("Frame", None, None),
            E::Gpu(GpuError::Backend(_)) => ("Backend", None, None),
            other => panic!("unexpected typed view-depth fog error: {other}"),
        };
        Denial {
            kind,
            ordinal,
            vertex,
        }
    })
}
#[test]
#[ignore = "requires native Full1/Full4 and forced Tier1"]
fn r96_gpu_view_depth_fog_desired() {
    r96_gpu_view_depth_fog_support::run(Some(call));
}
