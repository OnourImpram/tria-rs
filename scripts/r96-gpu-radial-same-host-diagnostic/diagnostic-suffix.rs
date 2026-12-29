
// Supplemental same-host diagnostic only. This suffix is appended to a
// temporary exact copy of the checked-out frozen support source; no tracked
// fixture or product path is edited, and no proposed API is invoked.
#[test]
#[ignore = "requires isolated native Full1/Full4 software Vulkan"]
fn r96_view_depth_fog_radial_same_host_diagnostic() {
    let mut failures = Vec::new();
    for (mode, samples) in [("full1", 1), ("full4", 4)] {
        let mut renderer = renderer(mode, samples, false);
        calibration(&mut renderer, mode);
        observe_chart(&mut renderer, mode, "legacy-unlit", 1024, None, &mut failures);
        observe_chart(&mut renderer, mode, "radial-replaced", 1024, None, &mut failures);
        observe_chart(&mut renderer, mode, "zero-replace", 1024, None, &mut failures);
        observe_group(&mut renderer, mode, "unbound-radial", None, &mut failures);
    }
    assert!(failures.is_empty(), "R96 radial diagnostic reference mismatch: {failures:?}");
    println!("R96_RADIAL_DIAGNOSTIC_TERMINAL full_modes=2 raw=28 ordinary_only=true");
}
