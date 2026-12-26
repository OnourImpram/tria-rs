//! Existing CPU lens controls, independent of the desired odd-dimension fix.
mod r67_dof_odd_support;

#[test]
fn cpu_dof_odd_legacy_controls() {
    r67_dof_odd_support::exercise(false);
}
