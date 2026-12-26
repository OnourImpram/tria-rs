//! Desired odd-dimension foreground coverage; old runtime has a guarded gap.
mod r67_dof_odd_support;

#[test]
fn cpu_dof_odd_desired_coverage() {
    r67_dof_odd_support::exercise(true);
}
