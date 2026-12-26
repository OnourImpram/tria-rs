//! Old positive controls: scalar filtered ray enumeration remains correct.
mod r65_ordered_raycast_support;
use r65_ordered_raycast_support as support;

#[test]
fn r65_legacy_ordered_raycast_ordinary() {
    support::ordinary(support::legacy_enumerate, "legacy");
}

#[test]
fn r65_legacy_ordered_raycast_numeric_ties() {
    support::numeric_ties(support::legacy_enumerate, "legacy");
}

#[test]
fn r65_legacy_ordered_raycast_long_cutoff() {
    support::long_cutoff(support::legacy_enumerate, "legacy");
}

#[test]
fn r65_legacy_ordered_raycast_domain_state() {
    support::domain_state(support::legacy_enumerate, "legacy");
}
