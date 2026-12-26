//! The ordinary CPU path is valid and unchanged; it has no opt-in LUT pass.
mod r66_display_lut_support;
use r66_display_lut_support as support;

#[test]
fn r66_legacy_display_lut_profile() {
    support::exercise("legacy", |_, _, _| {}, false);
}
