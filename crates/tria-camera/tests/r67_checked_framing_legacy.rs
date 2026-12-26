//! R67 legacy framing characterization. This target uses only the old API.
mod r67_checked_framing_support;

#[test]
fn r67_legacy_ordinary_and_clipped_bounds() {
    r67_checked_framing_support::legacy_controls();
}
