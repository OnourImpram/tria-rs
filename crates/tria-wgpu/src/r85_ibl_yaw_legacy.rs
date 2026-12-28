//! Genuine ordinary native baseline; remains a healthy legacy regression after product.
use super::{GpuError, Renderer, r85_ibl_yaw_support as support};
use crate::wgpu;
use tria_render::Frame;

fn injected(r: &mut Renderer, f: &Frame, t: &wgpu::Texture, _yaw: f32) {
    assert!(
        matches!(r.render(f, t), Err(GpuError::InvalidFrame(message)) if message == support::ABORT)
    );
}
fn no_call(_: &mut Renderer, _: &Frame, _: &wgpu::Texture, _: f32) {
    panic!("legacy consumed-fault sentinel must never claim strict API execution");
}
#[test]
#[ignore = "requires native Full1/Full4/Tier1 software or physical GPU"]
fn r85_actual_ibl_yaw_legacy() {
    let mut unresolved = 0;
    for mode in support::FULL {
        unresolved += support::run_charts(mode, true, support::ordinary);
        support::run_lifecycle(mode, true, support::ordinary, injected, no_call);
        support::run_bounds(mode, true, support::ordinary);
        support::run_denials(mode, None, support::ordinary);
    }
    support::ordinary_tier1();
    support::run_denials(support::TIER1, None, support::ordinary);
    assert_eq!(unresolved, 20);
    println!("R85_TERMINAL lane=legacy unresolved={unresolved} typed_denials=0");
    if std::env::var_os("TRIA_R85_EXPECT_OLD_RED").is_some() {
        assert_eq!(unresolved, 0, "R85 exact intended old orientation gaps");
    }
}
