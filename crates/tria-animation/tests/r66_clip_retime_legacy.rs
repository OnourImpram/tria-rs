//! Healthy old public manual authored retiming controls; no missing API use.
mod r66_clip_retime_support;

#[test]
fn r66_legacy_retime_vectors() {
    r66_clip_retime_support::vectors("legacy", r66_clip_retime_support::legacy_manual);
}

#[test]
fn r66_legacy_retime_rotations() {
    r66_clip_retime_support::rotations("legacy", r66_clip_retime_support::legacy_manual);
}
