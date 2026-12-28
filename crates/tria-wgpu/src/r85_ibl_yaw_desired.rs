//! Genuine explicit strict native route. Old canonical compile must lack ONLY
//! this requested API/type; the helper-only old overlay omits its registration.
use super::{GpuError, Renderer, Stats, r85_ibl_yaw_support as support};
use crate::{GpuEnvironmentLightingYawError as E, wgpu};
use tria_render::Frame;

fn capture(r: &mut Renderer, f: &Frame, t: &wgpu::Texture, yaw: f32) -> Stats {
    r.render_with_environment_lighting_yaw(f, t, yaw).unwrap()
}
fn injected(r: &mut Renderer, f: &Frame, t: &wgpu::Texture, yaw: f32) {
    assert!(matches!(
        r.render_with_environment_lighting_yaw(f, t, yaw),
        Err(E::Gpu(GpuError::InvalidFrame(message))) if message == support::ABORT
    ));
}
fn backend(r: &mut Renderer, f: &Frame, t: &wgpu::Texture, yaw: f32) {
    assert!(matches!(
        r.render_with_environment_lighting_yaw(f, t, yaw),
        Err(E::Gpu(GpuError::Backend(_)))
    ));
}
fn deny(r: &mut Renderer, f: &Frame, t: &wgpu::Texture, yaw: f32, expected: support::Denial) {
    use support::Denial as D;
    let actual = r
        .render_with_environment_lighting_yaw(f, t, yaw)
        .unwrap_err();
    match (actual, expected) {
        (E::InvalidYaw, D::InvalidYaw)
        | (E::UnsupportedTier, D::UnsupportedTier)
        | (E::InvalidSource, D::InvalidSource)
        | (E::SourceRange, D::SourceRange)
        | (E::UnsupportedFrame, D::UnsupportedFrame)
        | (E::Gpu(GpuError::Frame(_)), D::Frame)
        | (E::Gpu(GpuError::InvalidTarget), D::Target) => {}
        (actual, wanted) => panic!("R85 exact typed denial actual={actual:?} wanted={wanted:?}"),
    }
}
#[test]
#[ignore = "requires native Full1/Full4/Tier1 software or physical GPU"]
fn r85_actual_ibl_yaw_desired() {
    for mode in support::FULL {
        assert_eq!(support::run_charts(mode, false, capture), 10);
        support::run_lifecycle(mode, false, capture, injected, backend);
        support::run_bounds(mode, false, capture);
        support::run_denials(mode, Some(deny), capture);
    }
    support::ordinary_tier1();
    support::run_denials(support::TIER1, Some(deny), capture);
    println!("R85_TERMINAL lane=desired unresolved=0 typed_denials=73");
}
