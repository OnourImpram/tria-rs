//! Frozen desired-only direct typed readiness assertions. Register this exact
//! source after old admission; no prospective method is stubbed on old code.
use super::*;
use super::r98_glb_readiness_tests::{assert_readonly_case, for_readiness_cases};

#[test]
fn r98_native_desired_exact_glb_export_readiness_reasons() {
    let mut count = 0;
    for_readiness_cases(|name, e, expected| {
        assert_readonly_case(e, expected, |e| {
            for _ in 0..4 {
                let token = match e.static_glb_export_readiness() {
                    StaticGlbExportReadiness::UnsupportedSource => "unsupported_source",
                    StaticGlbExportReadiness::InvalidHierarchy => "invalid_hierarchy",
                    StaticGlbExportReadiness::MissingBinding => "missing_binding",
                    StaticGlbExportReadiness::UnsupportedDraw => "unsupported_draw",
                    StaticGlbExportReadiness::NoVisibleMeshes => "no_visible_meshes",
                    StaticGlbExportReadiness::Ready => "ready",
                };
                assert_eq!(token, expected, "{name}");
            }
        });
        count += 1;
        println!("R98_GLB_NATIVE_DESIRED {name} {expected}");
    });
    assert_eq!(count, 23);
}
